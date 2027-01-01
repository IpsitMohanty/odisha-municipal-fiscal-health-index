"""Generate a synthetic holding register and separate evaluation ground truth."""

import argparse
import csv
import json
import math
import random
from pathlib import Path

from pyproj import Transformer
from shapely import transform as transform_geometry
from shapely.geometry import Point, shape


ROOT = Path(__file__).resolve().parent
FOOTPRINTS_FILE = ROOT / "google_open_buildings.geojson"
METRICS_FILE = ROOT / "google_footprint_metrics.csv"
REGISTER_FILE = ROOT / "synthetic_holding_register.csv"
GROUND_TRUTH_FILE = ROOT / "synthetic_ground_truth.csv"
SUMMARY_FILE = ROOT / "synthetic_generation_summary.json"
SEED = 20261231
ELIGIBLE_AREA_SQ_M = 20.0
NO_HOLDING_RATE = 0.08
UNDER_DECLARED_RATE = 0.10
UNDER_DECLARED_MIN = 0.10
UNDER_DECLARED_MAX = 0.50
NORMAL_AREA_VARIATION = 0.05
LOCATION_NOISE_STD_M = 3.0
METRIC_CRS = "EPSG:32645"


def sample_inside(geometry, rng):
    min_x, min_y, max_x, max_y = geometry.bounds
    for _ in range(100000):
        point = Point(
            rng.uniform(min_x, max_x),
            rng.uniform(min_y, max_y),
        )
        if geometry.contains(point):
            return point
    raise RuntimeError("Could not sample a point inside a footprint.")


