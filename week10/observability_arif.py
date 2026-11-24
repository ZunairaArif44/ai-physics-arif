"""Structured JSON logging for every tool call of the J/psi project pipeline (Homework 10).

Zunaira Arif, University of Manitoba. Course: Generative AI in Physics Research.

Every tool call writes one JSON line to the run's log file with these fields:

* ``timestamp``      UTC time of the log entry (ISO 8601);
* ``run_id``         identifies one run of the pipeline;
* ``event``          ``tool_call``, ``retry``, ``missing_field``, ``run_start`` or ``run_end``;
* ``tool``           tool name, e.g. ``fetch``, ``http_get``, ``llm_call``, ``agent_tool:get_dsigma_dt``;
* ``call_id``        number of the call within the run; ``parent_call_id`` is the call that made it,
                     so the log shows which call ran inside which;
* ``input``          the call's arguments, sanitized (API keys and tokens removed);
* ``output_summary`` a structured dict, or the first 200 characters of the output;
* ``elapsed_ms``     wall-clock time of the call in milliseconds;
* ``status``         ``success`` or ``failure``; on failure ``error`` holds the exception type and message.

The log can be read without running the code: each line is a JSON object, in the order the calls finished.
"""
from __future__ import annotations

import contextvars
import functools
import inspect
import itertools
import json
import logging
import os
import re
import sys
import time
from pathlib import Path

try:                                                   # python-json-logger >= 3.1
    from pythonjsonlogger.json import JsonFormatter
except ImportError:                                    # older python-json-logger
    from pythonjsonlogger.jsonlogger import JsonFormatter

tool_log = logging.getLogger("tools")

REDACTED = "[REDACTED]"
PREVIEW_CHARS = 200
# Argument names whose values are secrets. Matched against the whole name, so that "max_tokens" or
# "output_tokens" are NOT redacted (BUG_LOG.md, bug 3), while "api_key", "x-api-key" or "token" are.
_SECRET_NAME = re.compile(r"^(?:.*api[_-]?key|authorization|password|.*secret.*|cookie|"
                          r"(?:access|auth|bearer|refresh|session)?[_-]?token)$", re.IGNORECASE)
_SECRET_TEXT = re.compile(r"sk-ant-[A-Za-z0-9_\-]{8,}")

_RUN = {"run_id": "not-set"}
_counter = itertools.count(1)
_parent: contextvars.ContextVar[int | None] = contextvars.ContextVar("parent_call_id", default=None)


# --------------------------------------------------------------------------------------------
# Sanitizing and summarizing
# --------------------------------------------------------------------------------------------

def _scrub_text(text: str) -> str:
    """Remove API keys from a string: any ``sk-ant-...`` key and the value of ANTHROPIC_API_KEY."""
    text = _SECRET_TEXT.sub(REDACTED, text)
    key = os.environ.get("ANTHROPIC_API_KEY")
    if key and len(key) > 8:
        text = text.replace(key, REDACTED)
    return text


