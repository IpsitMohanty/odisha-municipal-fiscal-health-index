"""Evaluate saved synthetic matches against their separate ground truth."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from pyproj import Transformer
from scipy.optimize import linear_sum_assignment
from shapely import transform as transform_geometry
from shapely.geometry import Point, shape
from shapely.strtree import STRtree


ROOT = Path(__file__).resolve().parent
FOOTPRINTS_FILE = ROOT / "google_open_buildings.geojson"
REGISTER_FILE = ROOT / "synthetic_holding_register.csv"
GROUND_TRUTH_FILE = ROOT / "synthetic_ground_truth.csv"
BASELINE_MATCHES_FILE = ROOT / "synthetic_building_matches.csv"
BASELINE_SUMMARY_FILE = ROOT / "synthetic_matching_summary.json"
REPORT_FILE = ROOT / "synthetic_matching_evaluation.md"
EVALUATION_SUMMARY_FILE = ROOT / "synthetic_matching_evaluation_summary.json"

METRIC_CRS = "EPSG:32645"
INSIDE_BONUS = 100_000.0
CARDINALITY_BONUS = 1_000_000_000.0
INVALID_COST = 1_000_000_000_000.0
SENSITIVITY_DISTANCES_M = (5.0, 8.0, 10.0)
SENSITIVITY_THRESHOLDS = (0.05, 0.10, 0.15, 0.20)


def load_inputs(footprints_file, register_file):
    geojson = json.loads(footprints_file.read_text(encoding="utf-8"))
    transformer = Transformer.from_crs(
        "EPSG:4326",
        METRIC_CRS,
        always_xy=True,
    )
    buildings = []
    for index, feature in enumerate(geojson["features"], start=1):
        geometry = shape(feature["geometry"])
        projected = transform_geometry(
            geometry,
            transformer.transform,
            interleaved=False,
        )
        area = projected.area
        if area >= 20.0:
            buildings.append(
                {
                    "google_building_id": f"GOBV3-{index:06d}",
                    "geometry": projected,
                    "area": area,
                }
            )
    with register_file.open(encoding="utf-8", newline="") as file:
        holdings = list(csv.DictReader(file))
    points = [
        Point(
            *transformer.transform(
                float(holding["longitude"]),
                float(holding["latitude"]),
            )
        )
        for holding in holdings
    ]
    return buildings, holdings, points


def assign(buildings, holdings, points, max_distance_m, ambiguity_margin_m):
    tree = STRtree([building["geometry"] for building in buildings])
    by_holding = [[] for _ in holdings]
    by_building = [[] for _ in buildings]
    by_pair = {}
    costs = np.full(
        (len(holdings), len(buildings) + len(holdings)),
        INVALID_COST,
        dtype=np.float64,
    )
    costs[:, len(buildings) :] = 0.0
    for holding_index, point in enumerate(points):
        search_geometry = (
            point if max_distance_m == 0 else point.buffer(max_distance_m)
        )
        for building_index_value in tree.query(search_geometry):
            building_index = int(building_index_value)
            polygon = buildings[building_index]["geometry"]
            inside = polygon.covers(point)
            distance = 0.0 if inside else point.distance(polygon)
            if not inside and distance > max_distance_m:
                continue
            edge = {
                "holding_index": holding_index,
                "building_index": building_index,
                "inside": inside,
                "distance_m": distance,
            }
            by_holding[holding_index].append(edge)
            by_building[building_index].append(edge)
            by_pair[(holding_index, building_index)] = edge
            costs[holding_index, building_index] = (
                -CARDINALITY_BONUS
                - (INSIDE_BONUS if inside else 0.0)
                + distance
            )

    assigned_rows, assigned_columns = linear_sum_assignment(costs)
    matches = {}
    matched_holding_indexes = set()
    for holding_index, building_index in zip(
        assigned_rows.tolist(),
        assigned_columns.tolist(),
    ):
        if building_index >= len(buildings):
            continue
        edge = by_pair.get((holding_index, building_index))
        if edge is None:
            continue
        matches[building_index] = edge
        matched_holding_indexes.add(holding_index)

    rows = []
    for building_index, building in enumerate(buildings):
        edge = matches.get(building_index)
        if edge is None:
            rows.append(
                {
                    "google_building_id": building["google_building_id"],
                    "synthetic_holding_id": "",
                    "match_method": "unmatched",
                    "match_distance_m": None,
                    "ambiguous_match": False,
                }
            )
            continue
        holding_index = edge["holding_index"]
        method = "inside" if edge["inside"] else "nearby"
        ambiguous = any(
            alternative["building_index"] != building_index
            and alternative["inside"] == edge["inside"]
            and alternative["distance_m"]
            <= edge["distance_m"] + ambiguity_margin_m
            for alternative in by_holding[holding_index]
        ) or any(
            alternative["holding_index"] != holding_index
            and alternative["inside"] == edge["inside"]
            and alternative["distance_m"]
            <= edge["distance_m"] + ambiguity_margin_m
            for alternative in by_building[building_index]
        )
        rows.append(
            {
                "google_building_id": building["google_building_id"],
                "synthetic_holding_id": holdings[holding_index][
                    "synthetic_holding_id"
                ],
                "match_method": method,
                "match_distance_m": edge["distance_m"],
                "ambiguous_match": ambiguous,
            }
        )
    return rows, matched_holding_indexes


def confusion(rows, truth_by_building, prediction_key, positive_label, included=None):
    selected = [
        row
        for row in rows
        if included is None or included(row)
    ]
    tp = fp = fn = 0
    for row in selected:
        truth_positive = (
            truth_by_building[row["google_building_id"]]["injected_error"]
            == positive_label
        )
        predicted_positive = row[prediction_key]
        if predicted_positive and truth_positive:
            tp += 1
        elif predicted_positive and not truth_positive:
            fp += 1
        elif not predicted_positive and truth_positive:
            fn += 1
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    return {
        "cases": len(selected),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": precision,
        "recall": recall,
    }


def pct(value):
    return "N/A" if value is None else f"{100 * value:.1f}%"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=ROOT)
    parser.add_argument("--footprints", type=Path, default=FOOTPRINTS_FILE)
    args = parser.parse_args()
    run_dir = args.run_dir.resolve()
    register_file = run_dir / REGISTER_FILE.name
    ground_truth_file = run_dir / GROUND_TRUTH_FILE.name
    baseline_matches_file = run_dir / BASELINE_MATCHES_FILE.name
    baseline_summary_file = run_dir / BASELINE_SUMMARY_FILE.name
    report_file = run_dir / REPORT_FILE.name
    evaluation_summary_file = run_dir / EVALUATION_SUMMARY_FILE.name

    buildings, holdings, points = load_inputs(
        args.footprints.resolve(),
        register_file,
    )
    baseline_summary = json.loads(
        baseline_summary_file.read_text(encoding="utf-8")
    )
    baseline_matches = []
    with baseline_matches_file.open(encoding="utf-8", newline="") as file:
        baseline_matches = list(csv.DictReader(file))

    # Sensitivity assignments use only footprints and register; ground truth
    # is loaded after assignments and is used only to score their results.
    sensitivity_assignments = {
        distance: assign(
            buildings,
            holdings,
            points,
            distance,
            baseline_summary["configuration"]["ambiguity_margin_m"],
        )[0]
        for distance in SENSITIVITY_DISTANCES_M
    }

    truth_rows = []
    with ground_truth_file.open(encoding="utf-8", newline="") as file:
        truth_rows = list(csv.DictReader(file))
    eligible_ids = {building["google_building_id"] for building in buildings}
    truth_by_building = {
        row["google_building_id"]: row
        for row in truth_rows
        if row["google_building_id"] in eligible_ids
    }
    truth_by_holding = {
        row["synthetic_holding_id"]: row["google_building_id"]
        for row in truth_rows
        if row["synthetic_holding_id"]
    }
    holding_by_id = {
        row["synthetic_holding_id"]: row for row in holdings
    }
    building_by_id = {
        building["google_building_id"]: building for building in buildings
    }

    baseline_rows = []
    for row in baseline_matches:
        baseline_rows.append(
            {
                **row,
                "ambiguous_match": row["ambiguous_match"] == "True",
                "no_matching_holding": (
                    "no matching holding" in row["gap_flags"]
                ),
                "possible_under_declaration": (
                    "possible under-declaration" in row["gap_flags"]
                ),
                "correct_match": (
                    bool(row["synthetic_holding_id"])
                    and truth_by_holding.get(row["synthetic_holding_id"])
                    == row["google_building_id"]
                ),
            }
        )
    ambiguous_count = sum(row["ambiguous_match"] for row in baseline_rows)
    non_ambiguous_count = len(baseline_rows) - ambiguous_count

    correct_groups = {}
    for row in baseline_rows:
        if not row["synthetic_holding_id"]:
            continue
        method = "inside" if row["match_method"] == "inside" else "nearby"
        ambiguity = (
            "ambiguous" if row["ambiguous_match"] else "not ambiguous"
        )
        key = (method, ambiguity)
        group = correct_groups.setdefault(key, {"holdings": 0, "correct": 0})
        group["holdings"] += 1
        group["correct"] += row["correct_match"]

    no_holding_all = confusion(
        baseline_rows,
        truth_by_building,
        "no_matching_holding",
        "no holding",
    )
    no_holding_clear = confusion(
        baseline_rows,
        truth_by_building,
        "no_matching_holding",
        "no holding",
        included=lambda row: not row["ambiguous_match"],
    )
    under_all = confusion(
        baseline_rows,
        truth_by_building,
        "possible_under_declaration",
        "under-declared area",
    )
    under_clear = confusion(
        baseline_rows,
        truth_by_building,
        "possible_under_declaration",
        "under-declared area",
        included=lambda row: not row["ambiguous_match"],
    )

    wrong_match_underdecl_fp = 0
    for row in baseline_rows:
        if not row["possible_under_declaration"]:
            continue
        if (
            truth_by_building[row["google_building_id"]]["injected_error"]
            == "under-declared area"
        ):
            continue
        owner = truth_by_holding.get(row["synthetic_holding_id"])
        if owner and owner != row["google_building_id"]:
            wrong_match_underdecl_fp += 1

    distance_values = [
        float(row["match_distance_m"])
        for row in baseline_rows
        if row["synthetic_holding_id"]
    ]
    sorted_distances = sorted(distance_values)
    p95_index = max(0, int(0.95 * (len(sorted_distances) - 1)))
    distant = {
        "over_5m": sum(distance > 5 for distance in distance_values),
        "over_8m": sum(distance > 8 for distance in distance_values),
        "maximum": max(distance_values, default=0),
        "p95": sorted_distances[p95_index] if sorted_distances else 0,
    }

    baseline_pairs = {
        row["google_building_id"]: row["synthetic_holding_id"]
        for row in baseline_rows
    }
    sensitivity_10m_pairs = {
        row["google_building_id"]: row["synthetic_holding_id"]
        for row in sensitivity_assignments[10.0]
    }
    baseline_reproduced = baseline_pairs == sensitivity_10m_pairs

    distance_rows = []
    area_rows = []
    for distance in SENSITIVITY_DISTANCES_M:
        assigned = sensitivity_assignments[distance]
        no_match_result = confusion(
            [
                {
                    **row,
                    "no_matching_holding": not row["synthetic_holding_id"],
                }
                for row in assigned
            ],
            truth_by_building,
            "no_matching_holding",
            "no holding",
        )
        matched_count = sum(bool(row["synthetic_holding_id"]) for row in assigned)
        ambiguous_at_distance = sum(row["ambiguous_match"] for row in assigned)
        distance_rows.append(
            {
                "distance": distance,
                "matched": matched_count,
                "ambiguous": ambiguous_at_distance,
                "metrics": no_match_result,
            }
        )
        for threshold in SENSITIVITY_THRESHOLDS:
            predicted_rows = []
            for row in assigned:
                holding_id = row["synthetic_holding_id"]
                holding = holding_by_id.get(holding_id) if holding_id else None
                building = building_by_id[row["google_building_id"]]
                declared = (
                    float(holding["declared_area_sq_m"])
                    if holding
                    else None
                )
                predicted_rows.append(
                    {
                        **row,
                        "possible_under_declaration": (
                            declared is not None
                            and declared
                            < building["area"] * (1 - threshold)
                        ),
                    }
                )
            under_metrics = confusion(
                predicted_rows,
                truth_by_building,
                "possible_under_declaration",
                "under-declared area",
            )
            area_rows.append(
                {
                    "distance": distance,
                    "threshold": threshold,
                    "matched": matched_count,
                    "ambiguous": ambiguous_at_distance,
                    "metrics": under_metrics,
                }
            )

    baseline_holdings = sum(bool(row["synthetic_holding_id"]) for row in baseline_rows)
    accuracy_lines = []
    for method in ("inside", "nearby"):
        for ambiguity in ("not ambiguous", "ambiguous"):
            group = correct_groups.get(
                (method, ambiguity),
                {"holdings": 0, "correct": 0},
            )
            share = (
                f"{100 * group['correct'] / group['holdings']:.1f}%"
                if group["holdings"]
                else "N/A"
            )
            accuracy_lines.append(
                f"| {method.title()} | {ambiguity} | {group['holdings']} | "
                f"{group['correct']} | {share} |"
            )

    flag_lines = [
        "| No matching holding | All eligible | "
        + str(no_holding_all["cases"])
        + " | 0 | "
        + " | ".join(
            [
                str(no_holding_all["tp"]),
                str(no_holding_all["fp"]),
                str(no_holding_all["fn"]),
                pct(no_holding_all["precision"]),
                pct(no_holding_all["recall"]),
            ]
        )
        + " |",
        "| No matching holding | Non-ambiguous | "
        + str(no_holding_clear["cases"])
        + " | "
        + str(ambiguous_count)
        + " | "
        + " | ".join(
            [
                str(no_holding_clear["tp"]),
                str(no_holding_clear["fp"]),
                str(no_holding_clear["fn"]),
                pct(no_holding_clear["precision"]),
                pct(no_holding_clear["recall"]),
            ]
        )
        + " |",
        "| Possible under-declaration | All eligible | "
        + str(under_all["cases"])
        + " | 0 | "
        + " | ".join(
            [
                str(under_all["tp"]),
                str(under_all["fp"]),
                str(under_all["fn"]),
                pct(under_all["precision"]),
                pct(under_all["recall"]),
            ]
        )
        + " |",
        "| Possible under-declaration | Non-ambiguous | "
        + str(under_clear["cases"])
        + " | "
        + str(ambiguous_count)
        + " | "
        + " | ".join(
            [
                str(under_clear["tp"]),
                str(under_clear["fp"]),
                str(under_clear["fn"]),
                pct(under_clear["precision"]),
                pct(under_clear["recall"]),
            ]
        )
        + " |",
    ]
    sensitivity_distance_lines = [
        f"| {row['distance']:g} | {row['matched']} | "
        f"{row['ambiguous']} | {row['metrics']['tp']} | "
        f"{row['metrics']['fp']} | {row['metrics']['fn']} | "
        f"{pct(row['metrics']['precision'])} | {pct(row['metrics']['recall'])} |"
        for row in distance_rows
    ]
    sensitivity_area_lines = [
        f"| {row['distance']:g} | {100 * row['threshold']:g}% | "
        f"{row['matched']} | {row['ambiguous']} | "
        f"{row['metrics']['tp']} | {row['metrics']['fp']} | "
        f"{row['metrics']['fn']} | {pct(row['metrics']['precision'])} | "
        f"{pct(row['metrics']['recall'])} |"
        for row in area_rows
    ]
    correct_total = sum(group["correct"] for group in correct_groups.values())
    evaluation_summary = {
        "label": "SYNTHETIC DATA ONLY; SENSITIVITY IS NOT TUNED PERFORMANCE",
        "baseline_settings": baseline_summary["configuration"],
        "baseline": {
            "holdings_matched": baseline_holdings,
            "correct_building_matches": correct_total,
            "match_accuracy": (
                correct_total / baseline_holdings if baseline_holdings else None
            ),
            "correct_match_by_method_and_ambiguity": {
                f"{method}_{ambiguity.replace(' ', '_')}": {
                    "holdings": group["holdings"],
                    "correct": group["correct"],
                    "share": (
                        group["correct"] / group["holdings"]
                        if group["holdings"]
                        else None
                    ),
                }
                for (method, ambiguity), group in correct_groups.items()
            },
            "ambiguous_building_count": ambiguous_count,
            "non_ambiguous_building_count": non_ambiguous_count,
            "gap_flags": {
                "no_matching_holding": {
                    "all_eligible": no_holding_all,
                    "non_ambiguous": no_holding_clear,
                },
                "possible_under_declaration": {
                    "all_eligible": under_all,
                    "non_ambiguous": under_clear,
                },
            },
            "under_declaration_false_positives_caused_by_wrong_matches": (
                wrong_match_underdecl_fp
            ),
            "distance_check_m": distant,
            "baseline_pairs_reproduced_at_10m": baseline_reproduced,
        },
        "sensitivity": {
            "by_distance": [
                {
                    "radius_m": row["distance"],
                    "matched_holdings": row["matched"],
                    "ambiguous_matches": row["ambiguous"],
                    **row["metrics"],
                }
                for row in distance_rows
            ],
            "by_distance_and_under_declaration_threshold": [
                {
                    "radius_m": row["distance"],
                    "under_declaration_threshold": row["threshold"],
                    "matched_holdings": row["matched"],
                    "ambiguous_matches": row["ambiguous"],
                    **row["metrics"],
                }
                for row in area_rows
            ],
        },
    }
    report = f"""# Synthetic matching evaluation

