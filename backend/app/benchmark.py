"""Run from backend with python -m app.benchmark. No incident records are created."""
import json
from datetime import datetime, timezone
from math import ceil
from pathlib import Path
from statistics import median
from time import perf_counter

from sqlalchemy.orm import Session

from .analysis import analyze
from .db import engine
from .workflow import supported, workflow

OUTPUT = Path(__file__).resolve().parents[1] / "storage" / "benchmark.json"

# Synthetic labels describe plausible causes, not proven diagnoses.
# Each scenario has four different traffic levels and spike times.
CASES = [
    ("Slow queries", 1, 200, 840),
    ("Deployment regression", 1, 500, 110),
    ("Upstream timeouts", 1, 504, 2500),
    ("Load imbalance", 3, 200, 110),
    ("Retry amplification", 4, 503, 920),
    (None, 1, 200, 110),
]


def sample(case, variant):
    expected, multiplier, status, latency = case
    lines = []
    for minute in range(20):
        spike = bool(expected) and minute == 10 + variant
        count = (4 + variant) * (multiplier if spike else 1)
        for second in range(count):
            code = status if spike else 200
            ms = (latency if spike else 110) + minute % 5 + variant
            lines.append(f"2026-01-01T10:{minute:02}:{second:02}Z {code} {ms}")
    return "\n".join(lines).encode()


def run_case(db, case, variant):
    expected = case[0]
    data = sample(case, variant)
    start = perf_counter()
    windows = analyze("sample.log", data)
    result = workflow.invoke({"db": db, "windows": windows})["result"]
    elapsed = perf_counter() - start
    titles = [s["excerpt"].splitlines()[0] for s in result.get("sources", [])]
    return {
        "expected": expected,
        "selected": result.get("title"),
        "retrieved": titles,
        "cited": supported(result),
        "flagged": [i for i, w in enumerate(windows) if w["flagged"]],
        "target": 10 + variant if expected else None,
        "seconds": round(elapsed, 3),
    }


def summarize(rows):
    incidents = [r for r in rows if r["expected"]]
    controls = [r for r in rows if not r["expected"]]
    predictions = [r for r in rows if r["selected"]]
    hits = sum(r["target"] in r["flagged"] for r in incidents)
    flags = sum(len(r["flagged"]) for r in rows)
    times = sorted(r["seconds"] for r in rows)
    return {
        "cases": len(rows),
        "incidents": len(incidents),
        "controls": len(controls),
        "false_alarms": sum(bool(r["flagged"]) for r in controls),
        "f1": round(2 * hits / (len(incidents) + flags), 3),
        "retrieval_hits": sum(r["expected"] in r["retrieved"] for r in incidents),
        "correct": sum(r["selected"] == r["expected"] for r in incidents),
        "predictions": len(predictions),
        "citations": sum(r["cited"] for r in predictions),
        "median": round(median(times), 3),
        "p95": times[ceil(0.95 * len(times)) - 1],
    }


if __name__ == "__main__":
    rows = []
    OUTPUT.parent.mkdir(exist_ok=True)
    progress = OUTPUT.with_name("benchmark-progress.jsonl")
    progress.write_text("", encoding="utf-8")
    with Session(engine) as db:
        for case in CASES:
            for variant in range(4):
                row = run_case(db, case, variant)
                rows.append(row)
                with progress.open("a", encoding="utf-8") as log:
                    log.write(json.dumps(row) + "\n")
                print(len(rows), row["expected"], row["selected"], row["seconds"], flush=True)
    summary = summarize(rows)
    report = {"created_at": datetime.now(timezone.utc).isoformat(), "summary": summary, "rows": rows}
    temporary = OUTPUT.with_suffix(".tmp")
    temporary.write_text(json.dumps(report, indent=2), encoding="utf-8")
    temporary.replace(OUTPUT)
    print(summary)
