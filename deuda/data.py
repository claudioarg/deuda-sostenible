"""Download and read the official files behind the debt arithmetic.

Sources (all public, downloaded by the code):
- Secretaria de Finanzas, monthly gross debt bulletin of the Central Administration (xlsx).
- Secretaria de Hacienda, IMIG monthly fiscal accounts of the national public sector (csv,
  via datos.gob.ar).
- INDEC, quarterly national accounts at current and constant prices (xls).
- INDEC, national CPI (csv).
- BCRA API v4: wholesale official exchange rate (Com. A 3500, id 5) and the 30-day fixed-term
  deposit rate (id 12).
"""
import hashlib
import json
import re
import urllib.request
from datetime import date
from pathlib import Path

import pandas as pd

UA = {"User-Agent": "Mozilla/5.0 (deuda-sostenible)"}
FINANZAS_PAGE = "https://www.argentina.gob.ar/economia/finanzas/datos-mensuales-de-la-deuda/datos"
FINANZAS_HOST = "https://www.argentina.gob.ar"
IMIG_URL = ("https://infra.datos.gob.ar/catalog/sspm/dataset/452/distribution/452.3/"
            "download/imig-mensual.csv")
INDEC_GDP_URL = "https://www.indec.gob.ar/ftp/cuadros/economia/sh_oferta_demanda_{mm}_{yy}.xls"
CPI_URL = "https://www.indec.gob.ar/ftp/cuadros/economia/serie_ipc_divisiones.csv"
BCRA_URL = ("https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/{id}"
            "?desde={start}&hasta={end}&limit=3000&offset={offset}")
BCRA_SERIES = {5: "fx_a3500", 12: "deposit_rate_30d"}
BCRA_START = "2024-01-01"

FILES = {
    "debt": "boletin_deuda.xlsx",
    "imig": "imig_mensual.csv",
    "gdp": "indec_oferta_demanda.xls",
    "cpi": "indec_ipc.csv",
    "bcra": "bcra_daily.csv",
    "meta": "download_meta.json",
}
OLE_MAGIC = b"\xd0\xcf\x11\xe0"  # first bytes of a real .xls file


def _get(url):
    request = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def latest_debt_url(html):
    """Return the absolute URL of the newest monthly bulletin linked on the Finanzas page."""
    links = re.findall(r'href="([^"]*boletin_mensual_(\d{2})_(\d{2})_(\d{4})\.xlsx)"', html)
    if not links:
        raise ValueError("no boletin_mensual_*.xlsx link found on the Finanzas page")
    href = max(links, key=lambda x: (x[3], x[2], x[1]))[0]
    return href if href.startswith("http") else FINANZAS_HOST + href


def indec_gdp_candidates(today):
    """INDEC names the file by publication month (MM_YY). Try the newest months first."""
    out = []
    y, m = today.year, today.month
    for _ in range(9):
        out.append(INDEC_GDP_URL.format(mm=f"{m:02d}", yy=f"{y % 100:02d}"))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return out


def _fetch_bcra(variable_id, end):
    rows, offset = [], 0
    while True:
        url = BCRA_URL.format(id=variable_id, start=BCRA_START, end=end, offset=offset)
        payload = json.loads(_get(url))
        page = payload["results"][0]["detalle"] if payload["results"] else []
        rows += page
        offset += len(page)
        if not page or offset >= payload["metadata"]["resultset"]["count"]:
            break
    if not rows:
        raise ValueError(f"BCRA series {variable_id} returned no data")
    return pd.Series({pd.Timestamp(r["fecha"]): r["valor"] for r in rows}, dtype=float).sort_index()


