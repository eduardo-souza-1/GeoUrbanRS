"""Produce descriptive outputs from audited municipal exports."""

import csv
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PatchCollection
from matplotlib.patches import Polygon
from pyproj import Transformer
from shapely import transform

from src.boundaries import AREA_CRS, OPERATIONAL, read_boundaries
from src.official_tables import AGRICULTURE, ROOT
from src.validate_statewide import load, number


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run():
    report = json.loads(
        (ROOT / "reports/geourban_w002/statewide_validation.json").read_text(encoding="utf-8")
    )
    if report["status"] != "internal_checks_passed":
        raise ValueError("Auditoria interna deve passar antes da análise")
    raw = ROOT / "data/raw/geourban_w001"
    series = load(raw / "GeoUrban_RS_series_v2.csv")
    origins = load(raw / "GeoUrban_RS_origins_v4.csv")
    out = ROOT / "reports/results"
    out.mkdir(exist_ok=True)
    maps = ROOT / "maps"
    maps.mkdir(exist_ok=True)
    municipalities = report["municipalities"]
    absolute = sorted(municipalities, key=lambda r: r["net_growth_ha"], reverse=True)
    relative = sorted(
        (r for r in municipalities if r["growth_percent"] is not None),
        key=lambda r: r["growth_percent"],
        reverse=True,
    )
    write_csv(out / "municipalities.csv", absolute)
    write_csv(out / "ranking_relative.csv", relative)
    annual = []
    for year in range(1985, 2026):
        row = {
            "year": year,
            "urban_area_ha": sum(number(r, f"urban_{year}") for r in series.values()),
        }
        for metric in ["entry", "exit", "first"]:
            row[f"{metric}_ha"] = (
                sum(number(r, f"{metric}_{year}") for r in series.values()) if year > 1985 else None
            )
        annual.append(row)
    write_csv(out / "state_series.csv", annual)
    with (raw / "legend_col11.csv").open(encoding="utf-8-sig") as stream:
        legend = {r["class_id"]: r["class_name_pt_br"] for r in csv.DictReader(stream)}
    origin_rows = []
    for key in origins[next(iter(origins))]:
        if key.startswith("origin_"):
            code = key.split("_")[1]
            origin_rows.append(
                {
                    "class_id": code,
                    "class_name": legend.get(code, code),
                    "area_ha": sum(number(r, key) for r in origins.values()),
                }
            )
    origin_rows.sort(key=lambda r: r["area_ha"], reverse=True)
    write_csv(out / "first_conversion_origins.csv", origin_rows)
    start, end = annual[0]["urban_area_ha"], annual[-1]["urban_area_ha"]
    peak = max(annual[1:], key=lambda r: r["first_ha"])
    summary = {
        "basis": "Soma municipal incluindo duas áreas operacionais; malha IBGE 2024 fixa",
        "urban_1985_ha": start,
        "urban_2025_ha": end,
        "net_growth_ha": end - start,
        "growth_percent": (end / start - 1) * 100,
        "first_conversion_ha": sum(r["area_ha"] for r in origin_rows),
        "agriculture_first_conversion_ha": sum(
            r["area_ha"] for r in origin_rows if int(r["class_id"]) in AGRICULTURE
        ),
        "pasture_first_conversion_ha": sum(
            r["area_ha"] for r in origin_rows if r["class_id"] == "15"
        ),
        "peak_first_conversion": peak,
        "top_absolute": absolute[:5],
        "top_relative": relative[:5],
        "limitations": "Classificação não é verdade perfeita; resultados descritivos; domínio comum de 41 anos; percentuais sensíveis à base inicial; conferência independente somente 1985, resíduo 0,49 ha.",
    }
    (out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(
        [r["year"] for r in annual],
        [r["urban_area_ha"] / 1000 for r in annual],
        color="#146c65",
        linewidth=2,
    )
    ax.set(
        title="RS: área classificada como urbana, 1985–2025", xlabel="Ano", ylabel="Mil hectares"
    )
    ax.grid(alpha=0.2)
    fig.text(
        0.1,
        0.01,
        "MapBiomas Coleção 11 • Soma municipal + áreas operacionais • Limites IBGE 2024",
        fontsize=8,
    )
    fig.savefig(out / "state_series.png", dpi=160, bbox_inches="tight")
    plt.close(fig)
    boundaries, crs = read_boundaries()
    project = Transformer.from_crs(crs, AREA_CRS, always_xy=True)
    lookup = {r["code"]: r for r in municipalities}
    patches, values = [], []
    for props, geometry in boundaries:
        if props["CD_MUN"] in OPERATIONAL:
            continue
        geometry = transform(geometry, project.transform, interleaved=False)
        for polygon in geometry.geoms if geometry.geom_type == "MultiPolygon" else [geometry]:
            patches.append(Polygon(list(polygon.exterior.coords)))
            values.append(lookup[props["CD_MUN"]]["net_growth_ha"])
    fig, ax = plt.subplots(figsize=(8, 8))
    collection = PatchCollection(patches, cmap="YlOrRd", linewidth=0.15, edgecolor="#666666")
    collection.set_array(values)
    ax.add_collection(collection)
    ax.autoscale_view()
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("RS: crescimento líquido urbano por município\n1985–2025")
    fig.colorbar(collection, ax=ax, shrink=0.65, label="Hectares; diferença entre 2025 e 1985")
    fig.text(
        0.1,
        0.02,
        "MapBiomas Coleção 11 • IBGE 2024 • Mapa municipal, não localização dos novos pixels",
        fontsize=8,
    )
    fig.savefig(maps / "municipal_net_growth.png", dpi=160, bbox_inches="tight")
    plt.close(fig)
    print(
        json.dumps(
            {k: v for k, v in summary.items() if k not in ["top_absolute", "top_relative"]},
            ensure_ascii=False,
        )
    )
    print("Top absoluto:", [(r["name"], round(r["net_growth_ha"], 2)) for r in absolute[:5]])
    print("Top relativo:", [(r["name"], round(r["growth_percent"], 2)) for r in relative[:5]])


if __name__ == "__main__":
    run()
