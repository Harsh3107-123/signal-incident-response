"""One row represents one HTTP request. Retain only numeric aggregates."""
import csv
import math
from collections import defaultdict
from datetime import datetime, timezone
from io import StringIO
from statistics import median

from sklearn.ensemble import IsolationForest


def records(filename, data):
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("Use a UTF-8 text file.") from None

    filename = filename.lower()
    if filename.endswith(".csv"):
        reader = csv.DictReader(StringIO(text), strict=True)
        try:
            columns = ["timestamp", "status", "latency_ms"]
            if not reader.fieldnames or not set(columns).issubset(reader.fieldnames):
                raise ValueError("CSV requires timestamp, status and latency_ms columns.")
            for row in reader:
                yield reader.line_num, [row[key] for key in columns]
        except csv.Error:
            raise ValueError("Malformed CSV. Check quotes and field lengths.") from None
    elif filename.endswith((".log", ".txt")):
        for number, line in enumerate(text.splitlines(), 1):
            if line.strip():
                yield number, line.split(maxsplit=3)[:3]
    else:
        raise ValueError("Choose a CSV, LOG or TXT file.")


def aggregate(filename, data):
    groups = defaultdict(list)
    for number, fields in records(filename, data):
        try:
            time, status, latency = fields
            timestamp = datetime.fromisoformat(time.strip())
            if timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=timezone.utc)
            minute = timestamp.astimezone(timezone.utc).replace(second=0, microsecond=0)
            code = int(status)
            ms = float(latency)
            if not 100 <= code <= 599 or not 0 <= ms <= 86_400_000:
                raise ValueError
        except (ValueError, TypeError, AttributeError, OverflowError):
            raise ValueError(f"Invalid row {number}. Check timestamp, HTTP status and latency.") from None
        groups[minute].append((code, ms))

    if not 10 <= len(groups) <= 1440:
        raise ValueError("Include 10 to 1,440 distinct minutes of traffic.")

    windows = []
    for minute, requests in sorted(groups.items()):
        errors = sum(code >= 500 for code, _ in requests)
        times = sorted(ms for _, ms in requests)
        windows.append({
            "minute": minute.isoformat(),
            "requests": len(requests),
            "error_pct": round(100 * errors / len(requests), 2),
            "p95_ms": times[math.ceil(0.95 * len(times)) - 1],
        })
    return windows


def analyze(filename, data):
    windows = aggregate(filename, data)
    features = [[w["requests"], w["error_pct"], w["p95_ms"]] for w in windows]
    model = IsolationForest(random_state=42, contamination="auto")
    model.fit(features)
    baseline = [median(column) for column in zip(*features)]

    # Ignore small fluctuations even if the model scores them as unusual.
    for window, score in zip(windows, model.decision_function(features)):
        volume, error, latency = baseline
        reasons = []
        if abs(window["requests"] - volume) >= volume * 0.5:
            reasons.append("Request volume changed by at least 50%")
        if window["error_pct"] >= error + 5:
            reasons.append("5xx rate rose at least 5 percentage points")
        if window["p95_ms"] >= max(latency * 2, latency + 50):
            reasons.append("P95 at least doubled and rose by 50 ms or more")
        window["score"] = round(float(score), 5)
        window["flagged"] = bool(score < 0 and reasons)
        window["reasons"] = reasons if window["flagged"] else []
    return windows
