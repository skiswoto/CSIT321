import re

import yaml

TEMPLATES = "remediation/templates.yaml"
FIELDS = ["title", "severity", "explanation", "fix", "code_example", "source"]
SEVERITIES = {"INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"}


def load():
    with open(TEMPLATES) as f:
        return yaml.safe_load(f)


def test_file_has_entries():
    templates = load()
    assert isinstance(templates, dict) and templates


def test_keys_are_rule_ids():
    for rule_id in load():
        assert re.fullmatch(r"(SB|ENV|DY|T|I)-\d{2}", rule_id), f"{rule_id} is not a rule ID such as SB-02"


def test_every_entry_has_every_field():
    for rule_id, entry in load().items():
        for field in FIELDS:
            value = entry.get(field)
            assert isinstance(value, str) and value.strip(), f"{rule_id} is missing {field}"


def test_severity_is_a_known_value():
    for rule_id, entry in load().items():
        assert entry["severity"] in SEVERITIES, f"{rule_id} has severity {entry['severity']}"


def test_no_em_dashes():
    with open(TEMPLATES) as f:
        assert "\u2014" not in f.read(), "Use a comma, colon or full stop instead of an em dash"
