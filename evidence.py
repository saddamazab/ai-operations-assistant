"""Small, immutable source of fictional operations evidence."""
from dataclasses import dataclass
from math import ceil

PROVIDERS = ("cedar", "lumen", "pearl")
# Each tuple describes 20 attempts in a fixed 15-minute window.
# Fields are timeouts, business rejections and the slowest two completed calls.
FIXTURE = {
    "cedar": ((1, 1, 310, 380), (6, 1, 330, 400)),
    "lumen": ((0, 1, 350, 430), (0, 7, 370, 450)),
    "pearl": ((0, 0, 240, 340), (0, 0, 1600, 2100)),
}


@dataclass(frozen=True)
class Attempt:
    ref: str
    outcome: str
    ms: int | None


def attempts(provider, window):
    missed, declined, tail, last = FIXTURE[provider][window]
    for index in range(20):
        outcome = ("timeout" if index < missed else
                   "rejected" if index < missed + declined else "quoted")
        ms = None if outcome == "timeout" else {18: tail, 19: last}.get(index, 100 + 5 * index)
        yield Attempt(f"{provider}-{window}-{index+1:02d}", outcome, ms)


def measure(tool, rows):
    if tool in ("timeouts", "rejections"):
        key = {"timeouts": "timeout", "rejections": "rejected"}[tool]
        hits = [r.ref for r in rows if r.outcome == key]
        return {"count": len(hits), "of": len(rows), "examples": hits[:3]}
    if tool != "latency":
        raise ValueError("Unknown measurement")
    valid = sorted((r for r in rows if r.ms is not None), key=lambda r: r.ms)
    if not valid:
        return {"p95_ms": None, "of": 0, "examples": []}
    p95 = valid[ceil(.95 * len(valid)) - 1]
    return {"p95_ms": p95.ms, "of": len(valid), "examples": [p95.ref]}


def compare(tool, provider):
    return {label: measure(tool, list(attempts(provider, window)))
            for window, label in enumerate(("previous", "current"))}
