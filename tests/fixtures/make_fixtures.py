"""Rebuild the small offline fixtures in this folder from a full download in data/.

Usage (from the project folder): python tests/fixtures/make_fixtures.py
The fixtures are trimmed copies of the real files of 2026-12-10, not invented numbers.
"""
import json
import shutil
from pathlib import Path

import pandas as pd

from deuda import data as D

ROOT = Path(__file__).resolve().parents[2]
SRC, OUT = ROOT / "data", Path(__file__).resolve().parent
KEEP_MONTHS = 16


def trim_finanzas(sheet, last_row):
    months = D._month_columns(sheet, D._first_header(sheet))
    labels = [c for c in sheet.columns[:3] if c not in months]
    keep = labels + sorted(months)[-KEEP_MONTHS:]
    return sheet.iloc[:last_row + 1, keep]


def main():
    debt = SRC / D.FILES["debt"]
    with pd.ExcelWriter(OUT / D.FILES["debt"]) as writer:
        for name, last_row in {"A.2": 15, "A.3": 56, "A.5": 23}.items():
            sheet = pd.read_excel(debt, sheet_name=name, header=None, engine="calamine")
            trim_finanzas(sheet, last_row).to_excel(writer, sheet_name=name, header=False, index=False)
    # Saved as .xlsx bytes under the .xls name the reader expects (calamine reads either).
    with pd.ExcelWriter(OUT / "gdp.xlsx") as writer:
        for name in ("cuadro 1", "cuadro 8"):
            sheet = pd.read_excel(SRC / D.FILES["gdp"], sheet_name=name, header=None, engine="calamine")
            sheet.iloc[:7].to_excel(writer, sheet_name=name, header=False, index=False)
    shutil.move(OUT / "gdp.xlsx", OUT / D.FILES["gdp"])

    imig = pd.read_csv(SRC / D.FILES["imig"])
    imig[imig.indice_tiempo >= "2025-01-01"].to_csv(OUT / D.FILES["imig"], index=False)
    cpi = pd.read_csv(SRC / D.FILES["cpi"], sep=";", encoding="latin-1", dtype=str)
    cpi[(cpi.Codigo == "0") & (cpi.Periodo >= "202501")].to_csv(
        OUT / D.FILES["cpi"], sep=";", encoding="latin-1", index=False)
    bcra = pd.read_csv(SRC / D.FILES["bcra"])
    bcra[bcra.date >= "2025-06-01"].to_csv(OUT / D.FILES["bcra"], index=False)
    meta = json.loads((SRC / D.FILES["meta"]).read_text())
    meta.pop("sha256", None)
    (OUT / D.FILES["meta"]).write_text(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
