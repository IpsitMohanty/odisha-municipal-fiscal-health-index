"""Repeat synthetic generation, matching, and evaluation with five seeds."""

import json
import argparse
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
RUNS_DIR = ROOT / "seed_runs"
FOOTPRINTS_FILE = ROOT / "google_open_buildings.geojson"
GENERATOR = ROOT / "generate_synthetic_register.py"
MATCHER = ROOT / "match_synthetic_holdings.py"
EVALUATOR = ROOT / "evaluate_synthetic_matching.py"
DEFAULT_SEEDS = (20261232, 20261233, 20261234, 20261235, 20261236)


def pct(value):
    return "N/A" if value is None else f"{100 * value:.1f}%"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--seeds",
        nargs="+",
        type=int,
        default=DEFAULT_SEEDS,
        help="Seed values to run; each uses an isolated seed_<value> folder.",
    )
    args = parser.parse_args()
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    results = []
    for seed in args.seeds:
        run_dir = RUNS_DIR / f"seed_{seed}"
        run_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                sys.executable,
                str(GENERATOR),
                "--seed",
                str(seed),
                "--out-dir",
                str(run_dir),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        subprocess.run(
            [
                sys.executable,
                str(MATCHER),
                "--footprints",
                str(FOOTPRINTS_FILE),
                "--register",
                str(run_dir / "synthetic_holding_register.csv"),
                "--out-dir",
                str(run_dir),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        subprocess.run(
            [
                sys.executable,
                str(EVALUATOR),
                "--footprints",
                str(FOOTPRINTS_FILE),
                "--run-dir",
                str(run_dir),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        evaluation = json.loads(
            (run_dir / "synthetic_matching_evaluation_summary.json").read_text(
                encoding="utf-8"
            )
        )
        expected_settings = {
            "metric_crs": "EPSG:32645",
            "minimum_footprint_area_sq_m": 20.0,
            "maximum_match_distance_m": 10.0,
            "under_declaration_threshold": 0.1,
            "ambiguity_margin_m": 1.0,
        }
        if evaluation["baseline_settings"] != expected_settings:
            raise RuntimeError(f"Unexpected matching settings for seed {seed}.")
        baseline = evaluation["baseline"]
        no_holding = baseline["gap_flags"]["no_matching_holding"][
            "all_eligible"
        ]
        under = baseline["gap_flags"]["possible_under_declaration"][
            "all_eligible"
        ]
        results.append(
            {
                "seed": seed,
                "matched_holdings": baseline["holdings_matched"],
                "correct_matches": baseline["correct_building_matches"],
                "match_accuracy": baseline["match_accuracy"],
                "no_holding_precision": no_holding["precision"],
                "no_holding_recall": no_holding["recall"],
                "under_declaration_precision": under["precision"],
                "under_declaration_recall": under["recall"],
            }
        )

    fields = (
        "match_accuracy",
        "no_holding_precision",
        "no_holding_recall",
        "under_declaration_precision",
        "under_declaration_recall",
    )
    ranges = {
        field: (
            min(row[field] for row in results),
            max(row[field] for row in results),
        )
        for field in fields
    }
    seed_lines = [
        f"| {row['seed']} | {row['correct_matches']}/{row['matched_holdings']} "
        f"| {pct(row['match_accuracy'])} | "
        f"{pct(row['no_holding_precision'])} | {pct(row['no_holding_recall'])} "
        f"| {pct(row['under_declaration_precision'])} "
        f"| {pct(row['under_declaration_recall'])} |"
        for row in results
    ]
    report_lines = [
        f"- Match accuracy: {pct(ranges['match_accuracy'][0])} to "
        f"{pct(ranges['match_accuracy'][1])}",
        f"- No-matching-holding precision / recall: "
        f"{pct(ranges['no_holding_precision'][0])} to "
        f"{pct(ranges['no_holding_precision'][1])} / "
        f"{pct(ranges['no_holding_recall'][0])} to "
        f"{pct(ranges['no_holding_recall'][1])}",
        f"- Possible-under-declaration precision / recall: "
        f"{pct(ranges['under_declaration_precision'][0])} to "
        f"{pct(ranges['under_declaration_precision'][1])} / "
        f"{pct(ranges['under_declaration_recall'][0])} to "
        f"{pct(ranges['under_declaration_recall'][1])}",
    ]
    heading = (
        "Seed run summary"
        if len(results) != 5
        else "Five-seed synthetic sensitivity"
    )
    report = f"""# {heading}

**Sensitivity on the same synthetic footprint data; not tuned performance.**
These are independent synthetic runs using the same generator, matching settings (10 m candidate
radius, 10% under-declaration threshold, 1 m ambiguity margin), and evaluation
procedure. Ground truth was used only by the evaluation stage.

| Seed | Correct / matched | Match accuracy | No-holding precision | No-holding recall | Under-declaration precision | Under-declaration recall |
|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(seed_lines)}

Ranges across the requested seed run(s):
{chr(10).join(report_lines)}

Each seed's generation files, matcher outputs, evaluation report, and structured
evaluation summary are in its own `seed_*/` folder. All records are synthetic;
no real tax records or personal data are used.
"""
    report_name = (
        "seed_sensitivity_summary.md"
        if len(results) == 5 and tuple(args.seeds) == DEFAULT_SEEDS
        else "seed_run_summary.md"
    )
    report_file = RUNS_DIR / report_name
    report_file.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
