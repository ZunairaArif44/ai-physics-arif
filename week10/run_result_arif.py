"""Reproduce the key result of my project: Claude with my data pipeline vs. Claude alone (Homework 10).

Zunaira Arif, University of Manitoba. Course: Generative AI in Physics Research.

The key result is the score of the AI pipeline (Claude + my data-pipeline tools) on the 20 data and
kinematics items of my Week 8 gold set, against the Week 8 baseline (Claude alone, no tools).

Run (from this folder):
    python run_result_arif.py                 # replay the saved agent answers: no API key, no network
    python run_result_arif.py --agent live    # ask Claude again (needs ANTHROPIC_API_KEY in .env)

Writes:
    results/baseline_comparison_arif.png   the figure
    results/baseline_comparison_arif.csv   the per-item table
    results/result_manifest_arif.json      command, settings, log file and SHA-256 of every output
    logs/run_<UTC time>_<mode>.jsonl       the structured JSON log of this run
"""
# ---- Random seeds: set first, before anything else is imported (see REPRODUCIBILITY.md) ----
import random

import numpy as np

SEED = 42
random.seed(SEED)          # Python's generator: used only by tenacity's retry jitter (wait times, not data)
np.random.seed(SEED)       # numpy's global generator: no numpy call in this pipeline draws random numbers,
                           # but the seed is fixed so that any future one is reproducible
# ---------------------------------------------------------------------------------------------

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import logging  # noqa: E402
import math  # noqa: E402
import platform  # noqa: E402
import re  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from pathlib import Path  # noqa: E402

import matplotlib  # noqa: E402

matplotlib.use("Agg")      # file output only: the same image on every computer with the same versions
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

import agent_arif  # noqa: E402
import data_pipeline_arif as dp  # noqa: E402
from observability_arif import log_event, logged_tool, setup_json_logging  # noqa: E402

HERE = Path(__file__).resolve().parent
REFERENCE = HERE / "week08_reference_arif.json"
log = logging.getLogger("result")


