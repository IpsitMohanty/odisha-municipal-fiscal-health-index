"""Export flagged buildings from saved matcher output, never ground truth."""

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
MATCHES_FILE = ROOT / "synthetic_building_matches.csv"
FOOTPRINTS_FILE = ROOT / "google_open_buildings.geojson"
CSV_FILE = ROOT / "field_verification_list.csv"
GEOJSON_FILE = ROOT / "field_verification_tiers.geojson"


def truth(value):
    return value.strip().lower() == "true"


def main():
    with MATCHES_FILE.open(encoding="utf-8", newline="") as file:
        matcher_rows = list(csv.DictReader(file))
    geojson = json.loads(FOOTPRINTS_FILE.read_text(encoding="utf-8"))
    feature_by_id = {
        f"GOBV3-{index:06d}": feature
        for index, feature in enumerate(geojson["features"], start=1)
    }

    field_rows = []
    map_features = []
    expected_gap_flagged_ids = {
        row["google_building_id"]
        for row in matcher_rows
        if row["gap_flags"].strip()
    }
    for row in matcher_rows:
        gap_flags = [
            flag.strip()
            for flag in row["gap_flags"].split(";")
            if flag.strip()
        ]
        source_flags = []
        if truth(row["confidence_below_0_70"]):
            source_flags.append("confidence below 0.70")
        if truth(row["overlap_flag"]):
            source_flags.append("overlap over 20% of smaller polygon")
        if truth(row["large_size_flag"]):
            source_flags.append("large footprint at least 1,000 sq m")
        if not gap_flags:
            continue

        ambiguous = truth(row["ambiguous_match"])
        tier = 2 if ambiguous else 1
        tier_label = (
            "Tier 1 - unambiguous flags"
            if tier == 1
            else "Tier 2 - ambiguous match with flags"
        )
        field_row = {
            "priority_tier": tier,
            "tier_label": tier_label,
            "google_building_id": row["google_building_id"],
            "synthetic_holding_id": row["synthetic_holding_id"],
            "footprint_area_sq_m": float(row["footprint_area_sq_m"]),
            "confidence": float(row["confidence"]),
            "match_method": row["match_method"],
            "match_distance_m": row["match_distance_m"],
            "ambiguous_match": ambiguous,
            "gap_flags": "; ".join(gap_flags),
            "confidence_below_0_70": truth(row["confidence_below_0_70"]),
            "overlap_flag": truth(row["overlap_flag"]),
            "overlap_pair_count": int(row["overlap_pair_count"]),
            "large_size_flag": truth(row["large_size_flag"]),
            "source_review_flags": "; ".join(source_flags),
        }
        field_rows.append(field_row)

        source_feature = feature_by_id[row["google_building_id"]]
        map_features.append(
            {
                "type": "Feature",
                "id": row["google_building_id"],
                "geometry": source_feature["geometry"],
                "properties": field_row,
            }
        )

    exported_ids = [row["google_building_id"] for row in field_rows]
    if len(exported_ids) != len(set(exported_ids)):
        raise ValueError("Field-verification list contains duplicate building IDs.")
    if set(exported_ids) != expected_gap_flagged_ids:
        missing_ids = sorted(expected_gap_flagged_ids - set(exported_ids))
        unexpected_ids = sorted(set(exported_ids) - expected_gap_flagged_ids)
        raise ValueError(
            "Field-verification IDs do not exactly match non-empty matcher "
            f"gap_flags; missing={missing_ids}, unexpected={unexpected_ids}"
        )

    field_rows.sort(
        key=lambda row: (
            row["priority_tier"],
            -row["footprint_area_sq_m"],
            row["google_building_id"],
        )
    )
    map_features.sort(
        key=lambda feature: (
            feature["properties"]["priority_tier"],
            -feature["properties"]["footprint_area_sq_m"],
            feature["properties"]["google_building_id"],
        )
    )
    fields = list(field_rows[0]) if field_rows else []
    with CSV_FILE.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        if fields:
            writer.writeheader()
            writer.writerows(field_rows)
    GEOJSON_FILE.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "name": "Synthetic field verification tiers",
                "features": map_features,
            },
            separators=(",", ":"),
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    counts = {
        "tier_1_unambiguous": sum(
            row["priority_tier"] == 1 for row in field_rows
        ),
        "tier_2_ambiguous": sum(
            row["priority_tier"] == 2 for row in field_rows
        ),
    }
    print(
        json.dumps(
            {
                "selection_source": MATCHES_FILE.name,
                "ground_truth_read": False,
                "sort_order": "tier ascending, footprint area descending",
                "flagged_buildings": len(field_rows),
                "tier_counts": counts,
                "outputs": [CSV_FILE.name, GEOJSON_FILE.name],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
