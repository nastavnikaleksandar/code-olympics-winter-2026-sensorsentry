#!/usr/bin/env python3
"""SensorSentry: dependency-free CSV sensor-log quality and anomaly checks."""
import argparse
import csv
import datetime as dt
import json
import math
import statistics
import sys
from collections import defaultdict


ALIASES = {
    "timestamp": {"timestamp", "time", "datetime"},
    "sensor": {"sensor", "name", "channel"},
    "value": {"value", "reading", "measurement"},
}


def parse_time(raw):
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        value = dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if value.tzinfo is None:
            value = value.replace(tzinfo=dt.timezone.utc)
        return value.astimezone(dt.timezone.utc)
    except ValueError:
        return None


def median(values):
    return statistics.median(values) if values else None


def analyze(path, gap_threshold=None, flatline_window=5, spike_threshold=6.0):
    issues = []
    series = defaultdict(list)
    counts = {"rows": 0, "valid": 0, "missing": 0, "invalid": 0}
    try:
        stream = open(path, "r", encoding="utf-8-sig", newline="")
    except OSError as exc:
        raise ValueError(f"cannot open input: {exc}") from exc
    with stream:
        reader = csv.DictReader(stream, skipinitialspace=True, strict=True)
        if not reader.fieldnames:
            raise ValueError("CSV is empty or has no header")
        fields = {str(k).strip().lower(): k for k in reader.fieldnames if k}
        def column(kind):
            return next((fields[a] for a in ALIASES[kind] if a in fields), None)
        tc, vc, sc = column("timestamp"), column("value"), column("sensor")
        if not tc or not vc:
            raise ValueError("header must contain timestamp/time and value/reading columns")
        try:
            for line, row in enumerate(reader, 2):
                counts["rows"] += 1
                if None in row:
                    issues.append({"type": "malformed_row", "line": line, "detail": "extra CSV fields"})
                raw_t = (row.get(tc) or "").strip()
                raw_v = (row.get(vc) or "").strip()
                sensor = (row.get(sc) or "sensor-1").strip() if sc else "sensor-1"
                if not raw_t or not raw_v or not sensor:
                    counts["missing"] += 1
                    issues.append({"type": "missing_value", "line": line,
                                   "sensor": sensor or "sensor-1"})
                    continue
                timestamp = parse_time(raw_t)
                if timestamp is None:
                    counts["invalid"] += 1
                    issues.append({"type": "invalid_timestamp", "line": line, "value": raw_t})
                    continue
                try:
                    value = float(raw_v)
                    if not math.isfinite(value):
                        raise ValueError
                except ValueError:
                    counts["invalid"] += 1
                    issues.append({"type": "invalid_value", "line": line, "value": raw_v})
                    continue
                series[sensor].append((timestamp, value, line))
                counts["valid"] += 1
        except csv.Error as exc:
            raise ValueError(f"malformed CSV near line {reader.line_num}: {exc}") from exc

    for sensor, points in sorted(series.items()):
        points.sort(key=lambda p: (p[0], p[2]))
        seen = set()
        for timestamp, value, line in points:
            if timestamp in seen:
                issues.append({"type": "duplicate_timestamp", "sensor": sensor,
                               "line": line, "timestamp": timestamp.isoformat()})
            seen.add(timestamp)
        deltas = [(points[i][0] - points[i-1][0]).total_seconds()
                  for i in range(1, len(points))]
        positive = [d for d in deltas if d > 0]
        expected = gap_threshold if gap_threshold is not None else median(positive)
        if expected is not None:
            for i, delta in enumerate(deltas, 1):
                if delta > expected * 1.5:
                    issues.append({"type": "timestamp_gap", "sensor": sensor,
                                   "line": points[i][2], "seconds": round(delta, 6),
                                   "expected_seconds": round(expected, 6)})
        values = [p[1] for p in points]
        if len(values) >= 4:
            center = median(values)
            deviations = [abs(x-center) for x in values]
            mad = median(deviations)
            if mad and mad > 0:
                scale = 1.4826 * mad
                for i, value in enumerate(values):
                    score = abs(value-center) / scale
                    if score >= spike_threshold:
                        issues.append({"type": "spike", "sensor": sensor,
                                       "line": points[i][2], "value": value,
                                       "robust_z": round(score, 3)})
        if flatline_window >= 2:
            run = 1
            for i in range(1, len(values)):
                run = run + 1 if values[i] == values[i-1] else 1
                if run == flatline_window:
                    issues.append({"type": "flatline", "sensor": sensor,
                                   "line": points[i-flatline_window+1][2],
                                   "window": flatline_window, "value": values[i]})
    issues.sort(key=lambda x: (x.get("line", 0), x["type"], x.get("sensor", "")))
    return {"summary": counts, "sensors": len(series), "issues": issues,
            "issue_count": len(issues)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file")
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--gap-threshold", type=float)
    parser.add_argument("--flatline-window", type=int, default=5)
    parser.add_argument("--spike-threshold", type=float, default=6.0)
    args = parser.parse_args(argv)
    if ((args.gap_threshold is not None and args.gap_threshold <= 0) or
            args.flatline_window < 2 or args.spike_threshold <= 0):
        parser.error("thresholds must be positive and flatline-window >= 2")
    try:
        result = analyze(args.csv_file, args.gap_threshold,
                         args.flatline_window, args.spike_threshold)
    except ValueError as exc:
        print(f"SensorSentry: {exc}", file=sys.stderr)
        return 2
    if args.as_json:
        print(json.dumps(result, sort_keys=True, ensure_ascii=False))
    else:
        s = result["summary"]
        print(f"Rows: {s['rows']} | valid: {s['valid']} | missing: {s['missing']} | invalid: {s['invalid']}")
        print(f"Sensors: {result['sensors']} | issues: {result['issue_count']}")
        for issue in result["issues"]:
            print(f"- {issue['type']} (line {issue.get('line', '?')}): " +
                  ", ".join(f"{k}={v}" for k, v in issue.items()
                            if k not in {"type", "line"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
