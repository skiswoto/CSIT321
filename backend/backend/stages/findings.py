"""Stage 6, findings and recommendations (PRD 5.1.4).

Turns the checks' results into one finding per rule, in the shared schema,
and adds the fix advice from remediation/templates.yaml. Rules decide the
status; this stage only adds titles, severities and wording.
"""

from pathlib import Path

import yaml

from backend import config, store
from backend.job import FINDINGS, STATIC_RESULT, StageResult
from backend.rules import registry

TEMPLATES = Path(__file__).resolve().parents[2] / "remediation" / "templates.yaml"

# Title and baseline severity for each rule (PRD 5.1.2). A template entry
# overrides both, so a severity can change without touching code (T44).
RULES = {
    "SB-01": ("Biometric API in use", "INFO"),
    "SB-02": ("No CryptoObject binding", "HIGH"),
    "SB-03": ("Weak key settings", "HIGH"),
    "SB-04": ("Weak authenticator or fallback", "MEDIUM"),
    "SB-08": ("Post-authentication component reachable without authentication", "HIGH"),
    "SB-12": ("Analysis-limit detection", "INFO"),
    "SB-13": ("Old fingerprint API in use", "MEDIUM"),
}

STATUS_ORDER = ["DETECTED", "INCONCLUSIVE", "NOT_DETECTED"]

NEXT_STEP = "Upload a debug build without obfuscation, or add the source code, and run the analysis again."


def load_templates():
    with open(TEMPLATES) as f:
        return yaml.safe_load(f) or {}


def run(job):
    templates = load_templates()
    static = job.read(STATIC_RESULT)
    if static is None:
        findings = [blocked(rule_id, templates) for rule_id in registry.RULE_IDS]
    else:
        findings = from_results(static["results"], templates)

    remediations = {
        f["remediation_id"]: remediation(f["remediation_id"], templates[f["remediation_id"]])
        for f in findings if f.get("remediation_id")
    }
    from backend.stages import runtime
    findings.extend(runtime.findings(job))
    store.save_findings(job.job_id, findings)
    return StageResult("SUCCESS", output=job.write(FINDINGS, {"findings": findings, "remediations": remediations}))


def from_results(results, templates):
    """One finding per rule, in the order the rules ran."""
    by_rule = {}
    for result in results:
        by_rule.setdefault(result["rule_id"], []).append(result)

    # SB-01 is the gate: with no biometric API, the other rules do not apply (FR-STA-05).
    no_biometrics = [r["status"] for r in by_rule.get("SB-01", [])] == ["NOT_DETECTED"]

    findings = []
    for rule_id, rule_results in by_rule.items():
        if no_biometrics and rule_id != "SB-01":
            findings.append(not_applicable(rule_id, templates))
        else:
            findings.append(finding(rule_id, rule_results, templates))
    return findings


def finding(rule_id, results, templates):
    """Merge one rule's results: DETECTED wins, then INCONCLUSIVE, then NOT_DETECTED."""
    status = min((r["status"] for r in results), key=STATUS_ORDER.index)
    chosen = [r for r in results if r["status"] == status]
    f = base(rule_id, status, templates)

    if status == "DETECTED":
        template = templates.get(rule_id, {})
        f["severity"] = template.get("severity") or RULES.get(rule_id, (None, "MEDIUM"))[1]
        f["validation_level"] = "Potential"
        f["affected_component"] = chosen[0]["location"]
        f["evidence"] = {
            "method": chosen[0]["location"],
            "snippet": "\n".join(f"{r['location']}: {r['evidence']}" for r in chosen),
        }
        if template:
            f["impact"] = template["explanation"].strip()
            f["remediation_id"] = rule_id
    elif status == "INCONCLUSIVE":
        f["confidence"] = "low"
        f["reason"] = " ".join(r["evidence"] for r in chosen)
        f["next_step"] = NEXT_STEP
    return f


def not_applicable(rule_id, templates):
    f = base(rule_id, "NOT_APPLICABLE", templates)
    f["reason"] = "No biometric API was found in the app, so this check does not apply."
    return f


def blocked(rule_id, templates):
    """A rule that could not run because static inspection did not finish (T17)."""
    f = base(rule_id, "INCONCLUSIVE", templates)
    f["confidence"] = "low"
    f["reason"] = "Static inspection did not complete, so this check could not run."
    f["next_step"] = "Check that the upload is a valid debug APK and submit it again."
    return f


def base(rule_id, status, templates):
    title = templates.get(rule_id, {}).get("title") or RULES.get(rule_id, (rule_id, None))[0]
    return {
        "rule_id": rule_id,
        "title": title,
        "status": status,
        "validation_level": "Not assessed",
        # Structural rules are reliable when they can see the code (PRD 5.3).
        # A heuristic rule, when one is added, must not claim more than medium.
        "confidence": "high",
        "technique": "static",
        "tool": config.TOOL,
        "tool_version": config.TOOL_VERSION,
        "rule_set_version": config.RULE_SET_VERSION,
    }


def remediation(rule_id, template):
    """A template in the frontend's Remediation shape (types.ts; FR-FND-11)."""
    return {
        "remediation_id": rule_id,
        "explanation": template["fix"].strip(),
        "secure_pattern": template["code_example"].rstrip(),
        "reference": template["source"].strip(),
        "retest": f"Rebuild the app, upload it again and check that {rule_id} is no longer detected.",
        "ai_assisted": bool(template.get("ai_assisted", False)),
        "reviewed": bool(template.get("reviewed", False)),
    }
