"""Run the key result twice and check that the outputs are bit-for-bit identical (Homework 10).

Zunaira Arif, University of Manitoba. Course: Generative AI in Physics Research.

    python check_reproducible_arif.py

Runs ``run_result_arif.py`` (replay mode) twice into two separate folders, compares the SHA-256 of
the figure, the table and the three normalized data tables, and also compares them with the result
committed in ``results/``. Writes ``results/reproducibility_check_arif.json`` and prints IDENTICAL or
DIFFERENT. The JSON logs of both runs go to ``logs/check/``.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUTPUTS = ("baseline_comparison_arif.png", "baseline_comparison_arif.csv")


def run_once(n: int) -> dict:
    """Run the key result once into reproducibility_check/run<n> and return its output hashes."""
    out = HERE / "reproducibility_check" / f"run{n}"
    env = dict(os.environ, PYTHONHASHSEED="0")
    subprocess.run([sys.executable, "run_result_arif.py", "--results", str(out), "--logs", str(HERE / "logs" / "check")],
                   cwd=HERE, env=env, check=True, stdout=subprocess.DEVNULL)
    m = json.loads((out / "result_manifest_arif.json").read_text())
    return {"outputs": m["outputs"], "pipeline_tables": m["pipeline_tables"], "scores": m["scores"],
            "log_file": m["produced_by"]["log_file"]}


def main() -> int:
    """Run twice, compare with each other and with results/, print and save the report."""
    runs = [run_once(1), run_once(2)]
    same = runs[0]["outputs"] == runs[1]["outputs"] and runs[0]["pipeline_tables"] == runs[1]["pipeline_tables"]
    committed = HERE / "results" / "result_manifest_arif.json"
    same_as_committed = None
    if committed.exists():
        c = json.loads(committed.read_text())
        same_as_committed = c["outputs"] == runs[0]["outputs"] and c["pipeline_tables"] == runs[0]["pipeline_tables"]
    report = dict(identical_between_runs=same, identical_to_committed_result=same_as_committed,
                  run1=runs[0], run2=runs[1])
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "reproducibility_check_arif.json").write_text(json.dumps(report, indent=2))
    for name in list(OUTPUTS) + list(runs[0]["pipeline_tables"]):
        h1 = runs[0]["outputs"].get(name) or runs[0]["pipeline_tables"].get(name)
        h2 = runs[1]["outputs"].get(name) or runs[1]["pipeline_tables"].get(name)
        print(f"{name:32s} run 1 {h1[:12]}  run 2 {h2[:12]}  {'same' if h1 == h2 else 'DIFFERENT'}")
    print("two runs:", "IDENTICAL" if same else "DIFFERENT")
    if same_as_committed is not None:
        print("compared with the committed result in results/:", "IDENTICAL" if same_as_committed else "DIFFERENT")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
