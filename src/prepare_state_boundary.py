"""Dissolve the verified IBGE mesh locally, preserving original coordinates."""

import hashlib
import json
import tempfile
import zipfile
from pathlib import Path

import shapefile
from shapely import get_num_coordinates
from shapely.ops import unary_union

from src.boundaries import read_boundaries
from src.official_tables import ROOT


def run():
    rows, crs = read_boundaries()
    union = unary_union([g for _, g in rows])
    if union.is_empty or not union.is_valid:
        raise ValueError("União estadual inválida")
    out = ROOT / "data/interim/geourban"
    out.mkdir(parents=True, exist_ok=True)
    archive = out / "RS_union_2024.zip"
    with tempfile.TemporaryDirectory(dir=out) as temporary:
        stem = Path(temporary) / "RS_union_2024"
        with shapefile.Writer(str(stem), shapeType=shapefile.POLYGON) as writer:
            writer.field("scope", "C", size=20)
            writer.shape(union.__geo_interface__)
            writer.record("RS_union")
        stem.with_suffix(".prj").write_text(crs.to_wkt(version="WKT1_ESRI"), encoding="utf-8")
        stem.with_suffix(".cpg").write_text("UTF-8", encoding="ascii")
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            for path in sorted(Path(temporary).iterdir()):
                z.write(path, path.name)
    report = {
        "features_in": len(rows),
        "features_out": 1,
        "vertices_in": int(sum(get_num_coordinates(g) for _, g in rows)),
        "vertices_out": int(get_num_coordinates(union)),
        "simplification": False,
        "source_crs": crs.to_string(),
        "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "bytes": archive.stat().st_size,
        "purpose": "Conferência independente com geometria dissolvida previamente, sem união no GEE",
    }
    (ROOT / "reports/geourban_w002/state_boundary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    run()
