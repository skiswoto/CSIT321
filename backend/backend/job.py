"""What every stage receives and returns (PRD 6.1).

Each stage is a function run(job) -> StageResult. Stages pass data to each
other only through JSON files in the job's folder, so each one can be read,
tested and explained on its own.
"""

import json
from dataclasses import dataclass
from pathlib import Path

# Files in the job folder, in the order the stages write them.
APK = "app.apk"
SOURCE = "source.zip"
APK_INFO = "apk_info.json"            # stage 1
STATIC_RESULT = "static_result.json"  # stage 2
FINDINGS = "findings.json"            # stage 6
REPORT = "report.json"                # stage 7


@dataclass
class StageResult:
    state: str                 # SUCCESS, PARTIAL, FAILED or SKIPPED (PRD 5.1.5)
    reason: str | None = None  # required for anything but SUCCESS
    output: str | None = None  # the file the stage wrote, if any


@dataclass
class Job:
    job_id: str
    folder: Path

    def path(self, name):
        return self.folder / name

    def read(self, name):
        """A JSON file written by an earlier stage, or None if it was not written."""
        path = self.path(name)
        return json.loads(path.read_text()) if path.exists() else None

    def write(self, name, data):
        # Readers poll progress while the worker writes it. A replace prevents
        # partially written JSON from reaching the API or final report.
        temporary = self.path(name + ".tmp")
        temporary.write_text(json.dumps(data, indent=2, allow_nan=False), encoding="utf-8")
        temporary.replace(self.path(name))
        return name
