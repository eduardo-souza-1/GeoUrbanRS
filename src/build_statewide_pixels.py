"""Build municipal PNGs from the binary statewide GEE export, including split TIFFs.

Run: python -m src.build_statewide_pixels raster.tif [other-part.tif ...]
Use --codes to validate a subset before rendering all 497 municipalities.
"""

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import ExitStack
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from pyproj import CRS, Transformer
from rasterio.features import geometry_mask
from rasterio.merge import merge
from rasterio.windows import Window, bounds, from_bounds
from shapely import transform
from shapely.geometry import box
from shapely.ops import unary_union

from src.boundaries import OPERATIONAL, read_boundaries
from src.official_tables import ROOT

YEARS = range(1985, 2026)
PALETTE = [0, 0, 0, 120, 191, 87, 100, 66, 133, 224, 119, 43, 83, 137, 169, 199, 113, 176] + [0] * (
    768 - 18
)


def binary_classes(initial, current, territory):
    """Keep known nonurban zero separate from nodata 255."""
    if not np.isin(initial, [0, 1, 255]).all() or not np.isin(current, [0, 1, 255]).all():
        raise ValueError("Raster de exibição deve conter apenas 0, 1 ou 255")
    if not np.array_equal(initial == 255, current == 255):
        raise ValueError("A máscara varia entre anos; exportação fora do domínio comum")
    valid = territory & (initial != 255)
    result = np.zeros(initial.shape, dtype=np.uint8)
    result[territory & ~valid] = 5
    result[valid] = 1
    result[valid & (initial == 1) & (current == 1)] = 2
    result[valid & (initial == 0) & (current == 1)] = 3
    result[valid & (initial == 1) & (current == 0)] = 4
    return result


def validate_sources(sources):
    first = sources[0]
    crs = CRS(first.crs)
    operation = crs.coordinate_operation
    if (
        not crs.is_projected
        or operation.method_name != "Lambert Azimuthal Equal Area"
        or any(axis.unit_conversion_factor != 1 for axis in crs.axis_info)
    ):
        raise ValueError("O cálculo de área exige a projeção LAEA em metros")
    names = tuple(f"classification_{year}" for year in YEARS)
    for ds in sources:
        if ds.count != 41 or ds.descriptions != names:
            raise ValueError(f"Bandas anuais ausentes ou fora de ordem: {ds.name}")
        if ds.crs != first.crs or ds.nodata != 255 or ds.dtypes != ("uint8",) * 41:
            raise ValueError(f"CRS, nodata ou tipo incompatível: {ds.name}")
        if not np.allclose(ds.res, (30, 30)) or ds.transform.b or ds.transform.d:
            raise ValueError("Grade deve ser norte acima, com resolução de 30 metros")
        offsets = (
            (ds.transform.c - first.transform.c) / 30,
            (ds.transform.f - first.transform.f) / 30,
        )
        if not np.allclose(offsets, np.round(offsets), atol=1e-7, rtol=0):
            raise ValueError("Partes do raster não estão alinhadas")


