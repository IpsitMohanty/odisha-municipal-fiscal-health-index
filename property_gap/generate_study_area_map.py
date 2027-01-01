"""Convert the saved OSM building ways to GeoJSON and generate the study map."""

import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parent
RAW_FILE = ROOT / "osm_building_footprints_raw.json"
RELATIONS_FILE = ROOT / "building_relations_check.json"
METADATA_FILE = ROOT / "source_metadata.json"
GEOJSON_FILE = ROOT / "study_area_footprints.geojson"
GOOGLE_GEOJSON_FILE = ROOT / "google_open_buildings.geojson"
GOOGLE_METADATA_FILE = ROOT / "google_open_buildings_metadata.json"
GOOGLE_REVIEW_GEOJSON_FILE = ROOT / "google_footprint_review.geojson"
FIELD_VERIFICATION_GEOJSON_FILE = ROOT / "field_verification_tiers.geojson"
MAP_FILE = ROOT / "study_area_map.html"
PUBLIC_MAP_FILE = ROOT.parent / "docs" / "property-gap.html"

OSM_ATTRIBUTION = "© OpenStreetMap contributors"
OSM_LICENSE = "Open Database License (ODbL) 1.0"
GOOGLE_ATTRIBUTION = "Google Open Buildings V3, Google Research, CC BY 4.0"
PUBLIC_WARNING = (
    "Demonstration only. Tax records are synthetic. Highlighted buildings "
    "are not findings about any real property."
)
IMAGERY_ATTRIBUTION = (
    "Tiles © Esri — Source: Esri, Maxar, Earthstar Geographics, "
    "and the GIS User Community"
)
IMAGERY_ATTRIBUTION_HTML = (
    'Tiles © <a href="https://www.esri.com/en-us/legal/terms/master-agreement">'
    "Esri</a> — Source: Esri, Maxar, Earthstar Geographics, "
    'and the GIS User Community | <a href="https://www.esri.com/en-us/legal/terms/'
    'master-agreement">Terms of use</a>'
)


