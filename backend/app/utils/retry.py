import asyncio
import logging
from collections.abc import Callable
from typing import TypeVar


T = TypeVar("T")
logger = logging.getLogger(__name__)


async def run_sync_with_retry(
    operation: Callable[[], T],
    *,
    should_retry: Callable[[Exception], bool],
    max_retries: int,
    base_delay_seconds: float,
    operation_name: str,
) -> T:
    """Run a blocking provider call with bounded exponential backoff."""
    for attempt in range(max_retries + 1):
        try:
            return await asyncio.to_thread(operation)
        except Exception as error:
            if attempt >= max_retries or not should_retry(error):
                raise
            delay = base_delay_seconds * (2**attempt)
            logger.warning(
                "Transient provider failure; retrying",
                extra={
                    "operation": operation_name,
                    "attempt": attempt + 1,
                    "max_retries": max_retries,
                    "delay_seconds": delay,
                    "error_type": type(error).__name__,
                },
            )
            await asyncio.sleep(delay)

    raise RuntimeError("Retry loop ended unexpectedly")
