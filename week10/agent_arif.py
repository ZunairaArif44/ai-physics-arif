"""The AI agent of the J/psi project: Claude answers the gold-set items with the pipeline's tools.

Zunaira Arif, University of Manitoba. Course: Generative AI in Physics Research (Homework 10).

Moved here from the Week 9 lab notebook (section 6b) so that it can be logged and rerun from a script.

Two modes
---------
* ``live``:   calls the Claude API. Every model call is logged as tool ``llm_call`` and every tool the
              model uses as ``agent_tool:<name>``. The answers, the exact model settings and a SHA-256
              of every tool output are saved to ``ai_pipeline_responses_arif.json``.
* ``replay``: reads that file instead of calling the API (no key, no network, identical output).
              Every recorded tool call is executed again through the logged tools, and its output hash
              is compared with the recorded one, so a change in the data or the tools is detected.

Randomness control (see REPRODUCIBILITY.md): ``claude-sonnet-5-5`` refuses ``temperature``, ``top_p``
and ``top_k`` (HTTP 400), so temperature=0 cannot be set. The lowest deterministic setting available
is used instead: thinking ``between_tools`` (no thinking before answering, the model's lowest thinking
setting) and a fixed effort level, both sent explicitly and saved with the answers.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
from pathlib import Path

from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential, wait_random

import data_pipeline_arif as dp
from observability_arif import log_event, logged_tool

HERE = Path(__file__).resolve().parent
RESPONSES = HERE / "ai_pipeline_responses_arif.json"

MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")
# Every setting that can change the model's answer, sent explicitly and recorded with the answers.
LLM_SETTINGS = {
    "max_tokens": 1024,
    "thinking": {"type": "between_tools"},   # lowest thinking setting of claude-sonnet-5-5
    "output_config": {"effort": "medium"},   # pinned, so a change of the API default cannot change the run
    "temperature": "not settable: claude-sonnet-5-5 returns HTTP 400 for temperature/top_p/top_k",
}
MAX_CALLS = 6                                # model calls per item
SYSTEM = ("You are a physics research assistant. Use the tools for every number: they read the H1 and ZEUS J/psi "
          "data from my data pipeline and compute kinematics. Never answer from memory. When the question names "
          "a Q^2 range, use the data selection with that range. End your reply with JSON only on the last line, "
          'in the form {"value": <number>, "unit": "<unit>"}.')

log = logging.getLogger("agent")


def api_key() -> str | None:
    """Read ANTHROPIC_API_KEY from a Colab secret, a .env file (this folder, ../week09, ../week08,
    ../week07) or the environment. The key is never printed or logged."""
    try:
        from google.colab import userdata
        return userdata.get("ANTHROPIC_API_KEY")
    except Exception:
        pass
    try:
        from dotenv import load_dotenv
        for folder in (HERE, HERE.parent / "week09", HERE.parent / "week08", HERE.parent / "week07"):
            load_dotenv(folder / ".env")
    except ImportError:
        pass
    return os.environ.get("ANTHROPIC_API_KEY")


def output_hash(out) -> str:
    """SHA-256 of a tool output in a fixed JSON form (sorted keys, 12 significant digits)."""
    def norm(x):
        if isinstance(x, float):
            return float(f"{x:.12g}") if x == x else "NaN"
        if isinstance(x, dict):
            return {k: norm(v) for k, v in x.items()}
        if isinstance(x, list):
            return [norm(v) for v in x]
        return x
    return hashlib.sha256(json.dumps(norm(out), sort_keys=True, default=str).encode()).hexdigest()


def json_value(text: str | None):
    """The number in the last ``"value": <number>`` of a reply, or None. Only this number is scored."""
    m = re.findall(r'"value"\s*:\s*(-?[0-9.]+(?:[eE][-+]?\d+)?)', text or "")
    return float(m[-1]) if m else None


# --------------------------------------------------------------------------------------------
# Live mode
# --------------------------------------------------------------------------------------------

def _transient_llm_error(exc: BaseException) -> bool:
    """Retry rate limits, overload, server and connection errors; never a bad request or a bad key."""
    import anthropic
    if isinstance(exc, (anthropic.APIConnectionError, anthropic.RateLimitError, anthropic.InternalServerError)):
        return True
    return isinstance(exc, anthropic.APIStatusError) and exc.status_code in (429, 500, 502, 503, 504, 529)


def _log_llm_retry(state) -> None:
    """tenacity callback: log a failed llm_call attempt and the coming wait as a JSON retry event."""
    exc = state.outcome.exception()
    log_event("retry", f"llm_call attempt {state.attempt_number} failed; retrying in {state.next_action.sleep:.1f} s",
              logging.WARNING, tool="llm_call", attempt=state.attempt_number,
              error=f"{type(exc).__name__}: {str(exc)[:200]}", wait_s=round(state.next_action.sleep, 3))


def _llm_input_summary(messages: list) -> dict:
    """Short log summary of a request: number of messages and the last message (tool results cut to 200 chars)."""
    last = messages[-1]["content"]
    if isinstance(last, list):                                     # tool results
        last = [{"type": c.get("type"), "tool_use_id": c.get("tool_use_id"),
                 "content": str(c.get("content", ""))[:200]} for c in last if isinstance(c, dict)]
    return {"n_messages": len(messages), "last_message": last}


def _llm_output_summary(r) -> dict:
    """Log summary of a reply: stop reason, token usage, block types, tool requests and the first 200 chars of text."""
    text = "".join(getattr(b, "text", "") for b in r.content if b.type == "text")
    return {"stop_reason": r.stop_reason, "model": r.model,
            "usage": {"input_tokens": r.usage.input_tokens, "output_tokens": r.usage.output_tokens},
            "blocks": [b.type for b in r.content],
            "tool_uses": [{"name": b.name, "input": b.input} for b in r.content if b.type == "tool_use"],
            "text": text[:200]}


@retry(stop=stop_after_attempt(4), wait=wait_exponential(min=2, max=30) + wait_random(0, 1),
       retry=retry_if_exception(_transient_llm_error), before_sleep=_log_llm_retry, reraise=True)
@logged_tool("llm_call", skip=("client", "messages"), summary=_llm_output_summary)
def llm_call(client, item_id: str, turn: int, model: str, settings: dict, messages: list, request: dict):
    """One call of the Claude Messages API (logged; transient errors retried with tenacity).

    ``request`` is a short summary of ``messages`` (number of messages and the last one), written to
    the log in place of the full conversation."""
    return client.messages.create(
        model=model, max_tokens=settings["max_tokens"], system=SYSTEM, tools=dp.AGENT_TOOLS,
        messages=messages,
        extra_body={"thinking": settings["thinking"], "output_config": settings["output_config"]})


@logged_tool(lambda a: f"agent_item:{a['it']['id']}", skip=("client",),
             summary=lambda a: dict(answer=json_value(a["raw"]), stop_reason=a["stop_reason"],
                                    llm_calls=a["llm_calls"], tools=[c["tool"] for c in a["tool_calls"]]),
             failed=lambda a: None if json_value(a["raw"]) is not None else "no JSON value in the reply")
def run_item(client, it: dict) -> dict:
    """Let Claude answer one gold item, executing its tool calls through the logged pipeline tools."""
    messages = [{"role": "user", "content": f"{it['question']}\nGive the answer in {it['unit']}."}]
    calls, usage = [], {"input_tokens": 0, "output_tokens": 0}
    for turn in range(1, MAX_CALLS + 1):
        r = llm_call(client, it["id"], turn, MODEL, LLM_SETTINGS, messages, _llm_input_summary(messages))
        usage["input_tokens"] += r.usage.input_tokens
        usage["output_tokens"] += r.usage.output_tokens
        messages.append({"role": "assistant", "content": r.content})
        if r.stop_reason != "tool_use":
            text = "".join(b.text for b in r.content if b.type == "text")
            return dict(id=it["id"], raw=text, tool_calls=calls, stop_reason=r.stop_reason,
                        llm_calls=turn, usage=usage)
        results = []
        for b in r.content:
            if b.type == "tool_use":
                out = dp.call_tool(b.name, b.input)
                calls.append({"tool": b.name, "input": b.input, "output_sha256": output_hash(out)})
                results.append({"type": "tool_result", "tool_use_id": b.id, "content": json.dumps(out, default=str)})
        messages.append({"role": "user", "content": results})
    return dict(id=it["id"], raw="", tool_calls=calls, stop_reason="max_calls", llm_calls=MAX_CALLS, usage=usage)


def run_live(items: list, responses_path: Path = RESPONSES) -> dict:
    """Ask Claude all items (needs ANTHROPIC_API_KEY) and save answers, settings and tool-output hashes."""
    key = api_key()
    if not key:
        raise SystemExit("No ANTHROPIC_API_KEY found (.env file or environment). Use replay mode, "
                         "or create the .env file first.")
    from anthropic import Anthropic
    client = Anthropic(api_key=key, max_retries=0)       # retries are done (and logged) by tenacity
    answers = []
    import anthropic
    for it in items:
        try:
            a = run_item(client, it)
        except anthropic.APIStatusError as exc:          # e.g. 400 bad settings, 401 bad key: stop cleanly
            log_event("run_aborted", f"the Claude API refused the request: {exc.status_code}", logging.ERROR,
                      item=it["id"], error=str(exc)[:300])
            raise SystemExit(f"\nThe Claude API refused the request ({exc.status_code}): {str(exc)[:200]}\n"
                             f"{responses_path.name} was NOT changed. Run 'python run_result_arif.py' "
                             f"(replay mode) instead; the error is in the JSON log.") from None
        answers.append(a)
        log.info("%s %s -> %s", it["id"], [c["tool"] for c in a["tool_calls"]],
                 (a["raw"] or "(no text)").strip().splitlines()[-1][:70] if a["raw"] else "(no text)")
    agent = dict(model=MODEL, date_utc=time.strftime("%Y-%m-%d %H:%M", time.gmtime()), settings=LLM_SETTINGS,
                 system_prompt=SYSTEM, max_calls_per_item=MAX_CALLS, answers=answers)
    if responses_path.exists():                          # keep the previous answers, never overwrite silently
        backup = responses_path.with_name(responses_path.stem + "_previous.json")
        backup.write_text(responses_path.read_text())
        log.info("previous answers kept in %s", backup.name)
    responses_path.write_text(json.dumps(agent, indent=1, default=str))
    return agent


# --------------------------------------------------------------------------------------------
# Replay mode
# --------------------------------------------------------------------------------------------

@logged_tool(lambda a: f"replay_item:{a['a']['id']}",
             summary=lambda r: dict(tool_errors=r[0], hash_mismatches=r[1]),
             failed=lambda r: "recorded tool call no longer reproduces" if any(r) else None)
def _replay_item(a: dict) -> tuple[int, int]:
    """Re-execute the recorded tool calls of one answer. Returns (tool errors, hash mismatches)."""
    errors = mismatched = 0
    for c in a.get("tool_calls", []):
        out = dp.call_tool(c["tool"], c["input"])
        errors += "error" in out
        if c.get("output_sha256") and c["output_sha256"] != output_hash(out):
            mismatched += 1
            log_event("replay_mismatch", f"{a['id']}: {c['tool']} now returns different output",
                      logging.WARNING, item=a["id"], tool=c["tool"])
    return errors, mismatched


def run_replay(responses_path: Path = RESPONSES) -> dict:
    """Load saved answers and re-execute every recorded tool call through the logged tools.

    A recorded ``output_sha256`` (live runs from Week 10 on) must match the new output; answers
    saved in Week 9 have no hash, so their tool calls are re-executed and checked for errors only.
    """
    if not responses_path.exists():
        raise SystemExit(f"{responses_path.name} not found: copy it from ../week09, or run with --agent live")
    agent = json.loads(responses_path.read_text())
    n = mismatched = errors = 0
    for a in agent["answers"]:
        e, m = _replay_item(a)
        n += len(a.get("tool_calls", []))
        errors += e
        mismatched += m
    agent["replay_check"] = dict(tool_calls_reexecuted=n, errors=errors, hash_mismatches=mismatched,
                                 hashes_recorded=any(c.get("output_sha256") for a in agent["answers"]
                                                     for c in a.get("tool_calls", [])))
    log_event("replay_check", "recorded tool calls re-executed", **agent["replay_check"])
    return agent
