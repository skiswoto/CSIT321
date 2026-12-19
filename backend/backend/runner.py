"""Runs jobs in the background, one at a time.

The API calls submit() and returns straight away. For the December demo a
single worker thread in the API process is enough; static inspection can
use about 2.3 GB of memory per app, so jobs run one after another and the
rest wait their turn. In Increment 2 this module becomes a Redis/RQ queue
(DECISIONS T43); nothing else changes.
"""

from concurrent.futures import ThreadPoolExecutor

from backend import pipeline

_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="job")


def submit(job_id):
    _worker.submit(pipeline.run_job, job_id)
