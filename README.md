# AI Operations Assistant

[![Build and test](https://github.com/saddamazab/ai-operations-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/saddamazab/ai-operations-assistant/actions/workflows/ci.yml)

**A dashboard flags a fall in successful quotes. Did a provider stop replying, reject more applications or simply slow down?**

Ask one question about Cedar, Lumen or Pearl. The answer includes two consecutive 15-minute windows, the denominator, example request references and a suggested next check. All 120 attempts are fictional. You can trace any reported count to [evidence.py](evidence.py).

## Try three investigations

Use Python 3.12 and the standard library. The default router is a tiny, local text index, so the first run needs no API key or model download.

```sh
python assistant.py "Did Cedar have more timeouts?"
python assistant.py "Show Lumen eligibility rejections"
python assistant.py "How slow is Pearl?"
python assistant.py "Restart Cedar"
```

| Question | Expected observation | Why it matters |
| --- | --- | --- |
| Cedar timeouts | 1/20 → 6/20 | Missing responses can hide tail latency. |
| Lumen rejections | 1/20 → 7/20 | A valid business response can reduce conversion. |
| Pearl latency | 240 → 1,600 ms | Slow completed calls still count as responses. |
| Restart Cedar | Abstains | No actuator or write tool exists. |

A container runs the offline path with `docker build -t ops-assistant .` and `docker run --rm ops-assistant "Cedar timeouts"`.

## How it works

```mermaid
flowchart TD
  Q[Question] --> S[Check scope and ambiguity]
  S --> I[Local text index]
  S --> M[Optional Ollama tool call]
  I --> V[Validate route and provider]
  M --> V
  V -->|Invalid| A[Abstain]
  V -->|Allowed| T[Compare two windows]
  T --> R[Retrieve a runbook]
  R --> O[Render measured facts and next check]
```

**Offline route.** [routing.py](routing.py) weights binary word features by inverse document frequency. It compares the question with example phrases using cosine similarity. Each intent takes its best match. A low score or small gap between the top two intents causes abstention. These cutoffs are heuristics. Shared words, negation and unfamiliar phrasing are meaningful failure cases.

**Optional local LLM.** With Ollama already running on the host, choose a [tool-capable model](https://docs.ollama.com/capabilities/tool-calling) you have installed. For example, with qwen3 available, use the host Python commands below. A container's loopback is separate from the host.

```sh
python assistant.py "Did Cedar exceed its deadline?" --model qwen3
python evaluate.py --model qwen3
```

[assistant.py](assistant.py) sends the question and three tool definitions to the loopback chat endpoint. The local model can suggest one metric. Python requires the named provider to match the question, rejects unknown arguments and cross-checks explicit metric hints. The response uses measured values exclusively. Model prose is discarded. If the endpoint fails, the assistant abstains. Use fictional questions and a local model only.

**Evidence.** Both rates use all attempts as their denominator. Latency uses completed responses, including business rejections, and the nearest-rank 95th percentile. In the current Cedar window, 14 calls complete and the 14th ordered duration is the p95. A window with no completions has no measurable p95. [Runbooks](runbooks.json) use a second lexical index over the validated metric. Each suggestion is a check to perform, not a root-cause verdict.

## Reproduce the checks

```sh
python -m unittest -v
python evaluate.py
```

The tests include a real loopback HTTP request to a simulated model server and validate that unsupported calls, extra arguments and invented prose cannot supply measurements. The 18 [regression cases](cases.json) check the requested tool and current value or abstention. They are a small, hand-written regression set. The offline score says nothing about a particular LLM's accuracy. CI exercises the offline route and simulated contract. To assess a real model, run the model evaluation above, save its version and inspect every miss.

This is a bounded local demonstration. Before connecting live systems, add authorization independent of the prompt, exact tenant filters, data-retention limits and a broader evaluation set with real operator phrasing.
