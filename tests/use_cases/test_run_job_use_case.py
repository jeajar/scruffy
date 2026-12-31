"""Tests for RunJobUseCase."""

import asyncio
from unittest.mock import AsyncMock, Mock

import pytest

from scruffy.use_cases.dtos.media_check_result_dto import CheckedRequestsDTO
from scruffy.use_cases.run_job_use_case import RunJobUseCase


def _use_case(process, on_media_changed=None):
    check = Mock()
    check.execute = AsyncMock(return_value=CheckedRequestsDTO())
    process_use_case = Mock()
    process_use_case.execute = process
    return RunJobUseCase(check, process_use_case, Mock(), Mock(), on_media_changed)


@pytest.mark.asyncio
async def test_partial_failure_is_recorded_as_failed():
    summary = {"failures": [{"title": "T", "action": "deletion", "error": "down"}]}
    changed = Mock()
    use_case = _use_case(AsyncMock(return_value=summary), changed)

    outcome = await use_case.execute("process")

    assert outcome.success is False
    use_case.job_run_repository.add.assert_called_once_with(
        "process", False, outcome.error_message, summary
    )
    changed.assert_called_once_with()


@pytest.mark.asyncio
async def test_exception_is_recorded_not_raised():
    use_case = _use_case(AsyncMock(side_effect=RuntimeError("boom")))

    outcome = await use_case.execute("process")

    assert (outcome.success, outcome.error_message) == (False, "boom")
    use_case.job_run_repository.add.assert_called_once_with(
        "process", False, "boom", None
    )


@pytest.mark.asyncio
async def test_process_runs_do_not_overlap():
    running, peak = 0, 0

    async def process():
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0.01)
        running -= 1
        return {}

    use_case = _use_case(process)

    await asyncio.gather(use_case.execute("process"), use_case.execute("process"))

    assert peak == 1


@pytest.mark.asyncio
async def test_digest_is_recorded():
    use_case = _use_case(AsyncMock())
    summary = {"sent": 2, "failures": []}
    use_case.digest_use_case.execute = AsyncMock(return_value=summary)

    outcome = await use_case.execute("digest")

    assert outcome.success is True
    use_case.process_use_case.execute.assert_not_called()
    use_case.job_run_repository.add.assert_called_once_with(
        "digest", True, None, summary
    )


@pytest.mark.asyncio
async def test_unknown_job_type_raises():
    with pytest.raises(ValueError):
        await _use_case(AsyncMock()).execute("nope")
