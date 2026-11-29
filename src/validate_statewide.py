"""Audit downloaded GEE tables before accepting statewide results."""

import csv
import hashlib
import json
import math
from pathlib import Path

from src.boundaries import OPERATIONAL, read_boundaries
from src.official_tables import ROOT


def load(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    keys = [row["CD_MUN"] for row in rows]
    expected = {p["CD_MUN"] for p, _ in read_boundaries()[0]}
    if len(keys) != len(set(keys)) or set(keys) != expected:
        raise ValueError("Chaves municipais ausentes ou duplicadas")
    return {row["CD_MUN"]: row for row in rows}


def number(row, key):
    value = float(row[key])
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"Valor invÃ¡lido: {key}")
    return value


def run(folder):
    series_path = folder / "GeoUrban_RS_series_v2.csv"
    origins_path = folder / "GeoUrban_RS_origins_v4.csv"
    series, origins = load(series_path), load(origins_path)
    temporal_errors, origin_errors = [], []
    municipalities = []
    totals = {year: 0.0 for year in range(1985, 2026)}
    for code, row in series.items():
        for year in totals:
            totals[year] += number(row, f"urban_{year}")
        first = 0.0
        for year in range(1986, 2026):
            gain, loss = number(row, f"entry_{year}"), number(row, f"exit_{year}")
            first_year = number(row, f"first_{year}")
            if first_year > gain + 0.01:
                raise ValueError("Primeira conversÃ£o excede entrada")
            first += first_year
            residual = number(row, f"urban_{year}") - number(row, f"urban_{year - 1}") - gain + loss
            temporal_errors.append(abs(residual))
        origin_total = sum(
            number(origins[code], k) for k in origins[code] if k.startswith("origin_")
        )
        origin_errors.append(abs(first - origin_total))
        start, end = number(row, "urban_1985"), number(row, "urban_2025")
        valid = number(row, "valid_area_ha")
        if max(number(row, f"urban_{year}") for year in totals) > valid + 0.01:
            raise ValueError("Urbano excede domÃ­nio vÃ¡lido")
        if code not in OPERATIONAL:
            municipalities.append(
                {
                    "code": code,
                    "name": row["NM_MUN"],
                    "urban_1985_ha": start,
                    "urban_2025_ha": end,
                    "net_growth_ha": end - start,
                    "growth_percent": (end / start - 1) * 100 if start else None,
                    "first_conversion_ha": first,
                }
            )
    report = {
        "features": len(series),
        "municipality_count": len(municipalities),
        "max_temporal_residual_ha": max(temporal_errors),
        "max_origin_residual_ha": max(origin_errors),
        "state_urban_series_ha": totals,
        "source_sha256": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in [series_path, origins_path]
        },
        "independent_state_reconciliation": "pending",
        "status": "internal_checks_passed"
        if max(temporal_errors + origin_errors) <= 0.01
        else "failed",
        "municipalities": municipalities,
    }
    check_path = folder / "GeoUrban_RS_check_by_year.csv"
    if check_path.exists():
        with check_path.open(encoding="utf-8-sig", newline="") as stream:
            checks = list(csv.DictReader(stream))
        if len(checks) != 41 or {int(r["year"]) for r in checks} != set(range(1985, 2026)):
            raise ValueError("Conferência independente exige 41 anos únicos")
        residuals = {}
        for row in checks:
            year = int(row["year"])
            keys = [f"urban_{year}"]
            if year > 1985:
                keys += [f"entry_{year}", f"exit_{year}", f"first_{year}"]
            for key in keys:
                residuals[key] = sum(number(r, key) for r in series.values()) - number(row, key)
        report["independent_residuals_ha"] = residuals
        report["independent_state_reconciliation"] = (
            "passed" if max(abs(v) for v in residuals.values()) <= 0.09 else "failed"
        )
        if report["independent_state_reconciliation"] == "failed":
            report["status"] = "failed"
    out = ROOT / "reports/geourban_w002/statewide_validation.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                k: v
                for k, v in report.items()
                if k not in ["municipalities", "state_urban_series_ha"]
            },
            ensure_ascii=False,
        )
    )
    print("RS 1985/2025:", totals[1985], totals[2025])
    if report["status"] == "failed":
        raise ValueError("ReconciliaÃ§Ã£o interna falhou")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    run(parser.parse_args().folder)