**Evaluation only; not tuned performance.** The step 4 matches and settings were read as the unchanged baseline. Ground truth was used only to score baseline and in-memory sensitivity assignments; the matching assignments themselves use footprints and the synthetic register.

## Baseline correct matches

Correct means the assigned synthetic holding's ground-truth footprint ID equals the matched building. Baseline holdings matched: {baseline_holdings} of {len(holdings)}.
Overall correct assignments: {sum(row['correct_match'] for row in baseline_rows)} of {baseline_holdings} ({100 * sum(row['correct_match'] for row in baseline_rows) / baseline_holdings:.1f}%).

| Match type | Ambiguity | Holdings | Correct | Correct share |
|---|---|---:|---:|---:|
{chr(10).join(accuracy_lines)}

## Gap-flag evaluation by building

Non-ambiguous results exclude the {ambiguous_count} buildings whose baseline match was marked ambiguous; the remaining {non_ambiguous_count} eligible-building cases are scored. Unmatched buildings are included as non-ambiguous.

| Gap flag | Cases | Subset | Excluded ambiguous | TP | FP | FN | Precision | Recall |
|---|---:|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(flag_lines)}

Under-declaration false positives caused by a wrong holding-to-building assignment: **{wrong_match_underdecl_fp}** of {under_all['fp']} total under-declaration false positives.