def sanitize(obj, depth: int = 0):
    """Return a JSON-serializable copy of ``obj`` with secrets removed.

    Dict entries whose name looks like a secret (api_key, token, authorization, ...) are replaced
    by ``[REDACTED]``; key-like text inside strings is redacted too. Bytes, data frames and other
    objects are replaced by a short description, so large data never enters the log.
    """
    if depth > 6:
        return "..."
    if obj is None or isinstance(obj, (bool, int)):
        return obj
    if isinstance(obj, float):
        return obj if obj == obj and abs(obj) != float("inf") else str(obj)     # NaN/inf as text
    if isinstance(obj, str):
        s = _scrub_text(obj)
        return s if len(s) <= 1000 else s[:1000] + f"... ({len(s)} chars)"
    if isinstance(obj, (bytes, bytearray)):
        return f"<{len(obj)} bytes>"
    if isinstance(obj, dict):
        return {str(k): (REDACTED if _SECRET_NAME.match(str(k)) else sanitize(v, depth + 1))
                for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        items = [sanitize(v, depth + 1) for v in obj[:50]]
        return items + [f"... {len(obj) - 50} more"] if len(obj) > 50 else items
    if hasattr(obj, "shape") and hasattr(obj, "columns"):                    # pandas DataFrame
        return f"<DataFrame {obj.shape[0]} rows x {obj.shape[1]} columns>"
    if isinstance(obj, Path):
        return str(obj)
    return _scrub_text(f"<{type(obj).__name__}>")


def summarize(output) -> dict | str:
    """Default output summary: a small structured dict, or the first 200 characters of the output."""
    if isinstance(output, dict):
        text = json.dumps(sanitize(output), default=str)
        if len(text) <= PREVIEW_CHARS:
            return sanitize(output)
        return {"type": "dict", "keys": list(output)[:20], "preview": text[:PREVIEW_CHARS]}
    if isinstance(output, (list, tuple)):
        return {"type": type(output).__name__, "length": len(output),
                "preview": json.dumps(sanitize(output), default=str)[:PREVIEW_CHARS]}
    return _scrub_text(str(output))[:PREVIEW_CHARS]


# --------------------------------------------------------------------------------------------
# The decorator
# --------------------------------------------------------------------------------------------

def logged_tool(name=None, *, skip: tuple = (), summary=None, failed=None):
    """Decorator: write one ``tool_call`` JSON log entry for every call of the decorated function.

    ``name``     tool name, or a function of the bound arguments that returns it
                 (default: the function's name);
    ``skip``     argument names left out of the log (e.g. a database connection);
    ``summary``  function output -> output summary (default: :func:`summarize`);
    ``failed``   function output -> error text if the output reports a failure without raising
                 (e.g. an agent tool that returns ``{"error": ...}``), else None.

    Exceptions are logged with ``status: failure`` and then raised again unchanged.
    """
    def wrap(func):
        sig = inspect.signature(func)

        @functools.wraps(func)
        def inner(*args, **kwargs):
            bound = sig.bind_partial(*args, **kwargs)
            arguments = {k: v for k, v in bound.arguments.items() if k not in skip}
            tool = name(arguments) if callable(name) else (name or func.__name__)
            call_id = next(_counter)
            token = _parent.set(call_id)
            parent = token.old_value if token.old_value is not contextvars.Token.MISSING else None
            t0 = time.perf_counter()
            entry = dict(event="tool_call", run_id=_RUN["run_id"], tool=tool, call_id=call_id,
                         parent_call_id=parent, input=sanitize(arguments))
            try:
                out = func(*args, **kwargs)
            except Exception as exc:
                entry.update(elapsed_ms=round((time.perf_counter() - t0) * 1000, 3), status="failure",
                             error=_scrub_text(f"{type(exc).__name__}: {exc}")[:500], output_summary=None)
                tool_log.error("tool_call %s failed", tool, extra=entry)
                raise
            finally:
                _parent.reset(token)
            problem = failed(out) if failed else None
            entry.update(elapsed_ms=round((time.perf_counter() - t0) * 1000, 3),
                         status="failure" if problem else "success",
                         output_summary=(summary or summarize)(out))
            if problem:
                entry["error"] = _scrub_text(str(problem))[:500]
            (tool_log.warning if problem else tool_log.info)("tool_call %s", tool, extra=entry)
            return out
        return inner
    return wrap


def log_event(event: str, message: str, level: int = logging.INFO, **fields) -> None:
    """Write one non-tool JSON entry (run_start, run_end, retry, missing_field, ...)."""
    tool_log.log(level, message, extra=dict(event=event, run_id=_RUN["run_id"],
                                            parent_call_id=_parent.get(), **sanitize(fields)))


# --------------------------------------------------------------------------------------------
# Logging setup
# --------------------------------------------------------------------------------------------

class _SecretFilter(logging.Filter):
    """Redact key-like text in every log message, from any library, and give every record
    an ``event`` and ``run_id`` field, so all lines of the JSON log share one schema."""

    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "event"):
            record.event = "message"
        if not hasattr(record, "run_id"):
            record.run_id = _RUN["run_id"]
        if isinstance(record.msg, str):
            record.msg = _scrub_text(record.msg)
        if record.args:
            record.args = tuple(_scrub_text(a) if isinstance(a, str) else a for a in record.args) \
                if isinstance(record.args, tuple) else record.args
        return True


def setup_json_logging(log_file: Path, run_id: str, console: bool = True) -> Path:
    """Send all log records to ``log_file`` as JSON lines (one object per line).

    The console keeps short human-readable lines. Returns the log file path.
    """
    _RUN["run_id"] = run_id
    log_file = Path(log_file)
    log_file.parent.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    for h in list(root.handlers):
        root.removeHandler(h)
    root.setLevel(logging.INFO)
    fh = logging.FileHandler(log_file, mode="w", encoding="utf-8")
    fh.setFormatter(JsonFormatter("%(levelname)s %(name)s %(message)s", timestamp=True,
                                  json_ensure_ascii=False, json_default=str))
    fh.addFilter(_SecretFilter())
    root.addHandler(fh)
    if console:
        ch = logging.StreamHandler(sys.stdout)
        ch.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%H:%M:%S"))
        ch.addFilter(_SecretFilter())
        ch.addFilter(lambda r: r.name != "tools" or r.levelno >= logging.WARNING)   # tool calls: file only
        root.addHandler(ch)
    for noisy in ("httpx", "httpx2", "httpcore", "urllib3", "matplotlib", "PIL"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    return log_file
