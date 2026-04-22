from __future__ import annotations

import json
import logging
import os
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _langfuse_client() -> Any | None:
    if not (os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")):
        return None
    try:
        from langfuse import Langfuse

        return Langfuse()
    except Exception:
        logger.exception("Unable to initialize LangFuse client")
        return None


@contextmanager
def trace_span(workflow_id: str, step: str) -> Iterator[None]:
    """Record local trace metadata and leave room for LangFuse integration."""
    trace_path = os.getenv("DATAFLOWAI_TRACE_FILE")
    if trace_path:
        path = Path(trace_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"workflow_id": workflow_id, "step": step}) + "\n")
    client = _langfuse_client()
    span = None
    if client is not None:
        try:
            trace = client.trace(
                id=workflow_id,
                name="dataflowai.workflow",
                metadata={"workflow_id": workflow_id},
            )
            span = trace.span(name=step, metadata={"workflow_id": workflow_id, "step": step})
        except Exception:
            logger.exception("Unable to create LangFuse span")
    logger.info("trace span start", extra={"workflow_id": workflow_id, "step": step})
    try:
        yield
    finally:
        if span is not None:
            try:
                span.end()
                client.flush()
            except Exception:
                logger.exception("Unable to flush LangFuse span")
        logger.info("trace span end", extra={"workflow_id": workflow_id, "step": step})
