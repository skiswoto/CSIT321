"""Settings shared by the backend modules."""

import os
from pathlib import Path

# Where uploads, job folders and the database live. Kept out of git.
DATA_DIR = Path(os.environ.get("TOUCHSTONE_DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
DB_PATH = DATA_DIR / "touchstone.db"
JOBS_DIR = DATA_DIR / "jobs"

# Upload limit from FR-SUB-04 and NFR-PERF-02 (provisional).
MAX_UPLOAD_MB = 100

# Recorded on every finding (FR-FND-01).
TOOL = "touchstone"
TOOL_VERSION = "0.1.0"
RULE_SET_VERSION = "0.1.0"
SCHEMA_VERSION = "1.0"
