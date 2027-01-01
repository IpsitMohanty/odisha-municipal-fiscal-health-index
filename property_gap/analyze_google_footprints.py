"""Measure Google Open Buildings footprints and flag features for review."""

import csv
import json
from collections import Counter
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parent
INPUT_FILE = ROOT / "google_open_buildings.geojson"
METRICS_FILE = ROOT / "google_footprint_metrics.csv"
OVERLAPS_FILE = ROOT / "google_overlap_pairs.csv"
REVIEW_GEOJSON_FILE = ROOT / "google_footprint_review.geojson"
SUMMARY_FILE = ROOT / "google_footprint_area_summary.json"
LARGE_AREA_CUTOFF_SQ_M = 1000.0
LOW_CONFIDENCE_CUTOFF = 0.70
SMALL_AREA_CUTOFF_SQ_M = 20.0
OVERLAP_CUTOFF = 0.20


def main():
    source = json.loads(INPUT_FILE.read_text(encoding="utf-8"))
    source_features = source["features"]

    connection = duckdb.connect()
    connection.execute("INSTALL spatial")
    connection.execute("LOAD spatial")
    connection.execute(
        """
        CREATE TEMP TABLE footprints AS
        SELECT
            OGC_FID,
            'GOBV3-' || LPAD(CAST(OGC_FID + 1 AS VARCHAR), 6, '0') AS google_id,
            confidence,
            area_in_meters AS source_area_in_meters,
            centroid_latitude,
            centroid_longitude,
            full_plus_code,
            geom,
            ST_Transform(
                geom,
                'EPSG:4326',
                'EPSG:32645',
                always_xy := true
            ) AS geom_utm
        FROM ST_Read(?)
        """,
        [str(INPUT_FILE)],
    )
    connection.execute(
        """
        CREATE TEMP TABLE measured AS
        SELECT
            OGC_FID,
            google_id,
            confidence,
            source_area_in_meters,
            centroid_latitude,
            centroid_longitude,
            full_plus_code,
            geom,
            geom_utm,
            ST_Area(geom_utm) AS area_sq_m
        FROM footprints
        """
    )

    count, minimum, median, maximum = connection.execute(
        "SELECT COUNT(*), MIN(area_sq_m), MEDIAN(area_sq_m), MAX(area_sq_m) FROM measured"
    ).fetchone()
    ordered = connection.execute(
        """
        SELECT
            OGC_FID, google_id, area_sq_m, centroid_longitude,
            centroid_latitude, confidence, source_area_in_meters
        FROM measured
        ORDER BY area_sq_m, google_id
        """
    ).fetchall()
    smallest = ordered[:10]
    largest = list(reversed(ordered[-10:]))

    overlaps = connection.execute(
        f"""
        WITH candidates AS (
            SELECT
                a.google_id AS google_id_a,
                b.google_id AS google_id_b,
                ST_Area(ST_Intersection(a.geom_utm, b.geom_utm)) AS intersection_area_sq_m,
                LEAST(a.area_sq_m, b.area_sq_m) AS smaller_area_sq_m
            FROM measured a
            JOIN measured b
              ON a.OGC_FID < b.OGC_FID
             AND ST_Intersects(a.geom_utm, b.geom_utm)
        )
        SELECT
            google_id_a,
            google_id_b,
            intersection_area_sq_m,
            smaller_area_sq_m,
            intersection_area_sq_m / smaller_area_sq_m AS overlap_of_smaller
        FROM candidates
        WHERE smaller_area_sq_m > 0
          AND intersection_area_sq_m / smaller_area_sq_m > {OVERLAP_CUTOFF}
        ORDER BY overlap_of_smaller DESC, google_id_a, google_id_b
        """
    ).fetchall()

    overlap_counts = Counter()
    for row in overlaps:
        overlap_counts[row[0]] += 1
        overlap_counts[row[1]] += 1

    metrics = []
    review_features = []
    flag_counts = Counter()
    for fid, google_id, area, lon, lat, confidence, source_area in ordered:
        flags = []
        if area < SMALL_AREA_CUTOFF_SQ_M:
            flags.append("area_under_20_sq_m")
        if confidence < LOW_CONFIDENCE_CUTOFF:
            flags.append("confidence_below_0.70")
        if area >= LARGE_AREA_CUTOFF_SQ_M:
            flags.append("area_at_least_1000_sq_m")
        if overlap_counts[google_id]:
            flags.append("overlap_over_20_percent_of_smaller")
        for flag in flags:
            flag_counts[flag] += 1

        feature = dict(source_features[fid])
        properties = dict(feature.get("properties") or {})
        properties.update(
            {
                "google_id": google_id,
                "footprint_area_sq_m": area,
                "review_flags": ";".join(flags),
                "overlap_pair_count": overlap_counts[google_id],
            }
        )
        feature["properties"] = properties
        if flags:
            review_features.append(feature)
        metrics.append(
            {
                "google_id": google_id,
                "longitude": lon,
                "latitude": lat,
                "confidence": confidence,
                "source_area_in_meters": source_area,
                "footprint_area_sq_m": area,
                "area_under_20_sq_m": area < SMALL_AREA_CUTOFF_SQ_M,
                "confidence_below_0_70": confidence < LOW_CONFIDENCE_CUTOFF,
                "area_at_least_1000_sq_m": area >= LARGE_AREA_CUTOFF_SQ_M,
                "overlap_pair_count": overlap_counts[google_id],
                "review_flags": ";".join(flags),
            }
        )

    with METRICS_FILE.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(metrics[0]))
        writer.writeheader()
        writer.writerows(metrics)

    with OVERLAPS_FILE.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(
            [
                "google_id_a",
                "google_id_b",
                "intersection_area_sq_m",
                "smaller_area_sq_m",
                "overlap_of_smaller_pct",
            ]
        )
        for id_a, id_b, intersection, smaller, ratio in overlaps:
            writer.writerow([id_a, id_b, intersection, smaller, ratio * 100])

    REVIEW_GEOJSON_FILE.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "name": "Google Open Buildings V3 review flags",
                "features": review_features,
            },
            separators=(",", ":"),
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    def summary_rows(rows):
        return [
            {
                "google_id": row[1],
                "area_sq_m": row[2],
                "longitude": row[3],
                "latitude": row[4],
                "confidence": row[5],
            }
            for row in rows
        ]

    summary = {
        "source_file": INPUT_FILE.name,
        "feature_count": count,
        "measurement_crs": "EPSG:32645",
        "transform": "DuckDB spatial ST_Transform(..., always_xy := true)",
        "area_unit": "square metres",
        "area_sq_m": {
            "minimum": minimum,
            "median": median,
            "maximum": maximum,
        },
        "review_cutoffs": {
            "area_under_sq_m": SMALL_AREA_CUTOFF_SQ_M,
            "confidence_below": LOW_CONFIDENCE_CUTOFF,
            "unusually_large_area_at_least_sq_m": LARGE_AREA_CUTOFF_SQ_M,
            "overlap_fraction_of_smaller_polygon_strictly_over": OVERLAP_CUTOFF,
        },
        "flagged_feature_counts": dict(flag_counts),
        "flagged_feature_count": len(review_features),
        "overlap_pair_count": len(overlaps),
        "overlap_flagged_feature_count": len(overlap_counts),
        "ten_smallest": summary_rows(smallest),
        "ten_largest": summary_rows(largest),
        "outputs": {
            "all_feature_metrics": METRICS_FILE.name,
            "overlapping_pairs": OVERLAPS_FILE.name,
            "review_map_layer": REVIEW_GEOJSON_FILE.name,
        },
    }
    SUMMARY_FILE.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
