"""M2 comparisons; M1 and synchronous callback time remain descriptive.

The PRD's minimum is 100 kept trials per condition per session. A short
exploratory run cannot relax that gate. These observations never establish
exploitability or a validated vulnerability.
"""

import itertools
import math
import statistics
from collections import Counter

import numpy as np
from scipy import stats

from backend import config


def summary(values, discarded):
    if not values:
        return {
            "n": 0,
            "discarded": dict(discarded),
            "mean_ms": None,
            "median_ms": None,
            "sd_ms": None,
            "min_ms": None,
            "max_ms": None,
            "iqr_ms": None,
            "values_ms": [],
        }
    return {
        "n": len(values),
        "discarded": dict(discarded),
        "mean_ms": statistics.mean(values),
        "median_ms": statistics.median(values),
        "sd_ms": statistics.stdev(values) if len(values) > 1 else None,
        "min_ms": min(values),
        "max_ms": max(values),
        "iqr_ms": float(np.percentile(values, 75) - np.percentile(values, 25)),
        "values_ms": values,
    }


def holm(values):
    ordered = sorted(enumerate(values), key=lambda item: item[1])
    adjusted = [None] * len(values)
    previous = 0
    for rank, (index, value) in enumerate(ordered):
        previous = max(previous, min(1.0, value * (len(values) - rank)))
        adjusted[index] = previous
    return adjusted


def compare(left, right, session, a, b):
    result = {
        "session": session,
        "left": a,
        "right": b,
        "state": "insufficient_data",
        "t_statistic": None,
        "welch_p": None,
        "welch_p_adjusted": None,
        "mann_whitney_p": None,
        "mann_whitney_p_adjusted": None,
        "mean_difference_ms": None,
        "median_difference_ms": None,
        "cohens_d": None,
        "ci95_ms": None,
    }
    if min(len(left), len(right)) < config.TIMING_MIN_SAMPLES:
        result["reason"] = (
            f"At least {config.TIMING_MIN_SAMPLES} valid M2 samples per condition per session are required."
        )
        return result
    variance_a, variance_b = statistics.variance(left), statistics.variance(right)
    if variance_a == 0 and variance_b == 0:
        result["reason"] = (
            "Zero variance prevents a reliable Welch comparison at this measurement resolution."
        )
        return result
    test = stats.ttest_ind(left, right, equal_var=False)
    crosscheck = stats.mannwhitneyu(
        left, right, alternative="two-sided", method="asymptotic"
    )
    ci = test.confidence_interval(confidence_level=0.95)
    pooled = math.sqrt(
        ((len(left) - 1) * variance_a + (len(right) - 1) * variance_b)
        / (len(left) + len(right) - 2)
    )
    diff = statistics.mean(left) - statistics.mean(right)
    result.update(
        state="tested",
        t_statistic=float(test.statistic),
        welch_p=float(test.pvalue),
        mann_whitney_p=float(crosscheck.pvalue),
        mean_difference_ms=diff,
        median_difference_ms=statistics.median(left) - statistics.median(right),
        cohens_d=diff / pooled if pooled else None,
        ci95_ms=[float(ci.low), float(ci.high)],
    )
    return result


def analyse(runtime):
    rows = runtime.get("trials", [])
    options = runtime.get("options", {})
    conditions = ["success", "failure"] + (
        ["error"] if options.get("include_error") else []
    )
    sessions = range(1, options.get("sessions", 2) + 1)
    summaries, comparisons = [], []
    for session in sessions:
        groups = {}
        for condition in conditions:
            selected = [
                r
                for r in rows
                if r["session"] == session and r["condition"] == condition
            ]
            group = {"session": session, "condition": condition}
            for metric in ("m1_ms", "m2_ms", "callback_ms"):
                values, discarded = [], Counter()
                for row in selected:
                    value = row.get(metric)
                    reason = (
                        "Warm-up (excluded by design)"
                        if row.get("warmup")
                        else row.get("discard_reason")
                    )
                    if not reason and (
                        value is None
                        or not isinstance(value, (int, float))
                        or not math.isfinite(value)
                        or value < 0
                    ):
                        reason = (
                            "App decision event not observed"
                            if metric == "m2_ms"
                            else "Missing measurement"
                        )
                    if reason:
                        discarded[reason] += 1
                    else:
                        values.append(value)
                group[metric] = summary(values, discarded)
            groups[condition] = group["m2_ms"]["values_ms"]
            summaries.append(group)
        for a, b in itertools.combinations(conditions, 2):
            comparisons.append(compare(groups[a], groups[b], session, a, b))
    tested = [c for c in comparisons if c["state"] == "tested"]
    for key in ("welch_p", "mann_whitney_p"):
        for comparison, adjusted in zip(tested, holm([c[key] for c in tested])):
            comparison[key + "_adjusted"] = adjusted
    for c in tested:
        welch = abs(c["t_statistic"]) > 4.5 and c["welch_p_adjusted"] < 0.05
        rank = c["mann_whitney_p_adjusted"] < 0.05
        c["state"] = (
            "difference"
            if welch and rank
            else "inconsistent"
            if welch != rank
            else "no_difference_observed"
        )
    pair_results = []
    for a, b in itertools.combinations(conditions, 2):
        pair = [c for c in comparisons if c["left"] == a and c["right"] == b]
        states = [c["state"] for c in pair]
        same_direction = (
            len(pair) == 2
            and all(c["mean_difference_ms"] is not None for c in pair)
            and pair[0]["mean_difference_ms"] * pair[1]["mean_difference_ms"] > 0
        )
        state = "inconclusive"
        if len(pair) == 2 and all(s == "difference" for s in states) and same_direction:
            state = "difference_observed"
        elif len(pair) == 2 and all(s == "no_difference_observed" for s in states):
            state = "no_difference_observed"
        pair_results.append({"left": a, "right": b, "state": state})
    difference = any(p["state"] == "difference_observed" for p in pair_results)
    complete = bool(pair_results) and all(
        p["state"] != "inconclusive" for p in pair_results
    )
    return {
        "state": "difference_observed"
        if difference
        else "no_difference_observed"
        if complete
        else "inconclusive",
        "primary_interval": "M2: app callback entry → configured common decision method return",
        "context_interval": "M1: authenticate() → app callback entry (includes OS and presentation time)",
        "callback_interval": "App callback entry → synchronous handler return; descriptive proxy, not M2",
        "decision_endpoint": (
            options.get("decision_class", "") + "." + options.get("decision_method", "")
        )
        if options.get("decision_class")
        else None,
        "minimum_samples": config.TIMING_MIN_SAMPLES,
        "summaries": summaries,
        "comparisons": comparisons,
        "pairs": pair_results,
        "seed": runtime.get("seed"),
        "decision_rule": "|Welch t| > 4.5, Holm-adjusted p < .05 for Welch and Mann–Whitney, same direction in two app restart batches.",
        "confidence": "low",
        "validation_level": "Not assessed",
        "calibrated": False,
        "detection_floor_ms": None,
        "limitations": [
            "No empirical detection floor has been established on this emulator. A no-difference result does not demonstrate absence of a leak.",
            "The two batches share an emulator. Independent-session and physical-device corroboration remain outstanding.",
            "A timing difference is an observation, not proof of a vulnerability or its cause.",
        ],
    }
