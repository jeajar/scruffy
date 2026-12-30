"""Background task routes for cron job replacement."""

import logging
from dataclasses import asdict

from fastapi import APIRouter, BackgroundTasks

from scruffy.frameworks_and_drivers.api.auth import ApiKeyAuth
from scruffy.frameworks_and_drivers.api.dependencies import ContainerDep
from scruffy.frameworks_and_drivers.api.routes.media import media_info_to_dict

logger = logging.getLogger(__name__)

router = APIRouter(tags=["tasks"])


async def _run_task(container, job_type: str):
    """Background task to run a job."""
    outcome = await container.run_job_use_case.execute(job_type)
    if outcome.success:
        logger.info("%s task completed", job_type.capitalize())


@router.post("/check")
async def trigger_check(
    container: ContainerDep,
    _auth: ApiKeyAuth,
    background_tasks: BackgroundTasks,
):
    """
    Trigger the check media use case.

    This endpoint replaces the cron job that runs `scruffy check`.
    Requires API key authentication via X-Api-Key header.

    The check runs in the background and returns immediately.
    """
    logger.info("Check task triggered via API")

    background_tasks.add_task(_run_task, container, "check")

    return {
        "status": "started",
        "task": "check",
        "message": "Check task started in background",
    }


@router.post("/check/sync")
async def trigger_check_sync(
    container: ContainerDep,
    _auth: ApiKeyAuth,
):
    """
    Trigger the check media use case synchronously.

    This endpoint runs the check and waits for completion,
    returning the results. Useful for debugging or when you
    need to see the output immediately.

    Requires API key authentication via X-Api-Key header.
    """
    logger.info("Sync check task triggered via API")

    outcome = await container.run_job_use_case.execute("check")
    if not outcome.success:
        return {"status": "failed", "task": "check", "error": outcome.error_message}

    # Sort by days_left ascending
    media_list = [
        {
            "request": result.request.json(),
            "media": media_info_to_dict(result.media),
            "retention": asdict(result.retention),
        }
        for result in sorted(outcome.results, key=lambda r: r.retention.days_left)
    ]
    return {
        "status": "completed",
        "task": "check",
        "results": media_list,
        "count": len(media_list),
    }


@router.post("/process")
async def trigger_process(
    container: ContainerDep,
    _auth: ApiKeyAuth,
    background_tasks: BackgroundTasks,
):
    """
    Trigger the process media use case.

    This endpoint replaces the cron job that runs `scruffy process`.
    It will send reminders and delete media based on retention policy.

    Requires API key authentication via X-Api-Key header.

    The process runs in the background and returns immediately.
    """
    logger.info("Process task triggered via API")

    background_tasks.add_task(_run_task, container, "process")

    return {
        "status": "started",
        "task": "process",
        "message": "Process task started in background",
    }


@router.post("/process/sync")
async def trigger_process_sync(
    container: ContainerDep,
    _auth: ApiKeyAuth,
):
    """
    Trigger the process media use case synchronously.

    This endpoint runs the process and waits for completion.
    Useful for debugging or when you need confirmation of completion.

    Requires API key authentication via X-Api-Key header.
    """
    logger.info("Sync process task triggered via API")

    outcome = await container.run_job_use_case.execute("process")
    if not outcome.success:
        return {"status": "failed", "task": "process", "error": outcome.error_message}
    return {
        "status": "completed",
        "task": "process",
        "message": "Process task completed successfully",
    }
