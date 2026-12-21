"""Recompute the fiscal-health ratings and trends from public indicators.

Ratings, pillars, overall scores, trends, and sensitivity use indicators_final.csv
and thresholds.json. Only footnote_flags, audit_status, and source_note are
upstream inputs from index_scores.csv; they cannot be recomputed from public files.
Outputs are stored at 10 significant digits, so numeric checks allow for rounding.
"""

import argparse
import json
import math
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
INDICATOR_FILE = ROOT / "index" / "indicators_final.csv"
THRESHOLD_FILE = ROOT / "index" / "thresholds.json"
SCORE_FILE = ROOT / "index" / "index_scores.csv"
SENSITIVITY_FILE = ROOT / "index" / "sensitivity.csv"
SCORECARD_FILE = ROOT / "index" / "scorecard_data.json"

INDICATORS = {
    "a": "own_source_share_of_revenue_pct",
    "b": "own_source_pct_of_expenditure",
    "c": "operating_margin_pct",
    "d": "debt_to_own_source_revenue",
    "e": "iscr",
    "f": "operating_surplus_to_debt_pct",
    "g": "establishment_to_own_source_ratio",
}
PILLARS = {
    "Self-reliance": ("a", "b"),
    "Operating position": ("c",),
    "Debt capacity": ("d", "e", "f"),
    "Staff-cost burden": ("g",),
}
RANK = {"Weak": 1, "Watch": 2, "Strong": 3}
SENSITIVITY_SCENARIOS = (
    ("shift_plus_10pct", 1.10, None),
    ("shift_minus_10pct", 0.90, None),
    ("a_threshold_45", 1.0, 45),
    ("a_threshold_56", 1.0, 56),
)
def number(value):
    """Convert a CSV value to float, preserving blank/N/A as missing."""
    if value is None or pd.isna(value) or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def fiscal_start(year):
    return int(str(year).split("-", 1)[0])


def indicator_rating(key, value, thresholds):
    if value is None:
        return "Not reported"
    band = thresholds[key]
    if key in ("a", "b", "c", "e", "f"):
        if value >= band["strong_min"]:
            return "Strong"
        if value >= band["watch_min"]:
            return "Watch"
        return "Weak"
    if value <= band["strong_max"]:
        return "Strong"
    if value <= band["watch_max"]:
        return "Watch"
    return "Weak"


def pillar_rating(name, ratings):
    values = [
        ratings[key]
        for key in PILLARS[name]
        if ratings[key] != "Not reported"
    ]
    if not values:
        return "Not reported"
    if name == "Self-reliance" and len(values) == 2:
        if values == ["Weak", "Weak"]:
            return "Weak"
        worst = min(values, key=RANK.get)
        return "Watch" if worst == "Weak" else worst
    return min(values, key=RANK.get)


def overall_rating(pillars):
    available = [value for value in pillars.values() if value != "Not reported"]
    if available.count("Weak") >= 2:
        return "Weak"
    if available.count("Strong") >= 2 and "Weak" not in available:
        return "Strong"
    return "Watch"


def scaled_thresholds(thresholds, factor, a_strong_min=None):
    result = json.loads(json.dumps(thresholds))
    for band in result.values():
        for key, value in band.items():
            if isinstance(value, (int, float)):
                band[key] = value * factor
    if a_strong_min is not None:
        result["a"]["strong_min"] = a_strong_min
    return result


def calculate_sensitivity(indicators, base_scores, thresholds):
    base = {
        (row["city"], row["year"]): row["overall_rating"]
        for row in base_scores
    }
    results = []
    for name, factor, a_strong_min in SENSITIVITY_SCENARIOS:
        bands = scaled_thresholds(thresholds, factor, a_strong_min)
        changes = []
        for row in indicators:
            ratings = {
                key: indicator_rating(key, row[INDICATORS[key]], bands)
                for key in INDICATORS
            }
            pillars = {
                pillar: pillar_rating(pillar, ratings)
                for pillar in PILLARS
            }
            new_rating = overall_rating(pillars)
            old_rating = base[(row["city"], row["year"])]
            if new_rating != old_rating:
                changes.append(
                    f'{row["city"]} {row["year"]}: '
                    f"{old_rating} -> {new_rating}"
                )
        results.append(
            {
                "scenario": name,
                "changed_ratings": len(changes),
                "changes": "; ".join(changes),
            }
        )
    return results


