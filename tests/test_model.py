import numpy as np
import pandas as pd
import pytest

from deuda.model import (ASSUMPTIONS, COMBOS, JOINT_COMBOS, annual_gdp, combinations,
                         effective_fx_rate, end_period, ex_post_real_rate, factors,
                         joint_contribution, options_table, path, real_growth, required_pb,
                         requirement_table, sensitivity_grid, twelve_month_sum)


def obs(**kw):
    base = dict(d0=0.60, pb=0.01, w_fx=0.5, i_fx=0.04, growth=0.02, r_peso_ex_post=-0.05,
                capital_revenue_share=0.001)
    base.update(kw)
    return base


def test_required_pb_reaches_target_exactly():
    a = factors(5, 0.5, 0.04, 0.025, 0.03, 0.02, real_dep_year1=0.1)
    for target in (None, 0.5, 0.4):
        pb = required_pb(0.6, a, target)
        end = path(0.6, a, pb)[-1]
        assert end == pytest.approx(0.6 if target is None else target)


def test_stabilising_balance_closed_form():
    # constant a: pb = d0 * (a - 1)
    a = factors(5, 0.0, 0.0, 0.0, 0.05, 0.02)
    assert required_pb(0.6, a, None) == pytest.approx(0.6 * (1.05 / 1.02 - 1))


def test_rate_equal_to_growth_needs_no_surplus():
    a = factors(4, 0.0, 0.0, 0.0, 0.03, 0.03)
    assert required_pb(0.7, a, None) == pytest.approx(0.0, abs=1e-12)


def test_fx_debt_constant_real_exchange_rate():
    # with no real depreciation, FX debt costs (1+i)/(1+pi_us) in real terms
    a = factors(1, 1.0, 0.05, 0.05, 0.10, 0.0)
    assert a[0] == pytest.approx(1.0)


def test_real_depreciation_only_hits_year_one_and_fx_share():
    a = factors(3, 0.5, 0.0, 0.0, 0.0, 0.0, real_dep_year1=0.2)
    assert a[0] == pytest.approx(1.1)
    assert a[1] == pytest.approx(1.0)
    assert np.all(factors(3, 0.0, 0.0, 0.0, 0.0, 0.0, real_dep_year1=0.2) == 1.0)


def test_requirement_rises_with_rates_and_falls_with_growth():
    low = required_pb(0.6, factors(5, 0.5, 0.04, 0.025, 0.0, 0.02), 0.5)
    high = required_pb(0.6, factors(5, 0.5, 0.04, 0.025, 0.06, 0.02), 0.5)
    fast = required_pb(0.6, factors(5, 0.5, 0.04, 0.025, 0.06, 0.05), 0.5)
    assert low < high
    assert fast < high


def test_requirement_table_gap_and_rows():
    table = requirement_table(obs())
    assert len(table) == len(ASSUMPTIONS["scenarios"]) * len(ASSUMPTIONS["goals"])
    assert np.allclose(table.gap, table.required_pb - 0.01)
    stab = table[(table.scenario == "Central") & (table.goal == "Stabilise at today's ratio")]
    assert stab.growth.iloc[0] == 0.02  # "observed" growth is taken from the data


def test_options_and_combinations():
    lines = {"spending": {"Pensions": 0.06}, "taxes": {"VAT": 0.03}}
    opts, base = options_table(obs(), lines)
    by = opts.set_index("option").contribution
    assert by["Pensions: cut 10%"] == pytest.approx(0.006)
    assert by["VAT: raise revenue 10%"] == pytest.approx(0.003)
    assert (opts.contribution >= 0).all()  # every option helps
    assert opts.id.is_unique
    combos = combinations(opts, 0.01, {"X": {"cut:Pensions": 2}})
    assert combos.total.iloc[0] == pytest.approx(0.012)
    assert combos.gap_left.iloc[0] == pytest.approx(-0.002)
    assert "Pensions: cut 10%" in combos.parts.iloc[0]


def test_combos_use_option_ids_that_survive_size_changes():
    lines = {"spending": {k[4:]: 0.01 for c in COMBOS.values() for k in c if k.startswith("cut:")},
             "taxes": {k[4:]: 0.01 for c in COMBOS.values() for k in c if k.startswith("tax:")}}
    other = dict(ASSUMPTIONS, spending_cut_share=0.05, tax_rise_share=0.2)
    opts, _ = options_table(obs(), lines, other)
    combos = combinations(opts, 0.01)  # no KeyError although the labels changed
    assert len(combos) == len(COMBOS)