def download(folder, today=None):
    today = today or date.today()
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    meta = {"downloaded_on": today.isoformat()}

    debt_url = latest_debt_url(_get(FINANZAS_PAGE).decode("utf-8", "replace"))
    (folder / FILES["debt"]).write_bytes(_get(debt_url))
    meta["debt_url"] = debt_url

    (folder / FILES["imig"]).write_bytes(_get(IMIG_URL))
    meta["imig_url"] = IMIG_URL

    for url in indec_gdp_candidates(today):
        try:
            content = _get(url)
        except OSError:
            continue
        if content[:4] == OLE_MAGIC:  # INDEC answers missing files with an HTML page
            (folder / FILES["gdp"]).write_bytes(content)
            meta["gdp_url"] = url
            break
    else:
        raise ValueError("no INDEC national accounts file found in the last nine months")

    (folder / FILES["cpi"]).write_bytes(_get(CPI_URL))
    meta["cpi_url"] = CPI_URL

    bcra = pd.DataFrame({name: _fetch_bcra(i, today.isoformat()) for i, name in BCRA_SERIES.items()})
    bcra.index.name = "date"
    bcra.to_csv(folder / FILES["bcra"])
    meta["bcra_url"] = BCRA_URL.split("{id}")[0]
    meta["sha256"] = checksums(folder)
    (folder / FILES["meta"]).write_text(json.dumps(meta, indent=2))


def checksums(folder):
    """SHA-256 of each data file, to tell which vintage a set of results comes from."""
    return {name: hashlib.sha256((Path(folder) / f).read_bytes()).hexdigest()
            for name, f in FILES.items() if name != "meta"}


# ---------------------------------------------------------------- readers

def _row(sheet, label, start=0):
    """Find the first row at or after `start` whose first three cells contain `label`."""
    for i in range(start, len(sheet)):
        texts = [str(v) for v in sheet.iloc[i, :3] if isinstance(v, str)]
        if any(label in t for t in texts):
            return i
    raise KeyError(label)


def _header_above(sheet, row):
    """Closest row above `row` that holds a month header."""
    for i in range(row - 1, -1, -1):
        if len(_month_columns(sheet, i)) > 12:
            return i
    raise KeyError(f"no month header above row {row}")


def _month_columns(sheet, header_row):
    """Map column -> month for the date header of a Finanzas sheet ('oct-26 (*)' or datetime)."""
    months = {}
    spanish = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7, "ago": 8,
               "sep": 9, "oct": 10, "nov": 11, "dic": 12}
    for col, v in sheet.iloc[header_row].items():
        if isinstance(v, (pd.Timestamp, date)) or hasattr(v, "year"):
            months[col] = pd.Period(pd.Timestamp(v), "M")
        elif isinstance(v, str):
            m = re.match(r"([a-z]{3})-(\d{2})", v.strip().lower())
            if m and m.group(1) in spanish:
                months[col] = pd.Period(year=2000 + int(m.group(2)), month=spanish[m.group(1)],
                                        freq="M")
    return months


def _first_header(sheet):
    for i in range(len(sheet)):
        if len(_month_columns(sheet, i)) > 12:
            return i
    raise KeyError("no month header")


def _series(sheet, label, start=None):
    row = _row(sheet, label, _first_header(sheet) if start is None else start)
    cols = _month_columns(sheet, _header_above(sheet, row))
    out = pd.Series({p: float(sheet.iloc[row, c]) for c, p in cols.items()}).sort_index()
    if out.isna().any():
        raise ValueError(f"'{label}': empty cells for {list(out.index[out.isna()].astype(str))}")
    return out


def load_debt(folder):
    """Monthly gross debt of the Central Administration, USD m, by currency, plus FX interest
    paid. Sheets A.2 (total), A.3 (performing debt by currency) and A.5 (payments)."""
    path = Path(folder) / FILES["debt"]
    a2 = pd.read_excel(path, sheet_name="A.2", header=None, engine="calamine")
    a3 = pd.read_excel(path, sheet_name="A.3", header=None, engine="calamine")
    a5 = pd.read_excel(path, sheet_name="A.5", header=None, engine="calamine")
    by_currency = _row(a3, "POR MONEDA", _row(a3, "DEUDA BRUTA EN SITUACI") + 1)
    out = pd.DataFrame({
        "gross_debt": _series(a2, "DEUDA BRUTA"),
        "performing": _series(a3, "DEUDA BRUTA EN SITUACI"),
        "peso_non_cer": _series(a3, "Pesos no ajustable", by_currency),
        "peso_cer": _series(a3, "Pesos ajustable", by_currency),
        "fx_interest_paid": _series(a5, "INTERES", _row(a5, "MONEDA EXTRANJERA")),
    })
    out["fx"] = out["performing"] - out["peso_non_cer"] - out["peso_cer"]
    check_debt(out)
    return out