def formula_mismatches(frame):
    checks = (
        (
            "operating_margin_pct",
            "portal_basis_operating_surplus_crore",
            "total_revenue_crore",
            100.0,
        ),
        (
            "operating_surplus_to_debt_pct",
            "portal_basis_operating_surplus_crore",
            "total_debt_crore",
            100.0,
        ),
        (
            "establishment_to_own_source_ratio",
            "establishment_expenditure_crore",
            "own_source_revenue_crore",
            1.0,
        ),
        (
            "cash_and_bank_to_revenue_ratio",
            "cash_and_bank_crore",
            "total_revenue_crore",
            1.0,
        ),
    )
    mismatches = []
    for row in frame.to_dict("records"):
        for target, numerator, denominator, multiplier in checks:
            num = number(row[numerator])
            den = number(row[denominator])
            expected = None
            if num is not None and den not in (None, 0):
                expected = num / den * multiplier
            actual = number(row[target])
            if expected is None and actual is None:
                continue
            if expected is None or actual is None or not math.isclose(
                expected, actual, rel_tol=1e-8, abs_tol=1e-5
            ):
                mismatches.append(
                    f'{row["city"]} {row["year"]} {target}: '
                    f"published={actual!r}, recomputed={expected!r}"
                )
    return mismatches


def prepare_inputs():
    indicator_frame = pd.read_csv(INDICATOR_FILE, dtype=str, keep_default_na=False)
    indicator_rows = []
    for record in indicator_frame.to_dict("records"):
        row = dict(record)
        for key, column in INDICATORS.items():
            row[column] = number(record.get(column))
        indicator_rows.append(row)

    with THRESHOLD_FILE.open(encoding="utf-8") as file:
        threshold_data = json.load(file)
    thresholds = threshold_data["thresholds"]

    upstream = pd.read_csv(
        SCORE_FILE,
        dtype=str,
        keep_default_na=False,
        usecols=["city", "year", "footnote_flags", "audit_status", "source_note"],
    )
    upstream_by_key = {
        (row["city"], row["year"]): row
        for row in upstream.to_dict("records")
    }
    missing = [
        (row["city"], row["year"])
        for row in indicator_rows
        if (row["city"], row["year"]) not in upstream_by_key
    ]
    if missing:
        raise ValueError(f"Missing upstream score metadata for city-years: {missing}")
    return indicator_frame, indicator_rows, thresholds, threshold_data, upstream_by_key


def calculate(indicator_rows, thresholds, upstream_by_key):
    by_city = {}
    for row in indicator_rows:
        by_city.setdefault(row["city"], []).append(row)

    trend_by_key = {}
    for city, rows in by_city.items():
        ordered = sorted(rows, key=lambda row: fiscal_start(row["year"]))
        latest = ordered[-1]
        target_start = fiscal_start(latest["year"]) - 3
        reference = min(
            ordered,
            key=lambda row: (
                abs(fiscal_start(row["year"]) - target_start),
                fiscal_start(row["year"]),
            ),
        )
        duration = fiscal_start(ordered[-1]["year"]) - fiscal_start(ordered[0]["year"])
        own_first = number(ordered[0].get("own_source_revenue_crore"))
        own_last = number(ordered[-1].get("own_source_revenue_crore"))
        revenue_first = number(ordered[0].get("total_revenue_crore"))
        revenue_last = number(ordered[-1].get("total_revenue_crore"))
        own_cagr = None
        revenue_cagr = None
        if duration > 0 and own_first is not None and own_first > 0 and own_last is not None:
            own_cagr = ((own_last / own_first) ** (1 / duration) - 1) * 100
        if (
            duration > 0
            and revenue_first is not None
            and revenue_first > 0
            and revenue_last is not None
        ):
            revenue_cagr = (
                (revenue_last / revenue_first) ** (1 / duration) - 1
            ) * 100
        for row in ordered:
            changes = {}
            for key, column in INDICATORS.items():
                current = row[column]
                reference_value = reference[column]
                changes[column + "_trend_change"] = (
                    None
                    if current is None or reference_value is None
                    else current - reference_value
                )
            trend_by_key[(city, row["year"])] = {
                "latest_usable_year": latest["year"],
                "three_year_reference_year": reference["year"],
                "own_source_revenue_cagr_pct": own_cagr,
                "total_revenue_cagr_pct": revenue_cagr,
                **changes,
            }

    score_rows = []
    calculated_by_key = {}
    for row in indicator_rows:
        ratings = {
            key: indicator_rating(key, row[column], thresholds)
            for key, column in INDICATORS.items()
        }
        pillars = {
            name: pillar_rating(name, ratings)
            for name in PILLARS
        }
        score = {
            "city": row["city"],
            "year": row["year"],
            "overall_rating": overall_rating(pillars),
            "pillar_self_reliance": pillars["Self-reliance"],
            "pillar_operating_position": pillars["Operating position"],
            "pillar_debt_capacity": pillars["Debt capacity"],
            "pillar_staff_cost_burden": pillars["Staff-cost burden"],
            **{
                key + "_rating": ratings[key]
                for key in INDICATORS
            },
            **{
                column + "_value": row[column]
                for column in INDICATORS.values()
            },
            **trend_by_key[(row["city"], row["year"])],
        }
        metadata = upstream_by_key[(row["city"], row["year"])]
        score["footnote_flags"] = metadata["footnote_flags"]
        score["audit_status"] = metadata["audit_status"]
        score["source_note"] = metadata["source_note"]
        score_rows.append(score)
        calculated_by_key[(row["city"], row["year"])] = {
            "ratings": ratings,
            "pillars": pillars,
            "overall_rating": score["overall_rating"],
            "trend": trend_by_key[(row["city"], row["year"])],
            "footnote_flags": metadata["footnote_flags"],
            "audit_status": metadata["audit_status"],
            "source_note": metadata["source_note"],
            "values": {key: row[column] for key, column in INDICATORS.items()},
        }

    sensitivity_rows = calculate_sensitivity(
        indicator_rows, score_rows, thresholds
    )
    return score_rows, sensitivity_rows, calculated_by_key