## Distance check

At the baseline 10 m radius, {baseline_holdings} holdings were assigned. Of those, {distant['over_5m']} assignments were farther than 5 m and {distant['over_8m']} were farther than 8 m; maximum distance was {distant['maximum']:.2f} m and the empirical 95th-percentile distance was {distant['p95']:.2f} m. The 10 m global assignment reproduced the saved baseline pairs exactly: **{"yes" if baseline_reproduced else "no"}**.

## Sensitivity on the same synthetic data

The distance table changes only the candidate radius; under-declaration threshold does not affect matching. Maximum matches increase by {distance_rows[1]['matched'] - distance_rows[0]['matched']} from 5 to 8 m, then by {distance_rows[2]['matched'] - distance_rows[1]['matched']} from 8 to 10 m. Thus, extending the radius permits additional matches; this does not establish that each baseline edge over 5 m was individually necessary. No baseline matches or settings were changed.

| Candidate radius (m) | Matched holdings | Ambiguous matches | No-holding TP | FP | FN | Precision | Recall |
|---:|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(sensitivity_distance_lines)}

| Radius (m) | Under-declaration threshold | Matched holdings | Ambiguous matches | TP | FP | FN | Precision | Recall |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(sensitivity_area_lines)}
"""
    report_file.write_text(report, encoding="utf-8")
    evaluation_summary_file.write_text(
        json.dumps(evaluation_summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(report)


if __name__ == "__main__":
    main()