def orient(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def on_segment(a, b, point, epsilon=1e-12):
    return (
        min(a[0], b[0]) - epsilon <= point[0] <= max(a[0], b[0]) + epsilon
        and min(a[1], b[1]) - epsilon <= point[1] <= max(a[1], b[1]) + epsilon
        and abs(orient(a, b, point)) <= epsilon
    )


def segments_intersect(a, b, c, d):
    values = (
        orient(a, b, c),
        orient(a, b, d),
        orient(c, d, a),
        orient(c, d, b),
    )
    if (
        ((values[0] > 0 > values[1]) or (values[0] < 0 < values[1]))
        and ((values[2] > 0 > values[3]) or (values[2] < 0 < values[3]))
    ):
        return True
    return (
        (abs(values[0]) <= 1e-12 and on_segment(a, b, c))
        or (abs(values[1]) <= 1e-12 and on_segment(a, b, d))
        or (abs(values[2]) <= 1e-12 and on_segment(c, d, a))
        or (abs(values[3]) <= 1e-12 and on_segment(c, d, b))
    )


def ring_area(ring):
    return abs(
        sum(
            ring[i][0] * ring[(i + 1) % len(ring)][1]
            - ring[(i + 1) % len(ring)][0] * ring[i][1]
            for i in range(len(ring))
        )
        / 2
    )


def self_intersects(ring):
    edges = list(zip(ring[:-1], ring[1:]))
    for i, (start_a, end_a) in enumerate(edges):
        for j in range(i + 1, len(edges)):
            if j == i + 1 or (i == 0 and j == len(edges) - 1):
                continue
            if segments_intersect(start_a, end_a, *edges[j]):
                return True
    return False


def canonical_ring(ring):
    vertices = ring[:-1]
    candidates = []
    for sequence in (vertices, list(reversed(vertices))):
        for offset in range(len(sequence)):
            candidates.append(tuple(sequence[offset:] + sequence[:offset]))
    return min(candidates) if candidates else tuple(ring)


def point_inside_bbox(point, bbox):
    south, west, north, east = bbox
    return west <= point[0] <= east and south <= point[1] <= north


def geometry_crosses_bbox_edge(coords, bbox_edges, bbox):
    intersects_edge = any(
        segments_intersect(a, b, c, d)
        for a, b in zip(coords[:-1], coords[1:])
        for c, d in bbox_edges
    )
    inside = any(point_inside_bbox(point, bbox) for point in coords)
    outside = any(not point_inside_bbox(point, bbox) for point in coords)
    return intersects_edge and inside and outside


def escape_script_json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace(
        "</", "<\\/"
    )


def write_text_if_changed(path, content):
    if not path.exists() or path.read_text(encoding="utf-8") != content:
        path.write_text(content, encoding="utf-8")


def main():
    raw = json.loads(RAW_FILE.read_text(encoding="utf-8"))
    metadata = json.loads(METADATA_FILE.read_text(encoding="utf-8-sig"))
    relations = json.loads(RELATIONS_FILE.read_text(encoding="utf-8"))
    south, west, north, east = (
        float(value)
        for value in metadata["bbox_south_west_north_east"].split(",")
    )
    bbox = (south, west, north, east)
    bbox_edges = (
        ((west, south), (east, south)),
        ((east, south), (east, north)),
        ((east, north), (west, north)),
        ((west, north), (west, south)),
    )

    features = []
    all_coords = []
    closed_count = 0
    unclosed_count = 0
    invalid_count = 0
    crossing_count = 0
    canonical_geometries = {}

    for element in raw.get("elements", []):
        tags = element.get("tags", {})
        if element.get("type") != "way" or not tags.get("building"):
            continue
        coords = [
            [float(point["lon"]), float(point["lat"])]
            for point in element.get("geometry", [])
        ]
        if len(coords) < 2:
            invalid_count += 1
            continue
        all_coords.extend(coords)
        is_closed = len(coords) >= 4 and coords[0] == coords[-1]
        if is_closed:
            closed_count += 1
            ring = [tuple(point) for point in coords]
            reasons = (
                len(set(ring[:-1])) < 3
                or ring_area(ring[:-1]) == 0
                or self_intersects(ring)
                or any(
                    not math.isfinite(value)
                    for point in ring
                    for value in point
                )
            )
            if reasons:
                invalid_count += 1
            canonical_geometries.setdefault(canonical_ring(ring), []).append(
                element["id"]
            )
            geometry = {"type": "Polygon", "coordinates": [coords]}
        else:
            unclosed_count += 1
            geometry = {"type": "LineString", "coordinates": coords}

        if geometry_crosses_bbox_edge(coords, bbox_edges, bbox):
            crossing_count += 1
        properties = {
            "osm_type": "way",
            "osm_id": element["id"],
            "building": tags["building"],
        }
        properties.update({key: value for key, value in tags.items() if key != "building"})
        features.append(
            {
                "type": "Feature",
                "id": f'way/{element["id"]}',
                "properties": properties,
                "geometry": geometry,
            }
        )

    duplicate_groups = [
        ids for ids in canonical_geometries.values() if len(ids) > 1
    ]
    geojson = {
        "type": "FeatureCollection",
        "name": "Bhubaneswar study area OSM building ways",
        "features": features,
    }
    write_text_if_changed(
        GEOJSON_FILE,
        json.dumps(geojson, ensure_ascii=False, separators=(",", ":")) + "\n",
    )
    google_geojson = None
    google_count = 0
    if GOOGLE_GEOJSON_FILE.exists():
        google_geojson = json.loads(
            GOOGLE_GEOJSON_FILE.read_text(encoding="utf-8")
        )
        google_count = len(google_geojson.get("features", []))
    review_geojson = None
    review_count = 0
    if GOOGLE_REVIEW_GEOJSON_FILE.exists():
        review_geojson = json.loads(
            GOOGLE_REVIEW_GEOJSON_FILE.read_text(encoding="utf-8")
        )
        review_count = len(review_geojson.get("features", []))
    field_verification_geojson = None
    field_tier_counts = {1: 0, 2: 0}
    if FIELD_VERIFICATION_GEOJSON_FILE.exists():
        field_verification_geojson = json.loads(
            FIELD_VERIFICATION_GEOJSON_FILE.read_text(encoding="utf-8")
        )
        for feature in field_verification_geojson.get("features", []):
            tier = int(feature["properties"]["priority_tier"])
            field_tier_counts[tier] = field_tier_counts.get(tier, 0) + 1

    bbox_bounds = [[south, west], [north, east]]
    map_bounds = [
        [min(point[1] for point in all_coords), min(point[0] for point in all_coords)],
        [max(point[1] for point in all_coords), max(point[0] for point in all_coords)],
    ]
    def render_map(public_page):
        map_title = (
            "Property-gap field-verification demonstration — Bhubaneswar study area"
            if public_page
            else "Bhubaneswar study area — Google primary, OSM comparison"
        )
        panel = (
            f"""<aside id="infoPanel"><div class="demo-label">Demo · synthetic tax records · not findings about real properties</div>
<details id="infoDetails" open><summary>About this demonstration and results</summary>
<div class="infoBody"><p class="full-warning">{PUBLIC_WARNING}</p>
<p>This study area is a small bounding box, not a ward. Google Open Buildings V3 is the primary footprint layer; OSM is available for comparison.</p>
<table class="results"><thead><tr><th>Measure</th><th>Original</th><th>Range across six seeds</th></tr></thead><tbody>
<tr><td>Correct building match</td><td>86.1%</td><td>86.1–89.1%</td></tr>
<tr><td>No-holding precision / recall</td><td>72.4% / 72.4%</td><td>72.4–86.8% / 72.4–86.8%</td></tr>
<tr><td>Under-declaration precision</td><td>59.1%</td><td>59.1–69.0%</td></tr>
<tr><td>Under-declaration recall</td><td>85.3%</td><td>85.3–93.7%</td></tr>
</tbody></table>
<p>These are sensitivity results on synthetic data, not real-world findings.</p>
<a href="https://github.com/IpsitMohanty/odisha-municipal-fiscal-health-index/blob/main/property_gap/README.md">Read the property_gap README</a></div></details></aside>
<div id="legend" aria-label="Map legend"><b>Map key</b><span><i class="swatch tier1"></i>Tier 1: unambiguous flagged building</span><span><i class="swatch tier2"></i>Tier 2: ambiguous flagged building</span><span><i class="swatch study"></i>Study-area box</span></div>"""
            if public_page
            else f"""<div id="note"><strong>Bhubaneswar study area — Google primary; OSM comparison</strong>
Google Open Buildings V3: {google_count} polygons selected by centroid within the study box; {review_count} source-flagged for review. Field verification tiers: {field_tier_counts[1]} Tier 1 (green), {field_tier_counts[2]} Tier 2 (amber). OpenStreetMap comparison: {len(features)} ways ({closed_count} closed rings, {unclosed_count} open ways; {crossing_count} cross the query-box edge).
OSM: <a href="https://www.openstreetmap.org/copyright">{OSM_ATTRIBUTION}</a>, ODbL 1.0. Google: <a href="https://creativecommons.org/licenses/by/4.0/">Google Open Buildings V3, CC BY 4.0</a>. Imagery: <a href="https://www.esri.com/en-us/legal/terms/master-agreement">Esri World Imagery terms</a>; tiles © Esri, Maxar, Earthstar Geographics and GIS User Community. Footprints are not legal property boundaries.</div>"""
        )
        warning = PUBLIC_WARNING if public_page else ""
        details_mobile = (
            "if(window.matchMedia('(max-width:640px)').matches){document.getElementById('infoDetails').open=false;}"
            if public_page
            else ""
        )
        default_layers = (
            "fieldLayer.addTo(map);bboxLayer.addTo(map);"
            if public_page
            else "googleLayer.addTo(map);buildingLayer.addTo(map);reviewLayer.addTo(map);fieldLayer.addTo(map);bboxLayer.addTo(map);"
        )
        return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{map_title}</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" crossorigin="">
<style>
html,body,#map{{height:100%;margin:0}}body{{font:14px/1.45 system-ui,Arial,sans-serif}}
#note{{position:absolute;z-index:1000;top:10px;left:55px;max-width:440px;background:#fff;padding:9px 12px;border:1px solid #555;border-radius:4px;box-shadow:0 1px 5px #666}}
#note strong{{display:block}}
#infoPanel{{position:absolute;z-index:1000;top:10px;left:55px;width:min(470px,calc(100vw - 70px));max-height:70vh;overflow:auto}}
#infoPanel .demo-label{{margin:0 0 6px;padding:5px 8px;background:rgba(24,28,32,.82);border-radius:4px;color:#fff;font-size:.76rem;line-height:1.35}}
#infoPanel details{{background:#fff;border:1px solid #555;border-radius:6px;box-shadow:0 1px 5px #666}}
#infoPanel summary{{cursor:pointer;padding:9px 12px;font-weight:700}}
.infoBody{{padding:0 12px 12px}}.infoBody p{{margin:.5em 0}}.infoBody .full-warning{{font-weight:700}}
.results{{border-collapse:collapse;width:100%;font-size:.84rem}}.results th,.results td{{padding:5px;text-align:left;border-bottom:1px solid #ccc}}
#legend{{position:absolute;z-index:1000;bottom:32px;left:10px;display:grid;gap:4px;max-width:calc(100vw - 110px);padding:8px 10px;background:#fff;border:1px solid #555;border-radius:5px;box-shadow:0 1px 5px #666;font-size:12px}}
.swatch{{display:inline-block;width:13px;height:13px;margin-right:6px;vertical-align:-2px;border:2px solid}}
.tier1{{background:#00e676;border-color:#00b85f}}.tier2{{background:#ff9800;border-color:#df7600}}.study{{background:transparent;border-color:#d3b000;border-style:dashed}}
.leaflet-control-attribution{{max-width:calc(100vw - 20px);white-space:normal}}
@media(max-width:640px){{#infoPanel{{top:8px;left:48px;right:8px;width:auto;max-height:62vh}}#infoPanel .demo-label{{margin-right:50px;font-size:.64rem;line-height:1.2;padding:4px 5px}}#legend{{bottom:34px;left:8px;font-size:11px;max-width:calc(100vw - 100px)}}.leaflet-control-attribution{{font-size:9px;line-height:1.2}}}}
</style></head>
<body>{panel}<div id="map"></div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" crossorigin=""></script>
<script>
const publicPage={str(public_page).lower()};
const publicWarning={escape_script_json(warning)};
const warningSuffix=publicWarning?'<br><strong>'+publicWarning+'</strong>':'';
const footprints={escape_script_json(geojson)};
const googleFootprints={escape_script_json(google_geojson)};
const googleReviewFootprints={escape_script_json(review_geojson)};
const fieldVerificationTiers={escape_script_json(field_verification_geojson)};
const bbox={escape_script_json(bbox_bounds)};
const mapBounds={escape_script_json(map_bounds)};
const map=L.map('map');
L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}',{{maxZoom:19,attribution:'{IMAGERY_ATTRIBUTION_HTML}'}}).addTo(map);
if(publicPage){{map.attributionControl.addAttribution('<a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a> (ODbL 1.0) | Google Open Buildings V3, Google Research, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>');}}
map.fitBounds(mapBounds);
const buildingLayer=L.geoJSON(footprints,{{style:{{color:'#00ffff',weight:2,opacity:1,fillColor:'#00bcd4',fillOpacity:0.16}},onEachFeature:(feature,layer)=>{{const p=feature.properties||{{}};layer.bindPopup('OSM comparison way/'+p.osm_id+'<br>building='+p.building+(p.name?'<br>'+p.name:'')+warningSuffix);}}}});
const googleLayer=L.geoJSON(googleFootprints,{{style:{{color:'#ff3b30',weight:2,opacity:1,fillColor:'#ff6b5e',fillOpacity:0.12}},onEachFeature:(feature,layer)=>{{const p=feature.properties||{{}};layer.bindPopup('Google Open Buildings V3<br>confidence='+p.confidence+'<br>area='+p.area_in_meters+' m²'+warningSuffix);}}}});
const reviewLayer=L.geoJSON(googleReviewFootprints,{{style:{{color:'#d000ff',weight:3,opacity:1,fillColor:'#d000ff',fillOpacity:0.2}},onEachFeature:(feature,layer)=>{{const p=feature.properties||{{}};layer.bindPopup((p.google_id||'Google footprint')+'<br>Review flags: '+(p.review_flags||'none')+warningSuffix);}}}});
const fieldLayer=L.geoJSON(fieldVerificationTiers,{{style:(feature)=>{{const tier=feature.properties.priority_tier;const color=tier===1?'#00e676':'#ff9800';return{{color,weight:4,opacity:1,fillColor:color,fillOpacity:0.24}};}},onEachFeature:(feature,layer)=>{{const p=feature.properties||{{}};layer.bindPopup((p.tier_label||'Field verification')+'<br>'+p.google_building_id+'<br>Gap flags: '+(p.gap_flags||'none')+'<br>Source review flags: '+(p.source_review_flags||'none')+warningSuffix);}}}});
const bboxLayer=L.rectangle(bbox,{{color:'#ffdf00',weight:2,opacity:1,fill:false,dashArray:'8 6'}});
const overlayLayers={{'Google Open Buildings V3 — primary':googleLayer,'OpenStreetMap — comparison':buildingLayer,'Google polygons flagged for review':reviewLayer,'Field verification tiers (T1 green / T2 amber)':fieldLayer,'Study-area query box':bboxLayer}};
{default_layers}
L.control.layers(null,overlayLayers,{{collapsed:publicPage}}).addTo(map);
{details_mobile}
</script></body></html>
"""

    write_text_if_changed(MAP_FILE, render_map(False))
    PUBLIC_MAP_FILE.parent.mkdir(parents=True, exist_ok=True)
    write_text_if_changed(PUBLIC_MAP_FILE, render_map(True))

    relation_count = sum(
        1 for element in relations.get("elements", []) if element.get("type") == "relation"
    )
    metadata.update(
        {
            "study_area_label": (
                "Small Bhubaneswar study area; not an administrative ward boundary."
            ),
            "attribution": OSM_ATTRIBUTION,
            "license": OSM_LICENSE,
            "license_url": "https://opendatacommons.org/licenses/odbl/1-0/",
            "attribution_url": "https://www.openstreetmap.org/copyright",
            "relation_check": {
                "query": (
                    "Building-tagged, type=building, or building-tagged "
                    "multipolygon relations in the same bbox"
                ),
                "snapshot_utc": relations.get("osm3s", {}).get(
                    "timestamp_osm_base"
                ),
                "relation_count": relation_count,
                "result": "No matching relations returned."
                if relation_count == 0
                else f"{relation_count} matching relations returned.",
            },
            "geometry_validation": {
                "feature_count": len(features),
                "closed_polygon_rings": closed_count,
                "unclosed_ways": unclosed_count,
                "invalid_closed_or_short_geometries": invalid_count,
                "exact_duplicate_geometry_groups": len(duplicate_groups),
                "buildings_crossing_bbox_edge": crossing_count,
                "method": (
                    "Checked ring closure, at least three distinct vertices, "
                    "non-zero shoelace area, finite coordinates, and "
                    "non-adjacent segment self-intersections; exact duplicates "
                    "compared after normalizing ring orientation and start vertex."
                ),
            },
            "satellite_imagery": {
                "provider": "Esri World Imagery tile service",
                "attribution": IMAGERY_ATTRIBUTION,
                "terms_url": "https://www.esri.com/en-us/legal/terms/master-agreement",
                "url": (
                    "https://server.arcgisonline.com/ArcGIS/rest/services/"
                    "World_Imagery/MapServer/tile/{z}/{y}/{x}"
                ),
            },
        }
    )
    write_text_if_changed(
        METADATA_FILE,
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n",
    )
    print(
        f"Generated {len(features)} features; {closed_count} closed, "
        f"{unclosed_count} unclosed, {invalid_count} invalid, "
        f"{len(duplicate_groups)} duplicate groups, "
        f"{crossing_count} bbox-edge crossings; "
        f"{relation_count} building relations."
    )


if __name__ == "__main__":
    main()