def render_municipality(sources, geometry, props, output):
    relevant = [ds for ds in sources if box(*ds.bounds).intersects(geometry)]
    if not relevant or not unary_union([box(*ds.bounds) for ds in relevant]).buffer(0.01).covers(
        geometry
    ):
        raise ValueError(f"Faltam partes do raster para {props['NM_MUN']}")
    # Crop on the source grid: arbitrary polygon bounds would shift pixel centers.
    window = from_bounds(*geometry.bounds, transform=relevant[0].transform)
    col, row = np.floor([window.col_off, window.row_off]).astype(int)
    right, bottom = np.ceil([window.col_off + window.width, window.row_off + window.height]).astype(
        int
    )
    crop_bounds = bounds(Window(col, row, right - col, bottom - row), relevant[0].transform)
    initial, grid = merge(relevant, bounds=crop_bounds, indexes=[1], nodata=255)
    initial = initial[0]
    territory = geometry_mask([geometry], initial.shape, grid, invert=True)
    if not territory.any():
        raise ValueError("Município sem pixels na grade")
    out = output / props["CD_MUN"]
    out.mkdir(parents=True, exist_ok=True)
    counts = []
    # TIFFs can interleave annual bands. Read batches rather than decompressing
    # the same blocks 40 times; keep the batch below roughly 256 MiB.
    batch_size = max(1, min(40, (256 * 1024 * 1024) // initial.size))
    batch = None
    batch_start = 0
    for index, year in enumerate(YEARS, 1):
        if index == 1:
            current = initial
        else:
            if batch is None or index >= batch_start + len(batch):
                batch_start = index
                batch = merge(
                    relevant,
                    bounds=crop_bounds,
                    indexes=list(range(index, min(42, index + batch_size))),
                    nodata=255,
                )[0]
            current = batch[index - batch_start]
        classes = binary_classes(initial, current, territory)
        image = Image.fromarray(classes).convert("P")
        image.putpalette(PALETTE)
        image.save(out / f"{year}.png", transparency=0, optimize=True)
        counts.append(
            {
                "year": year,
                "urban_ha": float(np.count_nonzero((classes == 2) | (classes == 3)) * 0.09),
                "new_since_1985_ha": float(np.count_nonzero(classes == 3) * 0.09),
                "no_longer_urban_ha": float(np.count_nonzero(classes == 4) * 0.09),
            }
        )
    return {
        "municipality": props["NM_MUN"],
        "code": props["CD_MUN"],
        "directory": f"pixels/{props['CD_MUN']}",
        "resolution_m": 30,
        "territory_pixels": int(np.count_nonzero(territory)),
        "excluded_territory_pixels": int(np.count_nonzero(territory & (initial == 255))),
        "years": counts,
    }


def render_files(paths, geometry, props, output):
    # Each task owns its readers; GDAL dataset handles are not shared by threads.
    with ExitStack() as stack:
        sources = [stack.enter_context(rasterio.open(path)) for path in paths]
        return render_municipality(sources, geometry, props, output)


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rasters", nargs="+", type=Path)
    parser.add_argument("--codes", nargs="+", help="Códigos IBGE para validação parcial")
    parser.add_argument("--output", type=Path, default=ROOT / "explorer/pixels")
    parser.add_argument("--workers", type=int, default=3, choices=range(1, 5))
    args = parser.parse_args()
    rows, crs = read_boundaries()
    rows = [(p, g) for p, g in rows if p["CD_MUN"] not in OPERATIONAL]
    if args.codes:
        if set(args.codes) - {p["CD_MUN"] for p, _ in rows}:
            parser.error("Código municipal desconhecido")
        rows = [(p, g) for p, g in rows if p["CD_MUN"] in args.codes]
    catalog = {}
    with ExitStack() as stack:
        sources = [stack.enter_context(rasterio.open(path)) for path in args.rasters]
        validate_sources(sources)
        projection = Transformer.from_crs(crs, sources[0].crs, always_xy=True)
        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            futures = []
            for props, geometry in rows:
                geometry = transform(geometry, projection.transform, interleaved=False)
                paths = [ds.name for ds in sources if box(*ds.bounds).intersects(geometry)]
                futures.append(executor.submit(render_files, paths, geometry, props, args.output))
            for future in as_completed(futures):
                report = future.result()
                catalog[report["code"]] = report
                print(f"{len(catalog)}/{len(rows)} {report['municipality']}", flush=True)
    # Publish catalog only after every requested municipality has passed validation.
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "catalog.js").write_text(
        "const PIXEL_CATALOG=" + json.dumps(catalog, ensure_ascii=False) + ";\n",
        encoding="utf-8",
    )
    provenance = []
    for path in args.rasters:
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        provenance.append({"file": path.name, "sha256": digest})
    (args.output / "sources.json").write_text(
        json.dumps(
            {
                "sources": provenance,
                "municipalities": len(catalog),
                "complete_statewide": len(catalog) == 497,
                "method": "Pixel centers, 30 m, common 41-year domain; display only.",
            },
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    run()
