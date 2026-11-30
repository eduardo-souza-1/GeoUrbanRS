"""Render annual categorical pixels for POA, without satellite background."""

import hashlib
import json

import numpy as np
import rasterio
from PIL import Image
from pyproj import Transformer
from rasterio.features import geometry_mask
from shapely import transform

from src.boundaries import read_boundaries
from src.official_tables import ROOT


def classify(initial, current, valid):
    result = np.zeros(initial.shape, dtype=np.uint8)
    result[valid] = 1
    result[valid & (initial == 24) & (current == 24)] = 2
    result[valid & (initial != 24) & (current == 24)] = 3
    result[valid & (initial == 24) & (current != 24)] = 4
    return result


def run():
    path = ROOT / "data/raw/geourban_w001/GeoUrban_POA_bbox_annual_col11.tif"
    out = ROOT / "explorer/pixels/poa"
    out.mkdir(parents=True, exist_ok=True)
    _, geometry = next((p, g) for p, g in read_boundaries()[0] if p["CD_MUN"] == "4314902")
    with rasterio.open(path) as ds:
        if ds.descriptions != tuple(f"classification_{y}" for y in range(1985, 2026)):
            raise ValueError("Bandas anuais não identificadas")
        projection = Transformer.from_crs(4674, ds.crs, always_xy=True)
        geometry = transform(geometry, projection.transform, interleaved=False)
        territory = geometry_mask([geometry], ds.shape, ds.transform, invert=True)
        data = ds.read()
        valid = (
            territory & (ds.read_masks() > 0).all(axis=0) & ~np.isin(data, [0, 27, 255]).any(axis=0)
        )
        rr, cc = np.where(territory)
        crop = (slice(rr.min(), rr.max() + 1), slice(cc.min(), cc.max() + 1))
        palette = np.array(
            [
                [0, 0, 0, 0],
                [120, 191, 87, 255],
                [100, 66, 133, 255],
                [224, 119, 43, 255],
                [83, 137, 169, 255],
            ],
            dtype=np.uint8,
        )
        counts = []
        for i, year in enumerate(range(1985, 2026)):
            classes = classify(data[0], data[i], valid)
            rgba = palette[classes]
            rgba[territory & ~valid] = [199, 113, 176, 255]
            Image.fromarray(rgba[crop]).save(out / f"{year}.png", optimize=True)
            counts.append(
                {
                    "year": year,
                    "urban_ha": float(np.count_nonzero(valid & (data[i] == 24)) * 0.09),
                    "new_since_1985_ha": float(np.count_nonzero(classes == 3) * 0.09),
                    "no_longer_urban_ha": float(np.count_nonzero(classes == 4) * 0.09),
                }
            )
        report = {
            "municipality": "Porto Alegre",
            "code": "4314902",
            "resolution_m": 30,
            "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "excluded_territory_pixels": int(np.count_nonzero(territory & ~valid)),
            "years": counts,
            "method": "Pixel center IBGE clipping; common 41-year domain. Orange=nonurban1985 and urban selected year, not cumulative first entry.",
        }
    (out / "metadata.js").write_text(
        "const PIXELS=" + json.dumps(report, ensure_ascii=False) + ";", encoding="utf-8"
    )
    print(
        f"41 mapas anuais exportados; {report['excluded_territory_pixels']} pixels territoriais excluídos"
    )


if __name__ == "__main__":
    run()