def scorecard_data(indicator_rows, threshold_data, calculated_by_key):
    cities = []
    for row in indicator_rows:
        if row["city"] not in cities:
            cities.append(row["city"])
    starts = [fiscal_start(row["year"]) for row in indicator_rows]
    first_year = min(starts)
    last_year = max(starts)
    years = [
        f"{start}-{(start + 1) % 100:02d}"
        for start in range(first_year, last_year + 1)
    ]
    result = {
        "reference_bands": threshold_data["thresholds"],
        "cities": {},
    }
    for city in cities:
        result["cities"][city] = {}
        for year in years:
            calculated = calculated_by_key.get((city, year))
            if calculated is None:
                result["cities"][city][year] = "no data"
                continue
            trends = calculated["trend"]
            result["cities"][city][year] = {
                "indicators": {
                    INDICATORS[key]: {
                        "value": calculated["values"][key],
                        "rating": calculated["ratings"][key],
                    }
                    for key in INDICATORS
                },
                "pillar_ratings": {
                    "Self-reliance": calculated["pillars"]["Self-reliance"],
                    "Operating position": calculated["pillars"]["Operating position"],
                    "Debt capacity": calculated["pillars"]["Debt capacity"],
                    "Staff-cost burden": calculated["pillars"]["Staff-cost burden"],
                },
                "overall_rating": calculated["overall_rating"],
                "trend": {
                    "latest_usable_year": trends["latest_usable_year"],
                    "three_year_reference_year": trends["three_year_reference_year"],
                    "own_source_revenue_cagr_pct": trends[
                        "own_source_revenue_cagr_pct"
                    ],
                    "total_revenue_cagr_pct": trends["total_revenue_cagr_pct"],
                },
                "footnote_flags": [
                    flag
                    for flag in calculated["footnote_flags"].split("; ")
                    if flag
                ],
                "audit_status": calculated["audit_status"],
                "source_note": calculated["source_note"],
            }
    return result


def compare_numeric(expected, actual, label, differences):
    left = number(expected)
    right = number(actual)
    if left is None and right is None:
        return
    if left is None or right is None or not math.isclose(
        left, right, rel_tol=1e-8, abs_tol=1e-5
    ):
        differences.append(f"{label}: expected={expected!r}, actual={actual!r}")