def sha256_file(path: Path) -> str:
    """SHA-256 of a file's bytes."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pipeline_answer(it: dict, dsig: pd.DataFrame) -> float:
    """Answer one gold item directly from the pipeline tables, with no AI (a consistency check)."""
    q = it["question"]
    if it["category"] == "C_kinematics":
        m = re.search(r"W = ([\d.]+) GeV", q)
        W = float(m.group(1)) if m else 100.0       # G25 gives no W: sigma_L/sigma_T = Q^2/M^2 does not depend on W
        Q2 = float(re.search(r"Q\^2 = ([\d.]+) GeV\^2", q).group(1))
        k = dp.kinematics(W, Q2)
        if "sigma_L/sigma_T" in q:
            return k["sigmaL_over_sigmaT"]
        if "t0" in q:
            return k["t0_GeV2"]
        return k["xi"] if "skewness" in q else k["x_B"]
    exp = "H1" if "ins694372" in q else "ZEUS"
    tab = re.search(r"Table (\d+)", q).group(0)
    lo, hi = (float(v) for v in re.search(r"([\d.]+) < \|t\| < ([\d.]+)", q).groups())
    g = dsig[(dsig.experiment == exp) & (dsig.table == tab) & (dsig.selection == 0)
             & np.isclose(dsig.abs_t_low_GeV2, lo) & np.isclose(dsig.abs_t_high_GeV2, hi)]
    col = "total_error_nb_GeV2" if "total uncertainty" in q else "dsigma_dt_nb_GeV2"
    return float(g[col].iloc[0])


def score(items: list, answers: dict) -> pd.DataFrame:
    """Pass if |answer - gold| <= rel_tol * |gold| (rel_tol = 1 %); a missing answer fails."""
    rows = []
    for it in items:
        a, g = answers.get(it["id"]), it["answer"]
        rel = abs(a - g) / abs(g) if a is not None and math.isfinite(a) else math.inf
        rows.append(dict(id=it["id"], category=it["category"][0], gold=g, answer=a, rel_dev=rel,
                         passed=rel <= it["rel_tol"]))
    return pd.DataFrame(rows)


@logged_tool("make_figure", summary=lambda p: {"file": p.name, "sha256": sha256_file(p)})
def make_figure(items: list, base: pd.DataFrame, ai: pd.DataFrame, ai_label: str, out: Path) -> Path:
    """Per-item relative deviation from the gold value, and pass rate per category."""
    FLOOR, TOP = 1e-6, 1e4

    def dev(df):
        d = 100 * df.rel_dev.replace(np.inf, np.nan)
        return np.where(df.answer.isna(), TOP, np.clip(d, FLOOR, None))

    x = np.arange(len(items))
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw={"width_ratios": [3, 1]})
    ax[0].scatter(x - 0.12, dev(base), marker="x", s=50, color="#c44536", label="Week 8 baseline: Claude alone")
    ax[0].scatter(x + 0.12, dev(ai), marker="o", s=30, color="#2a6f97", label=ai_label)
    ax[0].axhline(1, ls="--", color="k", lw=1)
    ax[0].text(len(x) - 0.5, 1.5, "1 % tolerance", ha="right", fontsize=8)
    ax[0].axhline(TOP, ls=":", color="grey", lw=1)
    ax[0].text(-0.4, TOP * 1.6, "no answer", fontsize=8)
    ax[0].set_yscale("log")
    ax[0].set_ylim(FLOOR / 3, TOP * 10)
    ax[0].set_xticks(x)
    ax[0].set_xticklabels([it["id"] for it in items], rotation=90, fontsize=7)
    ax[0].set_ylabel("|relative deviation from gold| [%]\n(exact answers drawn at $10^{-6}$ %)")
    ax[0].legend(fontsize=8, loc="center left")
    ax[0].set_title("Per item (A = data items G01-G12, C = kinematics items G18-G25)")
    rates = pd.DataFrame({"Claude alone": base.groupby("category").passed.mean() * 100,
                          "Claude + pipeline tools": ai.groupby("category").passed.mean() * 100})
    rates.plot.bar(ax=ax[1], color=["#c44536", "#2a6f97"], rot=0)
    ax[1].set_ylim(0, 105)
    ax[1].axhline(95, ls="--", color="k", lw=1)
    ax[1].text(-0.45, 96.5, "95 % target", ha="left", fontsize=7)
    ax[1].set_ylabel("pass rate [% of items]")
    ax[1].set_xlabel("category")
    ax[1].set_title(f"Pass rate: {int(base.passed.sum())}/20 vs {int(ai.passed.sum())}/20")
    ax[1].legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=1)
    fig.tight_layout()
    fig.savefig(out, dpi=150, metadata={"Software": None})   # no version text in the file
    plt.close(fig)
    return out


@logged_tool("write_table", summary=lambda p: {"file": p.name, "sha256": sha256_file(p)})
def write_table(items: list, base: pd.DataFrame, ai: pd.DataFrame, pipe: pd.DataFrame,
                agent: dict, out: Path) -> Path:
    """Per-item table: gold value, both answers, relative deviations and pass/fail."""
    calls = {a["id"]: "+".join(c["tool"] for c in a.get("tool_calls", [])) for a in agent["answers"]}
    df = pd.DataFrame({
        "id": [it["id"] for it in items], "category": base.category, "unit": [it["unit"] for it in items],
        "gold": base.gold,
        "claude_alone_answer": base.answer, "claude_alone_rel_dev": base.rel_dev, "claude_alone_passed": base.passed,
        "ai_pipeline_answer": ai.answer, "ai_pipeline_rel_dev": ai.rel_dev, "ai_pipeline_passed": ai.passed,
        "ai_pipeline_tools_used": [calls.get(it["id"], "") for it in items],
        "pipeline_alone_answer": pipe.answer, "pipeline_alone_passed": pipe.passed})
    df.to_csv(out, index=False, float_format="%.10g", lineterminator="\n")
    return out


def write_summary(m: dict, out: Path) -> None:
    """A short human-readable summary of the committed result (regenerated by every run)."""
    s, a = m["scores"], m["agent"]
    settings = a["settings"] if isinstance(a["settings"], str) else json.dumps(a["settings"])
    out.write_text(
        "# Key result: Claude with my data pipeline vs. Claude alone\n\n"
        "Written automatically by `run_result_arif.py`; do not edit by hand.\n\n"
        "| Condition | Passed (of 20) | Unanswered |\n|---|---|---|\n"
        f"| Claude alone (Week 8 baseline, no tools) | {s['claude_alone_passed']} | {s['claude_alone_unanswered']} |\n"
        f"| AI pipeline: Claude + data-pipeline tools | {s['ai_pipeline_passed']} | {s['ai_pipeline_unanswered']} |\n"
        f"| Data pipeline alone, no AI (consistency check) | {s['pipeline_alone_passed']} | 0 |\n\n"
        "An answer passes if it is within 1 % of the gold value.\n\n"
        f"* Figure: `baseline_comparison_arif.png` (sha256 `{m['outputs']['baseline_comparison_arif.png'][:16]}...`)\n"
        f"* Table: `baseline_comparison_arif.csv` (sha256 `{m['outputs']['baseline_comparison_arif.csv'][:16]}...`)\n"
        f"* Agent answers: {a['model']}, run of {a['answers_date']} UTC; settings: {settings}\n"
        f"* Produced by: `{m['produced_by']['command']}` ({a['mode']} mode)\n"
        f"* JSON log of that run: `{m['produced_by']['log_file']}`\n"
        "* Reproduce: `make result` or `python run_result_arif.py` (from the week10 folder)\n")


def main(argv=None) -> int:
    """Run pipeline, agent (replay or live) and scoring; write the figure, table, manifest and log."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--agent", choices=["replay", "live"], default="replay",
                    help="replay saved answers (default) or ask Claude again (needs an API key)")
    ap.add_argument("--offline", action="store_true", help="never contact HEPData/INSPIRE; use the cache only")
    ap.add_argument("--results", type=Path, default=HERE / "results", help="output folder")
    ap.add_argument("--logs", type=Path, default=HERE / "logs", help="log folder")
    args = ap.parse_args(argv)

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + args.agent
    log_file = setup_json_logging(args.logs / f"run_{run_id}.jsonl", run_id)
    args.results.mkdir(parents=True, exist_ok=True)
    command = "python run_result_arif.py " + " ".join(argv if argv is not None else sys.argv[1:])
    t_start = time.perf_counter()
    versions = dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__,
                    matplotlib=matplotlib.__version__, pipeline=dp.PIPELINE_VERSION)
    log_event("run_start", f"run {run_id} started", command=command.strip(), seeds={"random": SEED, "numpy": SEED},
              agent_mode=args.agent, model=agent_arif.MODEL, llm_settings=agent_arif.LLM_SETTINGS,
              versions=versions, git_commit=dp._git_commit())

    # 1. Data pipeline (cache-first: no API call when cache_arif.sqlite is present)
    result = dp.run_pipeline(offline=args.offline)
    dsig = result["tables"]["dsigma_dt"]

    # 2. Gold items, Week 8 baseline, and the pipeline-alone consistency check
    ref = json.loads(REFERENCE.read_text())
    items = ref["items"]
    base = score(items, {it["id"]: agent_arif.json_value(it["baseline_raw"]) for it in items})
    pipe = score(items, {it["id"]: pipeline_answer(it, dsig) for it in items})

    # 3. The AI pipeline: live Claude calls, or replay of the saved answers
    agent = agent_arif.run_live(items) if args.agent == "live" else agent_arif.run_replay()
    ai = score(items, {a["id"]: agent_arif.json_value(a["raw"]) for a in agent["answers"]})
    ai_label = f"Claude + pipeline tools ({agent['model']}, run of {agent.get('date_utc', agent.get('date'))})"

    # 4. The result: figure, table, manifest
    fig = make_figure(items, base, ai, ai_label, args.results / "baseline_comparison_arif.png")
    table = write_table(items, base, ai, pipe, agent, args.results / "baseline_comparison_arif.csv")
    scores = {"claude_alone_passed": int(base.passed.sum()), "claude_alone_unanswered": int(base.answer.isna().sum()),
              "ai_pipeline_passed": int(ai.passed.sum()), "ai_pipeline_unanswered": int(ai.answer.isna().sum()),
              "pipeline_alone_passed": int(pipe.passed.sum()), "items": len(items)}
    manifest = dict(
        result="AI pipeline (Claude + data-pipeline tools) vs Claude alone on 20 gold items of the Week 8 set",
        reproduce={"make": "make result", "python": "python run_result_arif.py"},
        produced_by=dict(run_id=run_id, log_file=f"logs/{log_file.name}", command=command.strip()),
        scores=scores,
        agent=dict(mode=args.agent, model=agent["model"], answers_date=agent.get("date_utc", agent.get("date")),
                   settings=agent.get("settings", "not recorded (Week 9 run: API defaults)"),
                   replay_check=agent.get("replay_check")),
        seeds={"random": SEED, "numpy": SEED},
        outputs={p.name: sha256_file(p) for p in (fig, table)},
        pipeline_tables={k: v["sha256"] for k, v in result["provenance"]["outputs"]["tables"].items()},
        versions=versions)
    (args.results / "result_manifest_arif.json").write_text(json.dumps(manifest, indent=2, default=str))
    write_summary(manifest, args.results / "RESULT_arif.md")

    log_event("run_end", f"run {run_id} finished", scores=scores, outputs=manifest["outputs"],
              elapsed_ms=round((time.perf_counter() - t_start) * 1000, 1))
    print(f"\nClaude alone (Week 8):            {scores['claude_alone_passed']}/20 passed, "
          f"{scores['claude_alone_unanswered']} unanswered")
    print(f"AI pipeline (Claude + tools):     {scores['ai_pipeline_passed']}/20 passed, "
          f"{scores['ai_pipeline_unanswered']} unanswered   [{args.agent}]")
    print(f"pipeline alone (check, no AI):    {scores['pipeline_alone_passed']}/20 passed")
    for name, h in manifest["outputs"].items():
        print(f"{name:34s} sha256 {h[:16]}...")
    print(f"JSON log of this run:             logs/{log_file.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
