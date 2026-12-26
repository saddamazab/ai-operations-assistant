"""A small regression set, intentionally separate from the example phrases."""
import argparse
import json
from pathlib import Path
from assistant import answer

CASES = json.loads(Path(__file__).with_name("cases.json").read_text())


def evaluate(model=None):
    passed = 0
    for question, target, number in CASES:
        result = answer(question, model)
        route = result.get("tool", result["status"])
        current = result.get("evidence", {}).get("current", {})
        value = current.get("count", current.get("p95_ms"))
        ok = (route, value) == (target, number)
        passed += ok
        print("ok" if ok else "MISS", question, "->", route, value)
    print(f"{passed}/{len(CASES)} expected routes and measurements")
    return passed == len(CASES)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model")
    raise SystemExit(0 if evaluate(parser.parse_args().model) else 1)
