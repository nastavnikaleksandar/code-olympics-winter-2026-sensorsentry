# Build notes

SensorSentry reads CSV without third-party dependencies. It normalizes common header aliases, groups readings by sensor, and reports malformed/missing/invalid values, duplicate timestamps, long time gaps, robust outliers, and repeated identical readings.

Gap detection uses a user-provided threshold or 1.5 times the median positive inter-sample interval. Spike detection uses median absolute deviation (MAD) scaled by 1.4826; it is disabled when MAD is zero to avoid treating every deviation in a constant series as an outlier. Flatline detection reports the first window of consecutive equal readings.

Limitations: heuristics are intended for exploratory log quality checks, not calibrated or safety-critical decisions. Input rows are sorted by timestamp for analysis. The Sprint source limit applies to nonblank, noncomment implementation lines in main.py.

AI assistance: local coding assistance was used to draft and test the implementation. The entrant must review, understand, and be able to explain every part of the submitted code.