def test_joint_combination_is_solved_at_once():
    opts, _ = options_table(obs(), {"spending": {}, "taxes": {}})
    by = opts.set_index("id").contribution
    for name in JOINT_COMBOS:
        joint = joint_contribution(obs(), COMBOS[name])
        added = sum(by[o] for o in COMBOS[name])
        assert 0 < joint < added  # effects interact, so less than the sum
    single = joint_contribution(obs(), {"growth": 1})
    assert single == pytest.approx(by["growth"])
    with pytest.raises(ValueError):
        joint_contribution(obs(), {"cut:Pensions": 1})


def test_end_period():
    assert str(end_period("2026-10")) == "2031-10"
    assert str(end_period("2026-10", dict(ASSUMPTIONS, horizon_years=3))) == "2029-10"


def test_sensitivity_grid_matches_required_pb():
    grid = sensitivity_grid(obs(), [0.0, 0.02], [0.0, 0.03], 0.5)
    expected = required_pb(0.6, factors(5, 0.5, 0.04, ASSUMPTIONS["us_inflation"], 0.03, 0.02), 0.5)
    assert grid.loc[0.02, 0.03] == pytest.approx(expected)
    assert grid.loc[0.0, 0.03] > grid.loc[0.02, 0.03]  # more growth, less needed
    assert grid.loc[0.02, 0.03] > grid.loc[0.02, 0.0]  # higher rate, more needed


def test_annual_gdp_uses_last_four_quarters_and_cpi():
    q = pd.period_range("2025Q1", "2025Q4", freq="Q")
    gdp = pd.Series([100.0, 100.0, 100.0, 100.0], index=q)
    cpi = pd.Series(np.r_[np.ones(12), 2 * np.ones(3)],
                    index=pd.period_range("2025-01", "2026-03", freq="M"))
    value, m0, m1, factor = annual_gdp(gdp, cpi, "2025-12")
    assert value == pytest.approx(100.0) and str(m0) == "2025-01" and str(m1) == "2025-12"
    value, *_ = annual_gdp(gdp, cpi, "2026-03")
    assert value == pytest.approx(125.0)  # mean CPI of Apr 2025-Mar 2026 is 1.25
    with pytest.raises(ValueError):
        annual_gdp(gdp, cpi, "2026-04")  # CPI not yet published
    with pytest.raises(ValueError):
        annual_gdp(gdp, cpi, "2025-06")  # before the last GDP quarter


def test_real_growth():
    q = pd.period_range("2024Q1", "2025Q4", freq="Q")
    assert real_growth(pd.Series([1, 1, 1, 1, 1.1, 1.1, 1.1, 1.1], index=q)) == pytest.approx(0.1)


def test_twelve_month_sum_and_prefix():
    idx = pd.period_range("2025-01", "2025-12", freq="M")
    frame = pd.DataFrame({"capital_a": 1.0, "capital_b": 2.0, "x": 5.0}, index=idx)
    assert twelve_month_sum(frame, "capital_", "2025-12") == 36.0
    assert twelve_month_sum(frame, ["x"], "2025-12") == 60.0
    with pytest.raises(ValueError):
        twelve_month_sum(frame, ["x"], "2026-01")


def test_effective_fx_rate():
    idx = pd.period_range("2025-01", "2026-01", freq="M")
    debt = pd.DataFrame({"fx": 1000.0, "fx_interest_paid": 5.0}, index=idx)
    assert effective_fx_rate(debt) == pytest.approx(0.06)


def test_ex_post_real_rate():
    days = pd.date_range("2025-01-01", "2025-12-31", freq="D")
    rates = pd.Series(0.0, index=days)
    cpi = pd.Series([100.0] + [110.0] * 12, index=pd.period_range("2024-12", "2025-12", freq="M"))
    real, nominal, inflation = ex_post_real_rate(rates, cpi, "2025-12")
    assert nominal == pytest.approx(0.0)
    assert inflation == pytest.approx(0.10)
    assert real == pytest.approx(1 / 1.1 - 1)