def compare_outputs(score_rows, sensitivity_rows, formula_errors):
    differences = list(formula_errors)
    existing_scores = pd.read_csv(SCORE_FILE, dtype=str, keep_default_na=False)
    expected_by_key = {
        (row["city"], row["year"]): row for row in score_rows
    }
    actual_by_key = {
        (row["city"], row["year"]): row
        for row in existing_scores.to_dict("records")
    }
    for key in sorted(set(expected_by_key) | set(actual_by_key)):
        if key not in expected_by_key:
            differences.append(f"{key[0]} {key[1]}: unexpected committed score row")
            continue
        if key not in actual_by_key:
            differences.append(f"{key[0]} {key[1]}: missing committed score row")
            continue
        expected = expected_by_key[key]
        actual = actual_by_key[key]
        fields = [
            "overall_rating",
            "pillar_self_reliance",
            "pillar_operating_position",
            "pillar_debt_capacity",
            "pillar_staff_cost_burden",
            "a_rating",
            "b_rating",
            "c_rating",
            "d_rating",
            "e_rating",
            "f_rating",
            "g_rating",
            "latest_usable_year",
            "three_year_reference_year",
            "own_source_revenue_cagr_pct",
            "total_revenue_cagr_pct",
            *[column + "_trend_change" for column in INDICATORS.values()],
            "footnote_flags",
            "audit_status",
            "source_note",
        ]
        for field in fields:
            if field not in actual:
                differences.append(f"{key[0]} {key[1]} {field}: missing output column")
            elif field.endswith("_pct") or field.endswith("_change"):
                compare_numeric(
                    expected[field], actual[field],
                    f"{key[0]} {key[1]} {field}", differences,
                )
            elif field in ("own_source_revenue_cagr_pct", "total_revenue_cagr_pct") or field.endswith("_trend_change"):
                compare_numeric(
                    expected[field], actual[field],
                    f"{key[0]} {key[1]} {field}", differences,
                )
            elif expected[field] != actual[field]:
                differences.append(
                    f"{key[0]} {key[1]} {field}: "
                    f"expected={expected[field]!r}, actual={actual[field]!r}"
                )

    existing_sensitivity = pd.read_csv(
        SENSITIVITY_FILE, dtype=str, keep_default_na=False
    )
    existing_by_scenario = {
        row["scenario"]: row
        for row in existing_sensitivity.to_dict("records")
    }
    expected_by_scenario = {row["scenario"]: row for row in sensitivity_rows}
    for scenario in sorted(set(expected_by_scenario) | set(existing_by_scenario)):
        if scenario not in expected_by_scenario:
            differences.append(f"Sensitivity {scenario}: unexpected scenario")
            continue
        if scenario not in existing_by_scenario:
            differences.append(f"Sensitivity {scenario}: missing scenario")
            continue
        expected = expected_by_scenario[scenario]
        actual = existing_by_scenario[scenario]
        try:
            actual_count = int(actual["changed_ratings"])
        except (TypeError, ValueError):
            actual_count = None
        if actual_count != expected["changed_ratings"]:
            differences.append(
                f"Sensitivity {scenario} changed_ratings: "
                f'expected={expected["changed_ratings"]}, actual={actual_count!r}'
            )
        if expected["changes"] != actual["changes"]:
            differences.append(
                f'Sensitivity {scenario} changes: '
                f'expected={expected["changes"]!r}, actual={actual["changes"]!r}'
            )
    return differences


def write_outputs(out_root, score_rows, sensitivity_rows, scorecard):
    index_dir = out_root / "index"
    index_dir.mkdir(parents=True, exist_ok=True)

    score_columns = list(pd.read_csv(SCORE_FILE, nrows=0).columns)
    scores = pd.DataFrame(score_rows).reindex(columns=score_columns)
    scores.to_csv(index_dir / "index_scores.csv", index=False, float_format="%.10g")

    sensitivity_columns = list(pd.read_csv(SENSITIVITY_FILE, nrows=0).columns)
    sensitivity = pd.DataFrame(sensitivity_rows).reindex(columns=sensitivity_columns)
    sensitivity.to_csv(index_dir / "sensitivity.csv", index=False)

    with (index_dir / "scorecard_data.json").open("w", encoding="utf-8") as file:
        json.dump(scorecard, file, indent=2, ensure_ascii=False)
        file.write("\n")


def main():
    parser = argparse.ArgumentParser(description="Rate the public fiscal-health index.")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--check", action="store_true", help="Compare recomputed results.")
    modes.add_argument("--write", action="store_true", help="Write recomputed outputs.")
    parser.add_argument(
        "--out",
        type=Path,
        help="Output repository root for --write (defaults to this repository).",
    )
    args = parser.parse_args()
    if args.out is not None and not args.write:
        parser.error("--out can only be used with --write")

    indicator_frame, indicator_rows, thresholds, threshold_data, upstream = prepare_inputs()
    score_rows, sensitivity_rows, calculated = calculate(
        indicator_rows, thresholds, upstream
    )
    formula_errors = formula_mismatches(indicator_frame)
    if formula_errors:
        print("Indicator formula mismatches:")
        for error in formula_errors:
            print(" - " + error)
    else:
        print("Indicator formula checks: MATCH")

    scorecard = scorecard_data(indicator_rows, threshold_data, calculated)
    if args.write:
        out_root = args.out.resolve() if args.out else ROOT
        write_outputs(out_root, score_rows, sensitivity_rows, scorecard)
        print(f"Wrote outputs under {out_root / 'index'}")
        return 0

    differences = compare_outputs(score_rows, sensitivity_rows, formula_errors)
    if differences:
        print("DIFFERENCES")
        for difference in differences:
            print(" - " + difference)
        return 1
    print("MATCH")
    print("Sensitivity:")
    for row in sensitivity_rows:
        changes = row["changes"] or "none"
        print(
            f'{row["scenario"]}: {row["changed_ratings"]} changed; {changes}'
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
