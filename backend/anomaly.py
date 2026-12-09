from datetime import timezone
import pandas as pd


def detect_anomalies(readings, window=20, minimum_history=8, threshold=4.5):
    """Flag sensor gaps, missing values and robust rolling outliers.

    This is an explainable rule-based check, not a trained anomaly model.
    """
    frame = pd.DataFrame(readings)
    if frame.empty or "timestamp" not in frame:
        return []
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True, errors="coerce")
    frame = frame.dropna(subset=["timestamp"]).sort_values("timestamp").reset_index(drop=True)
    findings = []
    for key in ("moisture", "light"):
        if key not in frame:
            continue
        values = pd.to_numeric(frame[key], errors="coerce")
        for index, value in values.items():
            if pd.isna(value):
                findings.append({"timestamp": frame.loc[index, "timestamp"], "sensor": key, "kind": "missing", "message": f"Missing {key} reading"})
                continue
            history = values.iloc[max(0, index - window):index].dropna()
            if len(history) < minimum_history:
                continue
            median = float(history.median())
            mad = float((history - median).abs().median())
            if mad > 0 and abs(float(value) - median) > threshold * 1.4826 * mad:
                findings.append({"timestamp": frame.loc[index, "timestamp"], "sensor": key, "kind": "outlier", "message": f"Unusual {key} change: {int(value)} ADC; recent median {median:.0f} ADC"})
    if len(frame) >= 3:
        gaps = frame["timestamp"].diff().dropna().dt.total_seconds()
        typical = gaps[gaps > 0].median() if (gaps > 0).any() else None
        if typical and typical > 0:
            for index, seconds in gaps.items():
                if seconds > typical * 3:
                    findings.append({"timestamp": frame.loc[index, "timestamp"], "sensor": "logger", "kind": "gap", "message": f"Logger gap of {seconds:.0f} seconds"})
    return findings[-50:]
