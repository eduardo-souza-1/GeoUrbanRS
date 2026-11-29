"""Compare center-pixel and exact polygon-overlap weighting on the same grid."""

import json

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.features import rasterize
from shapely import transform
from shapely.geometry import Polygon

from src.boundaries import read_boundaries
from src.official_tables import ROOT


def run():
    _, polygon = next((p, g) for p, g in read_boundaries()[0] if p["CD_MUN"] == "4314902")
    path = ROOT / "data/raw/geourban_w001/GeoUrban_POA_bbox_annual_col11.tif"
    with rasterio.open(path) as ds:
        projection = Transformer.from_crs(4674, ds.crs, always_xy=True)
        polygon = transform(polygon, projection.transform, interleaved=False)
        weights = rasterize([(polygon, 1)], out_shape=ds.shape, transform=ds.transform).astype(
            float
        )
        boundary = rasterize(
            [(polygon.boundary, 1)], out_shape=ds.shape, transform=ds.transform, all_touched=True
        )
        for row, col in zip(*np.where(boundary)):
            cell = Polygon(
                [
                    ds.transform * (col, row),
                    ds.transform * (col + 1, row),
                    ds.transform * (col + 1, row + 1),
                    ds.transform * (col, row + 1),
                ]
            )
            weights[row, col] = polygon.intersection(cell).area / cell.area
        data = ds.read()
        valid = (ds.read_masks() > 0).all(axis=0) & ~np.isin(data, [0, 27, 255]).any(axis=0)
        weights *= valid
        result = {
            f"urban_{year}": float(weights[data[i] == 24].sum() * 0.09)
            for i, year in [(0, 1985), (40, 2025)]
        }
    report = json.loads(
        (ROOT / "reports/geourban_w002/statewide_validation.json").read_text(encoding="utf-8")
    )
    gee = next(r for r in report["municipalities"] if r["code"] == "4314902")
    result["gee_1985"] = gee["urban_1985_ha"]
    result["gee_2025"] = gee["urban_2025_ha"]
    result["method"] = "Interseção geométrica exata de pixels de borda; domínio anual comum"
    (ROOT / "reports/geourban_w002/poa_edge_check.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    print(result)


if __name__ == "__main__":
    run()
