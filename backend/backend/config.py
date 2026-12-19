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

# Role policy. Daily counters reset at midnight UTC; changing a role in the
# browser never changes these server-side permissions.
GUEST_DAILY_LIMIT = int(os.environ.get("TOUCHSTONE_GUEST_DAILY_LIMIT", "3"))
REGISTERED_DAILY_LIMIT = int(os.environ.get("TOUCHSTONE_REGISTERED_DAILY_LIMIT", "20"))
REGISTERED_RETENTION_DAYS = int(os.environ.get("TOUCHSTONE_RETENTION_DAYS", "30"))
SESSION_HOURS = int(os.environ.get("TOUCHSTONE_SESSION_HOURS", "12"))
SECURE_COOKIES = os.environ.get("TOUCHSTONE_SECURE_COOKIES", "false").lower() == "true"
PUBLIC_ORIGIN = os.environ.get("TOUCHSTONE_PUBLIC_ORIGIN", "").rstrip("/")

# Kept trials per condition per batch, fixed before collection (PRD 7.4).
TIMING_MIN_SAMPLES = 100
RUNTIME_TRIAL_TIMEOUT = 15
RUNTIME_JOB_TIMEOUT = 3600
