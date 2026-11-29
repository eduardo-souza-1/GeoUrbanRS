"""Build a local, dependency-free municipal explorer from audited exports."""

import csv
import json

from pyproj import Transformer
from shapely import transform

from src.boundaries import AREA_CRS, OPERATIONAL, read_boundaries
from src.official_tables import ROOT
from src.validate_statewide import load, number


def run():
    raw = ROOT / "data/raw/geourban_w001"
    records = load(raw / "GeoUrban_RS_series_v2.csv")
    origins = load(raw / "GeoUrban_RS_origins_v4.csv")
    with (raw / "legend_col11.csv").open(encoding="utf-8-sig") as stream:
        legend = {r["class_id"]: r["class_name_pt_br"] for r in csv.DictReader(stream)}
    boundaries, crs = read_boundaries()
    project = Transformer.from_crs(crs, AREA_CRS, always_xy=True)
    geographic = Transformer.from_crs(AREA_CRS, 4326, always_xy=True)
    geometries = [(p, transform(g, project.transform, interleaved=False)) for p, g in boundaries]
    minx = min(g.bounds[0] for _, g in geometries)
    maxy = max(g.bounds[3] for _, g in geometries)
    scale = (
        max(
            max(g.bounds[2] for _, g in geometries) - minx,
            maxy - min(g.bounds[1] for _, g in geometries),
        )
        / 700
    )
    items = []
    for props, geometry in geometries:
        code = props["CD_MUN"]
        if code in OPERATIONAL:
            continue
        row = records[code]
        simplified = geometry.simplify(150, preserve_topology=True)
        parts = simplified.geoms if simplified.geom_type == "MultiPolygon" else [simplified]
        path = ""
        for polygon in parts:
            for ring in [polygon.exterior, *polygon.interiors]:
                coords = [((x - minx) / scale, (maxy - y) / scale) for x, y in ring.coords]
                path += "M" + "L".join(f"{x:.2f},{y:.2f}" for x, y in coords) + "Z"
        items.append(
            {
                "code": code,
                "name": props["NM_MUN"],
                "region": props["NM_RGINT"],
                "urban": [number(row, f"urban_{year}") for year in range(1985, 2026)],
                "first": [None] + [number(row, f"first_{year}") for year in range(1986, 2026)],
                "valid_ha": number(row, "valid_area_ha"),
                "path": path,
                "bbox": list(transform(geometry, geographic.transform, interleaved=False).bounds),
                "origins": {
                    k.split("_")[1]: number(origins[code], k)
                    for k in origins[code]
                    if k.startswith("origin_")
                },
            }
        )
    out = ROOT / "explorer"
    out.mkdir(exist_ok=True)
    (out / "data.js").write_text(
        "const DATA="
        + json.dumps(items, ensure_ascii=False)
        + ";const LEGEND="
        + json.dumps(legend, ensure_ascii=False)
        + ";",
        encoding="utf-8",
    )
    print(
        f"Explorador: {len(items)} municípios, {len(set(r['region'] for r in items))} regiões; geometrias simplificadas apenas para exibição"
    )


if __name__ == "__main__":
    run()
