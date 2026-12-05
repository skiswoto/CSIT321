from backend.stages import findings

TEMPLATES = {
    "SB-02": {
        "title": "Prompt not bound to a key", "severity": "HIGH", "explanation": "Why it matters.",
        "fix": "Pass a CryptoObject.", "code_example": "prompt.authenticate(info, crypto)", "source": "MASTG-TEST-0327",
        "ai_assisted": True,
    },
}


def result(rule_id, status, location="com.x.Login.show", evidence="seen"):
    return {"rule_id": rule_id, "status": status, "location": location, "evidence": evidence}


def by_rule(found):
    return {f["rule_id"]: f for f in found}


def test_one_finding_per_rule_with_every_location():
    found = by_rule(findings.from_results([
        result("SB-01", "DETECTED", "com.x.A.show"),
        result("SB-01", "DETECTED", "com.x.B.show"),
    ], {}))

    sb01 = found["SB-01"]
    assert sb01["status"] == "DETECTED"
    assert sb01["severity"] == "INFO"             # baseline from the catalogue
    assert "com.x.A.show" in sb01["evidence"]["snippet"]
    assert "com.x.B.show" in sb01["evidence"]["snippet"]


def test_template_supplies_title_severity_impact_and_fix():
    found = by_rule(findings.from_results([result("SB-01", "DETECTED"), result("SB-02", "DETECTED")], TEMPLATES))

    sb02 = found["SB-02"]
    assert sb02["title"] == "Prompt not bound to a key"
    assert sb02["impact"] == "Why it matters."
    assert sb02["remediation_id"] == "SB-02"
    fix = findings.remediation("SB-02", TEMPLATES["SB-02"])
    assert fix["explanation"] == "Pass a CryptoObject."
    assert fix["ai_assisted"] is True and fix["reviewed"] is False


def test_no_biometrics_makes_other_rules_not_applicable():
    found = by_rule(findings.from_results([result("SB-01", "NOT_DETECTED"), result("SB-02", "DETECTED")], TEMPLATES))

    assert found["SB-01"]["status"] == "NOT_DETECTED"
    assert found["SB-02"]["status"] == "NOT_APPLICABLE"
    assert "severity" not in found["SB-02"]


def test_inconclusive_keeps_its_reason_and_low_confidence():
    found = by_rule(findings.from_results([result("SB-01", "INCONCLUSIVE", evidence="code is obfuscated")], {}))

    assert found["SB-01"]["confidence"] == "low"
    assert found["SB-01"]["reason"] == "code is obfuscated"
    assert found["SB-01"]["next_step"]


def test_detected_outranks_other_results_for_the_same_rule():
    found = by_rule(findings.from_results([result("SB-01", "INCONCLUSIVE"), result("SB-01", "DETECTED")], {}))

    assert found["SB-01"]["status"] == "DETECTED"