def check_debt(debt):
    """Raise if the parsed debt frame is not plausible (a sign that the bulletin layout changed)."""
    expected = pd.period_range(debt.index.min(), debt.index.max(), freq="M")
    if len(debt) != len(expected) or not (debt.index == expected).all():
        raise ValueError("debt series has missing or repeated months")
    if (debt[["gross_debt", "performing", "peso_non_cer", "peso_cer", "fx"]] <= 0).any().any():
        raise ValueError("debt series has non-positive stocks: check the rows read from A.2/A.3")
    if (debt["performing"] > debt["gross_debt"] * 1.0001).any():
        raise ValueError("performing debt above gross debt: check the rows read from A.2/A.3")
    if (debt["fx_interest_paid"] < 0).any():
        raise ValueError("negative FX interest payments: check the row read from A.5")


def load_imig(folder):
    table = pd.read_csv(Path(folder) / FILES["imig"], parse_dates=["indice_tiempo"],
                        index_col="indice_tiempo")
    table.index = table.index.to_period("M")
    check_imig(table)
    return table


def check_imig(table, tolerance=1.0):
    """Revenue minus primary spending must equal IMIG's primary balance (millions of pesos)."""
    cols = list(table.columns)
    revenue = table[cols[:cols.index("jubilaciones_pensiones_contributivas")]].sum(axis=1)
    spending = table[cols[cols.index("jubilaciones_pensiones_contributivas"):
                          cols.index("resultado_primario")]].sum(axis=1)
    error = (revenue - spending - table["resultado_primario"]).abs().max()
    if error > tolerance:
        raise ValueError(f"IMIG lines do not add up to the primary balance (max error {error:,.0f})")


def load_gdp(folder):
    """Quarterly GDP: nominal (millions of pesos, annualised quarterly level) and real y/y %."""
    path = Path(folder) / FILES["gdp"]
    nominal = pd.read_excel(path, sheet_name="cuadro 8", header=None, engine="calamine")
    real = pd.read_excel(path, sheet_name="cuadro 1", header=None, engine="calamine")
    return pd.DataFrame({"nominal": _quarters(nominal), "real": _quarters(real)})


def _quarters(sheet):
    header = next((i for i in range(min(len(sheet), 15)) if any(
        isinstance(v, str) and "trimestre" in v for v in sheet.iloc[i])), None)
    if header is None or header == 0:
        raise ValueError("no quarter header ('... trimestre') in the first rows")
    years, quarters = sheet.iloc[header - 1], sheet.iloc[header]
    gdp_row = _row(sheet, "Producto Interno Bruto")
    out, year = {}, None
    for col in sheet.columns:
        y = years[col]
        if isinstance(y, (int, float)) and not pd.isna(y):
            year = int(y)
        elif isinstance(y, str) and re.match(r"\d{4}", y.strip()):
            year = int(y.strip()[:4])
        q = quarters[col]
        if year and isinstance(q, str) and "trimestre" in q:
            value = sheet.iloc[gdp_row, col]
            if not pd.isna(value):
                out[pd.Period(year=year, quarter=int(q.strip()[0]), freq="Q")] = float(value)
    if not out:
        raise ValueError("no GDP quarters found: check the year/quarter header rows")
    return pd.Series(out).sort_index()


def load_cpi(folder):
    table = pd.read_csv(Path(folder) / FILES["cpi"], sep=";", encoding="latin-1", decimal=",")
    table = table[(table["Codigo"].astype(str) == "0") & (table["Region"] == "Nacional")]
    index = pd.PeriodIndex([pd.Period(f"{p // 100}-{p % 100:02d}", "M") for p in table["Periodo"]])
    return pd.Series(table["Indice_IPC"].astype(float).values, index=index).sort_index()


def load_bcra(folder):
    return pd.read_csv(Path(folder) / FILES["bcra"], parse_dates=["date"], index_col="date")


def load_meta(folder):
    return json.loads((Path(folder) / FILES["meta"]).read_text())
