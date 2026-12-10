import json
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from deuda import data as D

DATA = Path(__file__).resolve().parents[1] / "data"
has_data = pytest.mark.skipif(not (DATA / D.FILES["meta"]).exists(),
                              reason="run `python run.py --download` first")


def test_latest_debt_url_picks_newest():
    html = ('<a href="/sites/default/files/boletin_mensual_30_09_2026.xlsx">'
            '<a href="/sites/default/files/boletin_mensual_31_10_2026.xlsx">'
            '<a href="/sites/default/files/boletin_mensual_31_12_2025.xlsx">')
    assert D.latest_debt_url(html).endswith("boletin_mensual_31_10_2026.xlsx")
    assert D.latest_debt_url(html).startswith("https://www.argentina.gob.ar/")
    with pytest.raises(ValueError):
        D.latest_debt_url("<html>no links</html>")


def test_indec_candidates_cross_year():
    urls = D.indec_gdp_candidates(date(2027, 2, 3))
    assert urls[0].endswith("_02_27.xls")
    assert urls[2].endswith("_12_26.xls")


def test_month_columns_parse_both_formats():
    sheet = pd.DataFrame([[None, pd.Timestamp("2026-08-01"), "sep-26 (*)", "oct-26 (*)", "en %"]])
    cols = D._month_columns(sheet, 0)
    assert [str(p) for p in cols.values()] == ["2026-08", "2026-09", "2026-10"]


@has_data
def test_debt_file_is_consistent():
    debt = D.load_debt(DATA)
    last = debt.iloc[-1]
    assert debt.index.is_monotonic_increasing
    assert 0.3 < last["fx"] / last["performing"] < 0.7
    assert last["gross_debt"] >= last["performing"]  # gross adds deferred and holdout debt
    assert (debt["fx_interest_paid"] >= 0).all()


@has_data
def test_other_files_load():
    gdp = D.load_gdp(DATA)
    assert (gdp["nominal"] > 0).all() and len(gdp) >= 8
    cpi = D.load_cpi(DATA)
    assert cpi.index.is_monotonic_increasing and cpi.iloc[-1] > cpi.iloc[0]
    imig = D.load_imig(DATA)
    assert "resultado_primario" in imig.columns
    bcra = D.load_bcra(DATA)
    assert {"fx_a3500", "deposit_rate_30d"} <= set(bcra.columns)


# ---------------------------------------------------------------- offline fixtures
# tests/fixtures holds trimmed copies of the real files (see make_fixtures.py), so the parsers
# are tested in a fresh clone without data/.
FIX = Path(__file__).resolve().parent / "fixtures"


def test_load_debt_fixture():
    debt = D.load_debt(FIX)
    assert str(debt.index.max()) == "2026-10" and len(debt) == 16
    last = debt.iloc[-1]
    assert last["gross_debt"] == pytest.approx(489634.2)
    assert last["peso_cer"] == pytest.approx(132705.3)
    assert last["fx"] / last["performing"] == pytest.approx(0.50365, abs=1e-5)
    assert debt["fx_interest_paid"].iloc[-12:].sum() == pytest.approx(9228.0)


def test_check_debt_rejects_gaps_and_bad_rows():
    debt = D.load_debt(FIX)
    with pytest.raises(ValueError, match="missing"):
        D.check_debt(debt.drop(debt.index[5]))
    bad = debt.copy()
    bad.loc[bad.index[-1], "performing"] = 2 * bad["gross_debt"].iloc[-1]
    with pytest.raises(ValueError, match="above gross"):
        D.check_debt(bad)


def test_quarters_fixture():
    gdp = D.load_gdp(FIX)
    assert str(gdp.index[0]) == "2004Q1" and str(gdp.index[-1]) == "2026Q2"
    assert gdp.index.is_monotonic_increasing and (gdp > 0).all().all()
    blank = pd.DataFrame([["x", None], ["Producto Interno Bruto", 1.0]])
    with pytest.raises(ValueError, match="quarter header"):
        D._quarters(blank)


def test_load_cpi_fixture():
    cpi = D.load_cpi(FIX)
    assert str(cpi.index[0]) == "2025-01" and str(cpi.index[-1]) == "2026-10"
    assert cpi.index.is_unique and cpi.is_monotonic_increasing


def test_imig_fixture_adds_up_and_check_fails_when_broken():
    imig = D.load_imig(FIX)
    assert str(imig.index.max()) == "2026-10"
    broken = imig.copy()
    broken["salarios"] += 1000.0
    with pytest.raises(ValueError, match="do not add up"):
        D.check_imig(broken)


def _bcra_pages(values, page_size):
    """Fake BCRA v4 responses: same JSON shape as the API, pages of `page_size` rows."""
    def fake_get(url):
        offset = int(url.split("offset=")[1])
        page = values[offset:offset + page_size]
        if not page:
            return json.dumps({"metadata": {"resultset": {"count": len(values)}}, "results": []})
        return json.dumps({"metadata": {"resultset": {"count": len(values)}},
                           "results": [{"idVariable": 5, "detalle": page}]})
    return fake_get


def test_fetch_bcra_pagination_and_empty(monkeypatch):
    bcra = D.load_bcra(FIX)["fx_a3500"].dropna().iloc[:5]
    values = [{"fecha": d.strftime("%Y-%m-%d"), "valor": v} for d, v in bcra.items()][::-1]
    monkeypatch.setattr(D, "_get", _bcra_pages(values, page_size=2))
    out = D._fetch_bcra(5, "2026-12-10")
    assert len(out) == 5 and out.index.is_monotonic_increasing
    assert out.iloc[0] == pytest.approx(bcra.iloc[0])
    monkeypatch.setattr(D, "_get", _bcra_pages([], page_size=2))
    with pytest.raises(ValueError, match="no data"):
        D._fetch_bcra(5, "2026-12-10")


def test_checksums_cover_every_data_file():
    sums = D.checksums(FIX)
    assert set(sums) == set(D.FILES) - {"meta"}
    assert all(len(v) == 64 for v in sums.values())
