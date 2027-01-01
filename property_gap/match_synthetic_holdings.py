"""Match synthetic holdings to Google footprints without reading ground truth."""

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
MATCHES_FILE = ROOT / "synthetic_building_matches.csv"
UNMATCHED_HOLDINGS_FILE = ROOT / "synthetic_unmatched_holdings.csv"
SUMMARY_FILE = ROOT / "synthetic_matching_summary.json"

METRIC_CRS = "EPSG:32645"
MAX_DISTANCE_M = 10.0
UNDER_DECLARATION_THRESHOLD = 0.10
AMBIGUITY_MARGIN_M = 1.0
OVERLAP_THRESHOLD = 0.20
LARGE_AREA_CUTOFF_SQ_M = 1000.0
LOW_CONFIDENCE_CUTOFF = 0.70
CARDINALITY_BONUS = 1_000_000_000.0
INSIDE_BONUS = 100_000.0
INVALID_COST = 1_000_000_000_000.0


def load_eligible_buildings(footprints_file):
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
        if not projected.is_valid:
            raise ValueError(f"Invalid source footprint: GOBV3-{index:06d}")
        area = projected.area
        if area < 20.0:
            continue
        properties = feature.get("properties") or {}
        buildings.append(
            {
                "google_building_id": f"GOBV3-{index:06d}",
                "geometry": projected,
                "footprint_area_sq_m": area,
                "confidence": float(properties["confidence"]),
            }
        )
    return buildings


