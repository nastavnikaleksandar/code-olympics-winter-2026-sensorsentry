# SensorSentry

SensorSentry is a small, dependency-free command-line tool for checking CSV sensor logs. It highlights missing/invalid readings, duplicate timestamps, unexpectedly long sampling gaps, robust outliers, and flatlined signals.

**Competition lane:** Code Olympics Winter 2026 — Sprint.  
**Implementation:** Python 3.13 standard library only.  
**Source budget:** 300 nonblank/noncomment implementation lines maximum; tests and documentation are excluded by the official Sprint counter. The project is dependency-free and uses only Python standard library modules.

## Executable build

A ready-to-run Python zipapp is available at [sensorsentry.pyz](https://raw.githubusercontent.com/nastavnikaleksandar/code-olympics-winter-2026-sensorsentry/main/sensorsentry.pyz). It requires Python 3 and no installation step:

    python3 sensorsentry.pyz sample.csv

## Run

    python3 main.py sample.csv
    python3 main.py sample.csv --json
    python3 main.py measurements.csv --gap-threshold 2.5 --flatline-window 6
    python3 -m unittest discover -s tests -v

CSV headers are matched case-insensitively. Timestamp aliases: timestamp, time, datetime; sensor aliases: sensor, name, channel; value aliases: value, reading, measurement. The sensor column is optional; if omitted, all readings belong to sensor-1.

## Checks

- Missing timestamp/value/sensor fields.
- Invalid timestamps and nonnumeric or non-finite readings.
- Malformed CSV quoting, reported as a clear input error.
- Duplicate timestamps within each sensor.
- Timestamp gaps above 1.5 times the median positive interval, or the supplied --gap-threshold in seconds.
- Robust spikes using median absolute deviation (MAD), scaled by 1.4826.
- Consecutive identical readings (--flatline-window, default 5).

JSON output is deterministic and suitable for scripts. Exit status is 0 after a successful analysis and 2 for file/format/argument errors.

## Limitations

This is an exploratory log-quality tool, not a calibrated anomaly detector or a safety-critical monitoring system. Gap, spike, and flatline thresholds may need tuning for the sensor and sampling rate. Spike detection is skipped when MAD is zero, avoiding false alarms for perfectly constant series.

## AI assistance and authorship

Local AI coding assistance was used during development. The entrant is responsible for reviewing the code, understanding and being able to explain every part, and disclosing AI assistance in the competition submission. No external code repository or paid API was used for this implementation.

## Project status

Built during the official competition window. The public repository contains the implementation, tests, sample input and evidence. The entrant reviewed the implementation and is responsible for explaining it during judging.
