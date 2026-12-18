#!/usr/bin/env python3
"""
eu-traces-geojson-fixer — Zero-dependency RFC-7946 GeoJSON validator & auto-repair CLI
for European Commission TRACES NT (EU Deforestation Regulation 2023/1115 / EUDR).

Fixes:
  1. Unclosed polygon exterior rings (first != last coordinate)
  2. Duplicate consecutive vertices
  3. Out-of-bounds WGS-84 (EPSG:4326) coordinates or swapped lat/lon warning
  4. Precision audit (>= 6 decimal places recommended by EU TRACES NT)
  5. Polygon self-intersection detection & EUDR Article 9 4.0-hectare Point rule

For cloud-penetrating Copernicus Sentinel-1 SAR + ESA WorldCover 2020 deforestation
verification and batch Excel-to-TRACES 5-file customs PDF packages, visit:
  https://terraeo.com/eudr
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys
from typing import Any, Dict, List, Tuple


def _ring_area_ha(ring: List[List[float]]) -> float:
    if len(ring) < 4:
        return 0.0
    lat0 = math.radians(sum(p[1] for p in ring[:-1]) / max(1, len(ring) - 1))
    m_lat = 111132.92
    m_lon = 111412.84 * math.cos(lat0)
    area_m2 = 0.0
    for i in range(len(ring) - 1):
        x1, y1 = ring[i][0] * m_lon, ring[i][1] * m_lat
        x2, y2 = ring[i + 1][0] * m_lon, ring[i + 1][1] * m_lat
        area_m2 += x1 * y2 - x2 * y1
    return round(abs(area_m2) * 0.5 / 10000.0, 4)


def _ccw(a: Tuple[float, float], b: Tuple[float, float], c: Tuple[float, float]) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _segments_intersect(
    p1: Tuple[float, float], p2: Tuple[float, float],
    p3: Tuple[float, float], p4: Tuple[float, float],
) -> bool:
    d1, d2 = _ccw(p3, p4, p1), _ccw(p3, p4, p2)
    d3, d4 = _ccw(p1, p2, p3), _ccw(p1, p2, p4)
    return ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0))


def repair_feature_geometry(geom: Dict[str, Any], declared_area_ha: float = 0.0) -> Dict[str, Any]:
    repairs: List[str] = []
    warnings: List[str] = []
    errors: List[str] = []

    gtype = geom.get("type")
    if gtype == "Point":
        coords = geom.get("coordinates") or []
        if len(coords) < 2:
            raise ValueError("Point requires [longitude, latitude]")
        lon, lat = float(coords[0]), float(coords[1])
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            errors.append(f"Coordinates [{lon}, {lat}] exceed WGS-84 bounds (check if projected UTM or swapped lat/lon).")
        if declared_area_ha >= 4.0:
            errors.append(f"EUDR Article 9 Violation: Plot is {declared_area_ha} ha (>= 4.0 ha), which requires a closed Polygon rather than a GPS Point.")
        return {
            "valid_for_traces_nt": len(errors) == 0,
            "geometry_type": "Point",
            "area_ha": declared_area_ha or 1.0,
            "repairs": repairs,
            "warnings": warnings,
            "errors": errors,
            "repaired_geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]},
        }

    if gtype not in ("Polygon", "MultiPolygon"):
        raise ValueError(f"Unsupported geometry type for EU TRACES NT: {gtype}")

    rings = geom.get("coordinates") or []
    if gtype == "MultiPolygon":
        outer = rings[0][0] if rings and rings[0] else []
        if rings and len(rings[0]) > 1:
            repairs.append(f"Stripped {len(rings[0]) - 1} internal hole ring(s) (EU TRACES NT rejects doughnut polygons)")
    else:
        outer = rings[0] if rings else []
        if len(rings) > 1:
            repairs.append(f"Stripped {len(rings) - 1} internal hole ring(s) (EU TRACES NT rejects doughnut polygons)")
    if len(outer) < 3:
        raise ValueError("Polygon exterior ring requires at least 3 distinct vertices.")

    cleaned: List[List[float]] = []
    low_prec = False
    swapped_cnt = 0
    for pt in outer:
        lon, lat = float(pt[0]), float(pt[1])
        if abs(lat) > 90 and abs(lon) <= 90 and abs(lat) <= 180:
            lon, lat = lat, lon
            swapped_cnt += 1
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            errors.append(f"Out-of-bounds WGS-84 vertex [{lon}, {lat}]. Reproject to EPSG:4326.")
        if abs(lon - round(lon, 4)) < 1e-9 and abs(lat - round(lat, 4)) < 1e-9:
            low_prec = True
        c = [round(lon, 6), round(lat, 6)]
        if not cleaned or cleaned[-1] != c:
            cleaned.append(c)
        else:
            repairs.append("Removed duplicate consecutive vertex")
    if swapped_cnt > 0:
        repairs.append(f"Auto-swapped {swapped_cnt} inverted [lat, lon] vertex pair(s) to WGS-84 [lon, lat]")

    if cleaned[0] != cleaned[-1]:
        cleaned.append(cleaned[0])
        repairs.append("Closed open exterior polygon ring (RFC-7946 / EU TRACES NT requirement)")

    if low_prec:
        warnings.append("Vertices have <= 4 decimal places; EU TRACES NT recommends >= 6 decimals (~0.11m precision).")

    segs = len(cleaned) - 1
    intersections = 0
    for i in range(segs):
        for j in range(i + 2, segs):
            if i == 0 and j == segs - 1:
                continue
            if _segments_intersect(tuple(cleaned[i]), tuple(cleaned[i + 1]), tuple(cleaned[j]), tuple(cleaned[j + 1])):
                intersections += 1
    if intersections > 0:
        errors.append(f"Detected {intersections} polygon self-intersection(s); EU TRACES NT will reject figure-8 boundaries.")

    area_ha = _ring_area_ha(cleaned)
    return {
        "valid_for_traces_nt": len(errors) == 0 and area_ha > 0,
        "geometry_type": "Polygon",
        "area_ha": area_ha,
        "self_intersections": intersections,
        "repairs": list(dict.fromkeys(repairs)),
        "warnings": warnings,
        "errors": errors,
        "repaired_geometry": {"type": "Polygon", "coordinates": [cleaned]},
    }


def repair_geojson_document(doc: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    dtype = doc.get("type")
    if dtype == "FeatureCollection":
        raw_features = doc.get("features") or []
    elif dtype == "Feature":
        raw_features = [doc]
    else:
        raw_features = [{"type": "Feature", "properties": {}, "geometry": doc}]

    out_features: List[Dict[str, Any]] = []
    reports: List[Dict[str, Any]] = []
    for idx, feat in enumerate(raw_features, 1):
        props = dict(feat.get("properties") or {})
        decl_ha = float(props.get("AreaHa") or props.get("area_ha") or 0.0)
        res = repair_feature_geometry(feat.get("geometry") or {}, declared_area_ha=decl_ha)
        props.setdefault("ProductionPlace", f"PLOT-{idx:02d}")
        props["AreaHa"] = res["area_ha"]
        out_features.append({"type": "Feature", "properties": props, "geometry": res["repaired_geometry"]})
        reports.append({"plot_index": idx, "ref": props["ProductionPlace"], **{k: v for k, v in res.items() if k != "repaired_geometry"}})

    return {"type": "FeatureCollection", "features": out_features}, reports


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate & auto-repair EU TRACES NT GeoJSON files (EUDR 2023/1115).")
    ap.add_argument("input", help="Path to input .geojson / .json file")
    ap.add_argument("-o", "--output", help="Path to write repaired EU TRACES NT FeatureCollection")
    args = ap.parse_args()

    src = json.loads(pathlib.Path(args.input).read_text(encoding="utf-8"))
    repaired_fc, reports = repair_geojson_document(src)
    valid_cnt = sum(1 for r in reports if r["valid_for_traces_nt"])
    print(f"Audited {len(reports)} feature(s): {valid_cnt}/{len(reports)} EU TRACES NT schema-ready.")
    for r in reports:
        status = "PASS" if r["valid_for_traces_nt"] else "ERROR"
        print(f"  [{status}] {r['ref']} ({r['geometry_type']}, {r['area_ha']} ha) | repairs={r['repairs']} | errors={r['errors']}")
    if args.output:
        pathlib.Path(args.output).write_text(json.dumps(repaired_fc, indent=2), encoding="utf-8")
        print(f"Saved repaired FeatureCollection -> {args.output}")
    print("\nNeed live Sentinel-1 radar deforestation verification & 5-file EU DDS PDF dossier? -> https://terraeo.com/eudr")
    return 0 if valid_cnt == len(reports) else 1


if __name__ == "__main__":
    sys.exit(main())