def add_overlap_flags(buildings):
    geometries = [building["geometry"] for building in buildings]
    tree = STRtree(geometries)
    overlap_counts = [0] * len(buildings)
    overlap_pair_count = 0
    for index, geometry in enumerate(geometries):
        for candidate in tree.query(geometry):
            other_index = int(candidate)
            if other_index <= index:
                continue
            other = geometries[other_index]
            if not geometry.intersects(other):
                continue
            smaller_area = min(
                buildings[index]["footprint_area_sq_m"],
                buildings[other_index]["footprint_area_sq_m"],
            )
            if smaller_area <= 0:
                continue
            overlap_fraction = geometry.intersection(other).area / smaller_area
            if overlap_fraction > OVERLAP_THRESHOLD:
                overlap_counts[index] += 1
                overlap_counts[other_index] += 1
                overlap_pair_count += 1
    for index, building in enumerate(buildings):
        building["overlap_pair_count"] = overlap_counts[index]
    return overlap_pair_count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--footprints", type=Path, default=FOOTPRINTS_FILE)
    parser.add_argument("--register", type=Path, default=REGISTER_FILE)
    parser.add_argument("--out-dir", type=Path, default=ROOT)
    parser.add_argument(
        "--max-distance-m",
        type=float,
        default=MAX_DISTANCE_M,
        help="Maximum candidate distance outside a footprint (default: 10 m).",
    )
    parser.add_argument(
        "--under-declaration-threshold",
        type=float,
        default=UNDER_DECLARATION_THRESHOLD,
        help=(
            "Flag declared area below this fraction of footprint area "
            "(default: 0.10)."
        ),
    )
    parser.add_argument(
        "--ambiguity-margin-m",
        type=float,
        default=AMBIGUITY_MARGIN_M,
        help="Near-tie margin used for ambiguous matches (default: 1 m).",
    )
    args = parser.parse_args()
    if args.max_distance_m < 0:
        parser.error("--max-distance-m must be non-negative")
    if not 0 <= args.under_declaration_threshold < 1:
        parser.error("--under-declaration-threshold must be in [0, 1)")
    if args.ambiguity_margin_m < 0:
        parser.error("--ambiguity-margin-m must be non-negative")

    output_dir = args.out_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    matches_file = output_dir / MATCHES_FILE.name
    unmatched_holdings_file = output_dir / UNMATCHED_HOLDINGS_FILE.name
    summary_file = output_dir / SUMMARY_FILE.name

    buildings = load_eligible_buildings(args.footprints.resolve())
    overlap_pair_count = add_overlap_flags(buildings)
    with args.register.resolve().open(encoding="utf-8", newline="") as file:
        holdings = list(csv.DictReader(file))
    transformer = Transformer.from_crs(
        "EPSG:4326",
        METRIC_CRS,
        always_xy=True,
    )
    points = [
        Point(
            *transformer.transform(
                float(holding["longitude"]),
                float(holding["latitude"]),
            )
        )
        for holding in holdings
    ]

    tree = STRtree([building["geometry"] for building in buildings])
    candidates_by_holding = [[] for _ in holdings]
    candidates_by_building = [[] for _ in buildings]
    candidate_by_pair = {}
    cost_matrix = np.full(
        (len(holdings), len(buildings) + len(holdings)),
        INVALID_COST,
        dtype=np.float64,
    )
    cost_matrix[:, len(buildings) :] = 0.0

    for holding_index, point in enumerate(points):
        search_geometry = (
            point if args.max_distance_m == 0 else point.buffer(args.max_distance_m)
        )
        possible_indexes = tree.query(search_geometry)
        for building_index_value in possible_indexes:
            building_index = int(building_index_value)
            polygon = buildings[building_index]["geometry"]
            inside = polygon.covers(point)
            distance = 0.0 if inside else point.distance(polygon)
            if not inside and distance > args.max_distance_m:
                continue
            candidate = {
                "holding_index": holding_index,
                "building_index": building_index,
                "inside": inside,
                "distance_m": distance,
            }
            candidates_by_holding[holding_index].append(candidate)
            candidates_by_building[building_index].append(candidate)
            candidate_by_pair[(holding_index, building_index)] = candidate
            cost_matrix[holding_index, building_index] = (
                -CARDINALITY_BONUS
                - (INSIDE_BONUS if inside else 0.0)
                + distance
            )

    assigned_rows, assigned_columns = linear_sum_assignment(cost_matrix)
    matches_by_building = {}
    matched_holding_indexes = set()
    for holding_index, building_index in zip(
        assigned_rows.tolist(),
        assigned_columns.tolist(),
    ):
        if building_index >= len(buildings):
            continue
        candidate = candidate_by_pair.get((holding_index, building_index))
        if candidate is None:
            continue
        matches_by_building[building_index] = candidate
        matched_holding_indexes.add(holding_index)

    match_rows = []
    nearest_method = f"nearest within {args.max_distance_m:g} m"
    match_method_counts = {"inside": 0, nearest_method: 0}
    ambiguous_count = 0
    unmatched_building_count = 0
    under_declaration_count = 0
    for building_index, building in enumerate(buildings):
        candidate = matches_by_building.get(building_index)
        gap_flags = []
        ambiguity_reasons = []
        if candidate is None:
            unmatched_building_count += 1
            gap_flags.append("no matching holding")
            holding_id = ""
            declared_area = None
            distance = None
            method = "unmatched"
            under_declaration_pct = None
            ambiguous = False
        else:
            holding_index = candidate["holding_index"]
            holding = holdings[holding_index]
            holding_id = holding["synthetic_holding_id"]
            declared_area = float(holding["declared_area_sq_m"])
            distance = candidate["distance_m"]
            method = "inside" if candidate["inside"] else nearest_method
            match_method_counts[method] += 1
            under_declaration_pct = (
                (building["footprint_area_sq_m"] - declared_area)
                / building["footprint_area_sq_m"]
                * 100
            )
            if declared_area < (
                building["footprint_area_sq_m"]
                * (1 - args.under_declaration_threshold)
            ):
                gap_flags.append("possible under-declaration")
                under_declaration_count += 1

            for alternative in candidates_by_holding[holding_index]:
                if alternative["building_index"] == building_index:
                    continue
                if alternative["inside"] == candidate["inside"] and (
                    alternative["distance_m"]
                    <= candidate["distance_m"] + args.ambiguity_margin_m
                ):
                    ambiguity_reasons.append(
                        "another building for this holding is within the "
                        f"{args.ambiguity_margin_m:g} m margin"
                    )
                    break
            for alternative in candidates_by_building[building_index]:
                if alternative["holding_index"] == holding_index:
                    continue
                if alternative["inside"] == candidate["inside"] and (
                    alternative["distance_m"]
                    <= candidate["distance_m"] + args.ambiguity_margin_m
                ):
                    ambiguity_reasons.append(
                        "another holding for this building is within the "
                        f"{args.ambiguity_margin_m:g} m margin"
                    )
                    break
            ambiguous = bool(ambiguity_reasons)
            if ambiguous:
                ambiguous_count += 1

        match_rows.append(
            {
                "google_building_id": building["google_building_id"],
                "footprint_area_sq_m": building["footprint_area_sq_m"],
                "confidence": building["confidence"],
                "confidence_below_0_70": (
                    building["confidence"] < LOW_CONFIDENCE_CUTOFF
                ),
                "overlap_flag": building["overlap_pair_count"] > 0,
                "overlap_pair_count": building["overlap_pair_count"],
                "large_size_flag": (
                    building["footprint_area_sq_m"]
                    >= LARGE_AREA_CUTOFF_SQ_M
                ),
                "synthetic_holding_id": holding_id,
                "match_method": method,
                "match_distance_m": distance,
                "declared_area_sq_m": declared_area,
                "under_declaration_pct": under_declaration_pct,
                "ambiguous_match": ambiguous,
                "ambiguity_reason": "; ".join(ambiguity_reasons),
                "gap_flags": "; ".join(gap_flags),
            }
        )

    unmatched_holdings = [
        holding
        for index, holding in enumerate(holdings)
        if index not in matched_holding_indexes
    ]
    with matches_file.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(match_rows[0]))
        writer.writeheader()
        writer.writerows(match_rows)
    unmatched_fields = [
        "synthetic_holding_id",
        "declared_area_sq_m",
        "longitude",
        "latitude",
    ]
    with unmatched_holdings_file.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.DictWriter(file, fieldnames=unmatched_fields)
        writer.writeheader()
        writer.writerows(unmatched_holdings)

    summary = {
        "inputs_read": [
            args.footprints.name,
            args.register.name,
        ],
        "eligible_footprint_count": len(buildings),
        "holding_count": len(holdings),
        "candidate_pair_count": len(candidate_by_pair),
        "matched_building_count": len(matches_by_building),
        "matched_holding_count": len(matched_holding_indexes),
        "unmatched_building_count": unmatched_building_count,
        "unmatched_holding_count": len(unmatched_holdings),
        "match_methods": match_method_counts,
        "ambiguous_match_count": ambiguous_count,
        "gap_flag_counts": {
            "no matching holding": unmatched_building_count,
            "possible under-declaration": under_declaration_count,
        },
        "source_flags": {
            "confidence_below_0_70_count": sum(
                building["confidence"] < LOW_CONFIDENCE_CUTOFF
                for building in buildings
            ),
            "overlap_pair_count": overlap_pair_count,
            "overlap_flagged_building_count": sum(
                building["overlap_pair_count"] > 0 for building in buildings
            ),
            "large_size_cutoff_sq_m": LARGE_AREA_CUTOFF_SQ_M,
            "large_size_flagged_building_count": sum(
                building["footprint_area_sq_m"] >= LARGE_AREA_CUTOFF_SQ_M
                for building in buildings
            ),
        },
        "matching_rule": (
            "Global linear-sum assignment: maximize the number of candidate "
            "matches, then maximize point-inside matches, then minimize total "
            "distance. Candidate pairs are inside a polygon or within the "
            f"{args.max_distance_m:g} m radius."
        ),
        "ambiguous_rule": (
            "A match is ambiguous if another candidate for the same holding "
            "or the same building has the same inside-versus-near category "
            f"and distance no more than {args.ambiguity_margin_m:g} m greater than "
            "the assigned candidate. Ambiguity is separate from gap flags."
        ),
        "configuration": {
            "metric_crs": METRIC_CRS,
            "minimum_footprint_area_sq_m": 20.0,
            "maximum_match_distance_m": args.max_distance_m,
            "under_declaration_threshold": args.under_declaration_threshold,
            "ambiguity_margin_m": args.ambiguity_margin_m,
        },
        "outputs": {
            "matches_and_building_flags": matches_file.name,
            "unmatched_holdings": unmatched_holdings_file.name,
        },
    }
    summary_file.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    summary["unmatched_holding_ids"] = [
        holding["synthetic_holding_id"] for holding in unmatched_holdings
    ]
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
