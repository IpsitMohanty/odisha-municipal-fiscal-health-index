"""Download and filter the Google Open Buildings V3 shard for the study area."""

import csv
import gzip
import io
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

from shapely import wkt
from shapely.geometry import mapping
from s2sphere import CellId, LatLng


ROOT = Path(__file__).resolve().parent
OSM_METADATA_FILE = ROOT / "source_metadata.json"
OUTPUT_FILE = ROOT / "google_open_buildings.geojson"
METADATA_FILE = ROOT / "google_open_buildings_metadata.json"
DATASET_URL = "https://sites.research.google/gr/open-buildings/"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
DATASET_DATE = "2023-05-30"


def main():
    osm_metadata = json.loads(OSM_METADATA_FILE.read_text(encoding="utf-8-sig"))
    south, west, north, east = (
        float(value)
        for value in osm_metadata["bbox_south_west_north_east"].split(",")
    )
    center_lat = (south + north) / 2
    center_lon = (west + east) / 2
    shard = CellId.from_lat_lng(
        LatLng.from_degrees(center_lat, center_lon)
    ).parent(6).to_token()
    shard_url = (
        "https://storage.googleapis.com/open-buildings-data/v3/"
        f"polygons_s2_level_6_gzip_no_header/{shard}_buildings.csv.gz"
    )

    request = Request(
        shard_url,
        headers={"User-Agent": "property-gap-study-area/1.0"},
    )
    features = []
    confidence_bands = Counter()
    confidence_values = []
    with urlopen(request, timeout=180) as response:
        last_modified = response.headers.get("Last-Modified")
        with gzip.GzipFile(fileobj=response) as compressed:
            text = io.TextIOWrapper(compressed, encoding="utf-8", newline="")
            for row in csv.reader(text):
                if len(row) < 6:
                    continue
                latitude, longitude = float(row[0]), float(row[1])
                if not (south <= latitude <= north and west <= longitude <= east):
                    continue

                area_m2 = float(row[2])
                confidence = float(row[3])
                geometry = wkt.loads(row[4])
                confidence_values.append(confidence)
                if confidence < 0.70:
                    confidence_bands["0.65-<0.70"] += 1
                elif confidence < 0.75:
                    confidence_bands["0.70-<0.75"] += 1
                else:
                    confidence_bands["0.75-1.00"] += 1
                features.append(
                    {
                        "type": "Feature",
                        "properties": {
                            "confidence": confidence,
                            "area_in_meters": area_m2,
                            "full_plus_code": row[5],
                            "centroid_latitude": latitude,
                            "centroid_longitude": longitude,
                        },
                        "geometry": mapping(geometry),
                    }
                )

    collection = {
        "type": "FeatureCollection",
        "name": "Google Open Buildings V3 — Bhubaneswar study area",
        "features": features,
    }
    OUTPUT_FILE.write_text(
        json.dumps(collection, separators=(",", ":"), ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    metadata = {
        "dataset": "Google Open Buildings V3",
        "dataset_url": DATASET_URL,
        "dataset_release_date": DATASET_DATE,
        "retrieved_utc": datetime.now(timezone.utc).isoformat(),
        "shard_url": shard_url,
        "s2_level": 6,
        "s2_shard_token": shard,
        "shard_last_modified": last_modified,
        "bbox_south_west_north_east": f"{south},{west},{north},{east}",
        "selection_method": (
            "Included source polygons whose published centroid latitude and "
            "longitude fall within the study-area bounding box; source polygons "
            "are not clipped to the box."
        ),
        "feature_count": len(features),
        "confidence_distribution": dict(confidence_bands),
        "confidence_min": min(confidence_values) if confidence_values else None,
        "confidence_max": max(confidence_values) if confidence_values else None,
        "confidence_mean": (
            sum(confidence_values) / len(confidence_values)
            if confidence_values
            else None
        ),
        "license": "Creative Commons Attribution 4.0 International (CC BY 4.0)",
        "license_url": LICENSE_URL,
        "attribution": (
            "Google Open Buildings V3, Google Research, CC BY 4.0"
        ),
        "osm_data_modified": False,
    }
    METADATA_FILE.write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(metadata, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