def nearest_count(rate, population):
    return math.floor(rate * population + 0.5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--out-dir", type=Path, default=ROOT)
    args = parser.parse_args()
    output_dir = args.out_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    register_file = output_dir / REGISTER_FILE.name
    ground_truth_file = output_dir / GROUND_TRUTH_FILE.name
    summary_file = output_dir / SUMMARY_FILE.name

    geojson = json.loads(FOOTPRINTS_FILE.read_text(encoding="utf-8"))
    with METRICS_FILE.open(encoding="utf-8", newline="") as file:
        metrics_by_id = {
            row["google_id"]: row for row in csv.DictReader(file)
        }

    forward = Transformer.from_crs(
        "EPSG:4326", METRIC_CRS, always_xy=True
    )
    inverse = Transformer.from_crs(
        METRIC_CRS, "EPSG:4326", always_xy=True
    )
    all_features = []
    eligible = []
    for index, feature in enumerate(geojson["features"], start=1):
        google_id = f"GOBV3-{index:06d}"
        metric = metrics_by_id[google_id]
        area = float(metric["footprint_area_sq_m"])
        geometry = transform_geometry(
            shape(feature["geometry"]),
            forward.transform,
            interleaved=False,
        )
        if area >= ELIGIBLE_AREA_SQ_M:
            eligible.append((google_id, geometry, metric, area))
        all_features.append((google_id, geometry, metric, area))

    rng = random.Random(args.seed)
    eligible_ids = [item[0] for item in eligible]
    missing_count = nearest_count(NO_HOLDING_RATE, len(eligible))
    under_declared_count = nearest_count(UNDER_DECLARED_RATE, len(eligible))
    missing_ids = set(rng.sample(eligible_ids, missing_count))
    under_declared_pool = [
        google_id for google_id in eligible_ids if google_id not in missing_ids
    ]
    under_declared_ids = set(
        rng.sample(under_declared_pool, under_declared_count)
    )

    register_rows = []
    truth_rows = []
    for google_id, geometry, metric, true_area in all_features:
        confidence = float(metric["confidence"])
        overlap_pair_count = int(metric["overlap_pair_count"])
        large_size_flag = metric["area_at_least_1000_sq_m"] == "True"
        common_truth = {
            "google_building_id": google_id,
            "source_confidence": confidence,
            "source_overlap_flag": overlap_pair_count > 0,
            "source_overlap_pair_count": overlap_pair_count,
            "source_large_size_flag": large_size_flag,
            "true_area_sq_m": true_area,
        }

        if true_area < ELIGIBLE_AREA_SQ_M:
            truth = {
                **common_truth,
                "assessment_status": "not assessed",
                "synthetic_holding_id": "",
                "injected_error": "not assessed",
                "declared_area_sq_m": "",
                "under_declaration_fraction": "",
                "initial_longitude": "",
                "initial_latitude": "",
                "noise_east_m": "",
                "noise_north_m": "",
            }
            truth_rows.append(truth)
            continue

        if google_id in missing_ids:
            truth = {
                **common_truth,
                "assessment_status": "eligible",
                "synthetic_holding_id": "",
                "injected_error": "no holding",
                "declared_area_sq_m": "",
                "under_declaration_fraction": "",
                "initial_longitude": "",
                "initial_latitude": "",
                "noise_east_m": "",
                "noise_north_m": "",
            }
            truth_rows.append(truth)
            continue

        holding_id = f"SYN-H{len(register_rows) + 1:06d}"
        initial_point = sample_inside(geometry, rng)
        noise_east = rng.gauss(0, LOCATION_NOISE_STD_M)
        noise_north = rng.gauss(0, LOCATION_NOISE_STD_M)
        longitude, latitude = inverse.transform(
            initial_point.x + noise_east,
            initial_point.y + noise_north,
        )
        initial_longitude, initial_latitude = inverse.transform(
            initial_point.x, initial_point.y
        )

        if google_id in under_declared_ids:
            under_declaration_fraction = rng.uniform(
                UNDER_DECLARED_MIN, UNDER_DECLARED_MAX
            )
            declared_area = true_area * (1 - under_declaration_fraction)
            injected_error = "under-declared area"
        else:
            under_declaration_fraction = 0.0
            area_multiplier = rng.uniform(
                1 - NORMAL_AREA_VARIATION,
                1 + NORMAL_AREA_VARIATION,
            )
            declared_area = true_area * area_multiplier
            injected_error = "none"

        register_rows.append(
            {
                "synthetic_holding_id": holding_id,
                "declared_area_sq_m": declared_area,
                "longitude": longitude,
                "latitude": latitude,
            }
        )
        truth = {
            **common_truth,
            "assessment_status": "eligible",
            "synthetic_holding_id": holding_id,
            "injected_error": injected_error,
            "declared_area_sq_m": declared_area,
            "under_declaration_fraction": under_declaration_fraction,
            "initial_longitude": initial_longitude,
            "initial_latitude": initial_latitude,
            "noise_east_m": noise_east,
            "noise_north_m": noise_north,
        }
        truth_rows.append(truth)

    with register_file.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "synthetic_holding_id",
                "declared_area_sq_m",
                "longitude",
                "latitude",
            ],
        )
        writer.writeheader()
        writer.writerows(register_rows)

    truth_fields = [
        "google_building_id",
        "assessment_status",
        "synthetic_holding_id",
        "injected_error",
        "true_area_sq_m",
        "declared_area_sq_m",
        "under_declaration_fraction",
        "source_confidence",
        "source_overlap_flag",
        "source_overlap_pair_count",
        "source_large_size_flag",
        "initial_longitude",
        "initial_latitude",
        "noise_east_m",
        "noise_north_m",
    ]
    with ground_truth_file.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=truth_fields)
        writer.writeheader()
        writer.writerows(truth_rows)

    summary = {
        "label": "SYNTHETIC DATA ONLY",
        "seed": args.seed,
        "input_feature_count": len(all_features),
        "eligible_area_cutoff_sq_m": ELIGIBLE_AREA_SQ_M,
        "eligible_building_count": len(eligible),
        "not_assessed_count": len(all_features) - len(eligible),
        "eligible_buildings_without_holdings": missing_count,
        "eligible_buildings_under_declared": under_declared_count,
        "synthetic_holding_count": len(register_rows),
        "area_assumptions": {
            "under_declaration_fraction_range": [
                UNDER_DECLARED_MIN,
                UNDER_DECLARED_MAX,
            ],
            "other_declared_area_variation_range": [
                -NORMAL_AREA_VARIATION,
                NORMAL_AREA_VARIATION,
            ],
        },
        "location_assumptions": {
            "initial_point": "Randomly sampled inside the projected footprint.",
            "noise_crs": METRIC_CRS,
            "noise_distribution": "Independent Gaussian per axis.",
            "noise_standard_deviation_m_per_axis": LOCATION_NOISE_STD_M,
        },
        "ground_truth_file": ground_truth_file.name,
        "ground_truth_warning": (
            "Evaluation-only. Matching code must never read this file."
        ),
    }
    summary_file.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
