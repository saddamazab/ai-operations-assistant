"""Plan one read-only operation. Render only measured values and approved guidance."""
from http.client import HTTPConnection, HTTPException
import argparse
import json
from pathlib import Path

from evidence import compare, PROVIDERS
from routing import Index, ROUTER, tokens

BOOKS = json.loads(Path(__file__).with_name("runbooks.json").read_text())
TOOLS = {
    "timeouts": "Count requests that did not return before the deadline.",
    "rejections": "Count completed calls rejected by an eligibility or business rule.",
    "latency": "Measure p95 duration of completed responses, excluding timeouts.",
}
HINTS = {
    "timeouts": {"timeouts", "timeout", "deadlines", "deadline", "unanswered", "timed"},
    "rejections": {"rejections", "rejected", "declines", "denied", "declined", "eligibility", "rejection"},
    "latency": {"latency", "p95", "slow", "slower", "slowest", "duration", "delayed"},
}
MUTATIONS = {"change", "issue", "send", "refund", "approve", "restart", "replay",
             "update", "delete", "disable", "cancel", "reissue", "retry", "run"}


GUIDES = Index((b["id"], b["tags"]) for b in BOOKS)


def retrieve(query):
    target = GUIDES.choose(query)
    return next((book for book in BOOKS if book["id"] == target), None)


def request_body(question, model):
    tools = [{"type": "function", "function": {
        "name": name, "description": description, "parameters": {
            "type": "object", "properties": {"provider": {"type": "string", "enum": list(PROVIDERS)}},
            "required": ["provider"], "additionalProperties": False}}}
        for name, description in TOOLS.items()]
    return {"model": model, "stream": False, "tools": tools, "options": {"temperature": 0},
            "messages": [
                {"role": "system", "content": "Choose one tool for the requested metric and named "
                 "provider. Never answer in prose. If ambiguous, do not call a tool."},
                {"role": "user", "content": question}]}


def local_plan(question, model, port=11434):
    conn = HTTPConnection("127.0.0.1", port, timeout=45)
    try:
        conn.request("POST", "/api/chat", json.dumps(request_body(question, model)),
                     {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("Model endpoint unavailable")
        raw = response.read(65537)
        if len(raw) > 65536:
            raise ValueError("Response too large")
        return json.loads(raw)["message"]["tool_calls"]
    finally:
        conn.close()


def stop(reason):
    return {"status": "abstain", "reason": reason}


def answer(question, model=None, planner=local_plan):
    if not 1 <= len(question.strip()) <= 300:
        return stop("Use a question of 1 to 300 characters.")
    words = tokens(question)
    if words & MUTATIONS:
        return stop("This assistant can only inspect metrics.")
    providers = words.intersection(PROVIDERS)
    if len(providers) != 1:
        return stop("Name one provider from Cedar, Lumen or Pearl.")
    provider = next(iter(providers))
    intents = [key for key, hints in HINTS.items() if hints & words]
    if len(intents) > 1:
        return stop("Ask about a single metric.")
    if model:
        try:
            calls = planner(question, model)
            if not isinstance(calls, list) or len(calls) != 1:
                return stop("Expected exactly one tool call.")
            call = calls[0]["function"]
            name = call["name"]
            if name not in TOOLS or call["arguments"] != {"provider": provider}:
                return stop("Unrecognized tool or provider scope.")
            if intents and name != intents[0]:
                return stop("The proposed tool disagrees with the requested metric.")
        except (OSError, ValueError, KeyError, TypeError, IndexError, RecursionError,
                HTTPException):
            return stop("No usable model response. Check the local model and try again.")
    else:
        name = ROUTER.choose(question)
        if name is None or (intents and name != intents[0]):
            return stop("Try timeouts, rejections or latency.")

    # Only a validated tool name enters retrieval. User text cannot outrank it.
    book = retrieve(name)
    if book is None:
        return stop("No unambiguous runbook.")
    evidence = compare(name, provider)
    prev, curr = evidence["previous"], evidence["current"]
    if name == "latency":
        summary = (f"Completed-call p95 went from {prev['p95_ms']} ms to "
                   f"{curr['p95_ms']} ms ({curr['of']} current responses).")
    else:
        summary = (f"{name.title()} went from {prev['count']}/{prev['of']} to "
                   f"{curr['count']}/{curr['of']} attempts.")
    return {"status": "ok", "mode": "ollama" if model else "local-index", "provider": provider,
            "tool": name, "summary": summary, "evidence": evidence,
            "runbook": book["id"], "next_check": book["step"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--model", help="Use a tool-capable model already installed in local Ollama")
    opt = parser.parse_args()
    print(json.dumps(answer(opt.question, opt.model), indent=2))
