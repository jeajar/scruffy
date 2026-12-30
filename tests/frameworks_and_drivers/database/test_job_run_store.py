"""Tests for job run store."""

import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
from sqlmodel import Session, select

from scruffy.frameworks_and_drivers.database.database import (
    get_engine,
    reset_engine_for_testing,
)
from scruffy.frameworks_and_drivers.database.job_run_model import JobRunModel
from scruffy.frameworks_and_drivers.database.job_run_store import JobRunStore


@pytest.fixture
def _temp_db():
    """Provide temp dir for DB and patch settings."""
    reset_engine_for_testing()
    with tempfile.TemporaryDirectory() as tmpdir:
        with patch(
            "scruffy.frameworks_and_drivers.database.database.settings"
        ) as mock_settings:
            mock_settings.data_dir = Path(tmpdir)
            yield


def test_job_run_store_add_persists_summary(_temp_db):
    """Test that JobRunStore.add stores summary JSON."""
    summary = {
        "reminders_sent": [{"email": "a@b.com", "title": "X", "days_left": 3}],
        "needs_attention": [],
        "deletions": [],
    }
    JobRunStore(get_engine()).add("process", True, None, summary)

    engine = get_engine()
    with Session(engine) as session:
        rows = list(session.exec(select(JobRunModel)))
    assert len(rows) == 1
    assert rows[0].job_type == "process"
    assert rows[0].success is True
    assert rows[0].summary is not None
    parsed = json.loads(rows[0].summary)
    assert parsed["reminders_sent"] == summary["reminders_sent"]
    assert parsed["deletions"] == summary["deletions"]


def test_job_run_store_add_without_summary(_temp_db):
    """Test that JobRunStore.add with no summary stores None."""
    JobRunStore(get_engine()).add("check", True, None)

    engine = get_engine()
    with Session(engine) as session:
        rows = list(session.exec(select(JobRunModel)))
    assert len(rows) == 1
    assert rows[0].summary is None


def test_list_runs_filters_by_job_type(_temp_db):
    """The last run of a job is found however many other runs came after it."""
    store = JobRunStore(get_engine())
    store.add("process", True)
    store.add("check", True)
    store.add("check", False, "down")

    runs, total = store.list_runs(limit=1, job_type="process")

    assert total == 1
    assert runs[0].job_type == "process"
    assert runs[0].finished_at.tzinfo is not None
    assert store.list_runs()[1] == 3
