"""Debt-to-GDP arithmetic: what primary balance keeps Argentina's gross debt stable or falling.

Everything is in ratios to GDP and real terms. One year of debt dynamics:

    d[t+1] = a[t] * d[t] - pb
    a[t]   = R[t] / (1 + g)
    R[t]   = w_fx * (1 + i_fx) / (1 + pi_us) * (1 + q[t]) + (1 - w_fx) * (1 + r_peso)

d = debt / GDP, pb = primary balance / GDP (positive = surplus), g = real GDP growth,
w_fx = share of debt in foreign currency, i_fx = nominal interest rate on that debt,
pi_us = US inflation, q = real depreciation of the peso in that year (positive = weaker peso),
r_peso = real interest rate on peso debt (CER-linked and nominal alike).
With a constant real exchange rate, foreign-currency debt costs (1 + i_fx) / (1 + pi_us) in real
pesos; a real depreciation raises its peso value one for one.

This is a requirement calculation, not a forecast. All assumptions live in ASSUMPTIONS.
"""
import numpy as np
import pandas as pd

ASSUMPTIONS = {
    # Goals: debt/GDP at the end of `horizon_years` full years after the starting point.
    # None means "keep today's ratio".
    "horizon_years": 5,  # from the month of the latest debt figure (e.g. October 2026 to October 2031)
    "goals": {"Stabilise at today's ratio": None, "50% of GDP": 0.50, "40% of GDP": 0.40},
    "us_inflation": 0.025,  # assumption, a little above the Fed's 2% goal
    # Scenarios. "observed" means: take the value measured from the data (see run.py output).
    "scenarios": {
        "Benign": {"growth": 0.04, "peso_real_rate": 0.00, "fx_rate_add": 0.00,
                   "real_depreciation_year1": 0.00},
        "Central": {"growth": "observed", "peso_real_rate": 0.03, "fx_rate_add": 0.00,
                    "real_depreciation_year1": 0.00},
        "Tight": {"growth": 0.00, "peso_real_rate": 0.06, "fx_rate_add": 0.03,
                  "real_depreciation_year1": 0.10},
    },
    # Part 2: the goal and scenario whose gap the options are measured against.
    "part2_goal": "50% of GDP",
    "part2_scenario": "Central",
    # Option sizes used in part 2 (all explicit, none estimated from behaviour).
    "spending_cut_share": 0.10,  # a 10% real cut in one spending line
    "tax_rise_share": 0.10,  # 10% more real revenue from one tax
    "growth_add": 0.01,  # one extra point of real growth every year
    "rate_cut": 0.01,  # one point lower real rate on peso debt, or nominal rate on FX debt
    "real_appreciation": 0.10,  # a one-off 10% real appreciation of the peso in year 1
    # IMIG lines left out of the "recurring" primary balance used as today's balance: capital
    # revenue (asset sales, e.g. the dam sale of January 2026) and property income other than
    # the FGS's (part of it is income from other public bodies).
    "non_recurring_lines": ["ingresos_capital", "resto_rentas_propiedad"],
}

# Combinations for part 2: option id (see options_table) -> how many times the sized option is
# applied. Nothing is scaled to make them close; the gap left is shown.
COMBOS = {
    "A. Mostly spending": {
        "cut:Contributory pensions": 1,
        "cut:Wages": 2,
        "cut:Energy subsidies": 3,
        "cut:Transport subsidies": 3,
        "cut:Other operating spending": 3,
        "cut:Capital spending": 3,
        "cut:Other social programmes": 1,
    },
    "B. Mostly revenue": {
        "tax:VAT": 1,
        "tax:Social security contributions": 1,
        "tax:Income tax (Ganancias)": 2,
        "tax:Tax on bank transactions": 1,
        "tax:Export duties": 2,
        "tax:Import duties": 2,
    },
    "C. Growth, rates and the exchange rate": {
        "growth": 1,
        "peso_rate": 1,
        "fx_rate": 1,
        "appreciation": 1,
    },
}
# Combinations that act only through debt dynamics are also solved jointly (not added up).
JOINT_COMBOS = ["C. Growth, rates and the exchange rate"]

SPENDING_LINES = {
    "Contributory pensions": ["jubilaciones_pensiones_contributivas"],
    "Non-contributory pensions": ["pensiones_no_contributivas"],
    "Family allowances and AUH": ["asignacion_familiares_hijo"],
    "PAMI (INSSJP) benefits": ["prestaciones_inssjp"],
    "Other social programmes": ["otros_programas"],
    "Energy subsidies": ["energia"],
    "Transport subsidies": ["transporte"],
    "Wages": ["salarios"],
    "Other operating spending": ["otros_gastos_funcionamiento"],
    "Current transfers to provinces": [
        "transferencias_corrientes_provincias_educacion",
        "transferencias_corrientes_provincias_seguridad_social",
        "transferencias_corrientes_provincias_desarrollo_social",
        "transferencias_corrientes_provincias_salud",
        "transferencias_corrientes_provincias_otras"],
    "Universities": ["otros_corrientes_transferencias_universidades"],
    "Capital spending": "capital_",
}
# Left out because IMIG reports them as zero in the last 12 months: public enterprises'
# operating deficits (otros_corrientes_deficit_operativo_empresas_publicas) and fuel taxes
# (combustibles, now inside resto_tributarios).
TAX_LINES = {
    "VAT": ["iva_neto_reintegros"],
    "Income tax (Ganancias)": ["ganancias"],
    "Social security contributions": ["aportes_contribuciones_seguridad_social"],
    "Tax on bank transactions": ["debitos_creditos"],
    "Export duties": ["derechos_exportacion"],
    "Import duties": ["derechos_importacion"],
    "Wealth tax (Bienes Personales)": ["bienes_personales"],
}


# ---------------------------------------------------------------- data to inputs

def annual_gdp(gdp_nominal, cpi, end_month):
    """Nominal GDP (millions of pesos) for the 12 months to `end_month`.

    INDEC quarterly levels are annualised, so the mean of the last four quarters is the GDP of
    that year. It is moved to the prices of the 12 months to `end_month` with the CPI.
    Returns (gdp, window_start, window_end, price_factor)."""
    last4 = gdp_nominal.iloc[-4:]
    if len(last4) < 4:
        raise ValueError("need four quarters of nominal GDP")
    q_start, q_end = last4.index[0], last4.index[-1]
    m0 = pd.Period(q_start.start_time, "M")
    m1 = pd.Period(q_end.end_time, "M")
    end = pd.Period(end_month, "M")
    if end < m1:
        raise ValueError("end_month is before the last GDP quarter")
    if cpi.index.max() < end:
        raise ValueError(f"CPI ends {cpi.index.max()}, before {end}")
    factor = cpi[end - 11:end].mean() / cpi[m0:m1].mean()
    return last4.mean() * factor, m0, m1, factor


def real_growth(gdp_real):
    """Real growth of the last four quarters over the four before."""
    return gdp_real.iloc[-4:].sum() / gdp_real.iloc[-8:-4].sum() - 1


def twelve_month_sum(frame, columns, end_month):
    end = pd.Period(end_month, "M")
    window = frame.loc[end - 11:end]
    if len(window) != 12:
        raise ValueError(f"need 12 months of IMIG data to {end}, got {len(window)}")
    if isinstance(columns, str):  # a prefix
        columns = [c for c in frame.columns if c.startswith(columns)]
    return float(window[columns].sum().sum())


def effective_fx_rate(debt):
    """FX interest paid over the last 12 months / average FX debt in the 12 months before."""
    paid = debt["fx_interest_paid"].iloc[-12:].sum()
    stock = debt["fx"].iloc[-13:-1].mean()
    return paid / stock


def ex_post_real_rate(deposit_rate_pct, cpi, end_month):
    """Real return of rolling 30-day fixed-term deposits over the 12 months to `end_month`.

    Uses the average annual nominal rate (TNA, %), compounded monthly, against CPI inflation."""
    end = pd.Period(end_month, "M")
    window = deposit_rate_pct[(deposit_rate_pct.index > (end - 12).end_time) &
                              (deposit_rate_pct.index <= end.end_time)].dropna()
    nominal = (1 + window.mean() / 100 * 30 / 365) ** (365 / 30) - 1
    inflation = cpi[end] / cpi[end - 12] - 1
    return (1 + nominal) / (1 + inflation) - 1, nominal, inflation


# ---------------------------------------------------------------- dynamics

def factors(years, w_fx, i_fx, us_inflation, r_peso, growth, real_dep_year1=0.0):
    """Gross real factor a[t] for each year."""
    out = []
    for t in range(years):
        q = real_dep_year1 if t == 0 else 0.0
        R = w_fx * (1 + i_fx) / (1 + us_inflation) * (1 + q) + (1 - w_fx) * (1 + r_peso)
        out.append(R / (1 + growth))
    return np.array(out)


def path(d0, a, pb):
    """Debt ratio at the end of each year for a constant primary balance pb."""
    d = [d0]
    for factor in a:
        d.append(factor * d[-1] - pb)
    return np.array(d)


def required_pb(d0, a, target):
    """Constant primary balance (share of GDP) that brings d0 to `target` after len(a) years.

    d_N = d0 * prod(a) - pb * sum_t prod(a[t+1:]). With target None, target = d0."""
    target = d0 if target is None else target
    a = np.asarray(a, dtype=float)
    tail = [np.prod(a[t + 1:]) for t in range(len(a))]
    return (d0 * np.prod(a) - target) / np.sum(tail)


def scenario_inputs(name, observed, assumptions=ASSUMPTIONS):
    spec = assumptions["scenarios"][name]
    growth = observed["growth"] if spec["growth"] == "observed" else spec["growth"]
    return dict(growth=growth, r_peso=spec["peso_real_rate"],
                i_fx=observed["i_fx"] + spec["fx_rate_add"],
                real_dep_year1=spec["real_depreciation_year1"])


def scenario_factors(inputs, observed, assumptions=ASSUMPTIONS):
    return factors(assumptions["horizon_years"], observed["w_fx"], inputs["i_fx"],
                   assumptions["us_inflation"], inputs["r_peso"], inputs["growth"],
                   inputs["real_dep_year1"])


def required_with(observed, assumptions=ASSUMPTIONS, **changes):
    """Required primary balance for the part-2 goal and scenario, with some inputs changed."""
    inputs = dict(scenario_inputs(assumptions["part2_scenario"], observed, assumptions), **changes)
    a = scenario_factors(inputs, observed, assumptions)
    return required_pb(observed["d0"], a, assumptions["goals"][assumptions["part2_goal"]])


def requirement_table(observed, assumptions=ASSUMPTIONS):
    rows = []
    for scen in assumptions["scenarios"]:
        inputs = scenario_inputs(scen, observed, assumptions)
        a = scenario_factors(inputs, observed, assumptions)
        for goal, target in assumptions["goals"].items():
            pb = required_pb(observed["d0"], a, target)
            rows.append(dict(scenario=scen, goal=goal, growth=inputs["growth"],
                             peso_real_rate=inputs["r_peso"], fx_rate=inputs["i_fx"],
                             real_depreciation_year1=inputs["real_dep_year1"],
                             required_pb=pb, current_pb=observed["pb"],
                             gap=pb - observed["pb"],
                             end_ratio_at_current_pb=path(observed["d0"], a, observed["pb"])[-1]))
    return pd.DataFrame(rows)


def sensitivity_grid(observed, growths, peso_rates, target, assumptions=ASSUMPTIONS):
    """Required primary balance for `target` over growth x peso real rate (central FX rate)."""
    out = pd.DataFrame(index=growths, columns=peso_rates, dtype=float)
    for g in growths:
        for r in peso_rates:
            a = factors(assumptions["horizon_years"], observed["w_fx"], observed["i_fx"],
                        assumptions["us_inflation"], r, g)
            out.loc[g, r] = required_pb(observed["d0"], a, target)
    return out


# ---------------------------------------------------------------- part 2: options

def options_table(observed, lines, assumptions=ASSUMPTIONS):
    """Each option's contribution to the part-2 goal, in points of GDP of primary balance
    (or of reduced requirement, for options that act through debt dynamics)."""
    A = assumptions
    goal = A["goals"][A["part2_goal"]]
    base_inputs = scenario_inputs(A["part2_scenario"], observed, A)
    base_a = scenario_factors(base_inputs, observed, A)
    base_req = required_pb(observed["d0"], base_a, goal)
    rows = []

    for name, share in lines["spending"].items():
        rows.append(dict(id=f"cut:{name}", kind="Spending cut",
                         option=f"{name}: cut {A['spending_cut_share']:.0%}",
                         line_share_gdp=share, contribution=share * A["spending_cut_share"]))
    for name, share in lines["taxes"].items():
        rows.append(dict(id=f"tax:{name}", kind="Tax revenue",
                         option=f"{name}: raise revenue {A['tax_rise_share']:.0%}",
                         line_share_gdp=share, contribution=share * A["tax_rise_share"]))

    def req_with(**changes):
        inputs = dict(base_inputs, **changes)
        return required_pb(observed["d0"], scenario_factors(inputs, observed, A), goal)

    rows.append(dict(id="growth", kind="Growth", option=f"Real growth {A['growth_add']:.0%} higher every year",
                     line_share_gdp=np.nan,
                     contribution=base_req - req_with(growth=base_inputs["growth"] + A["growth_add"])))
    rows.append(dict(id="peso_rate", kind="Interest rates",
                     option=f"Real rate on peso debt {A['rate_cut']:.0%} lower",
                     line_share_gdp=np.nan,
                     contribution=base_req - req_with(r_peso=base_inputs["r_peso"] - A["rate_cut"])))
    rows.append(dict(id="fx_rate", kind="Interest rates",
                     option=f"Rate on FX debt {A['rate_cut']:.0%} lower (cheaper lenders or market access)",
                     line_share_gdp=np.nan,
                     contribution=base_req - req_with(i_fx=base_inputs["i_fx"] - A["rate_cut"])))
    rows.append(dict(id="appreciation", kind="Exchange rate",
                     option=f"One-off {A['real_appreciation']:.0%} real appreciation in year 1",
                     line_share_gdp=np.nan,
                     contribution=base_req - req_with(real_dep_year1=-A["real_appreciation"])))
    # Asset sales: proceeds of the observed scale, used to retire debt at the start.
    proceeds = observed["capital_revenue_share"]
    a = base_a
    req_after_sale = required_pb(observed["d0"] - proceeds, a, goal)
    rows.append(dict(id="asset_sale", kind="Asset sales",
                     option="One-off sale proceeds equal to capital revenue of the last 12 months, "
                            "used to repay debt",
                     line_share_gdp=proceeds, contribution=base_req - req_after_sale))
    out = pd.DataFrame(rows)
    out["share_of_gap"] = out["contribution"] / (base_req - observed["pb"])
    return out, base_req


def combinations(options, gap, combos=COMBOS):
    """Each combination is a dict option id -> multiple of the sized option. Contributions are
    added linearly (an approximation for the debt-dynamics options)."""
    by_id = options.set_index("id")
    rows = []
    for label, parts in combos.items():
        total = sum(by_id.loc[o, "contribution"] * k for o, k in parts.items())
        rows.append(dict(combination=label,
                         parts="; ".join(f"{k:g} x {by_id.loc[o, 'option']}" for o, k in parts.items()),
                         total=total, gap=gap, gap_left=gap - total))
    return pd.DataFrame(rows)


def joint_contribution(observed, combo, assumptions=ASSUMPTIONS):
    """Fall in the part-2 requirement when every debt-dynamics option in `combo` acts at once."""
    A = assumptions
    inputs = scenario_inputs(A["part2_scenario"], observed, A)
    changes = {"growth": dict(growth=inputs["growth"] + A["growth_add"]),
               "peso_rate": dict(r_peso=inputs["r_peso"] - A["rate_cut"]),
               "fx_rate": dict(i_fx=inputs["i_fx"] - A["rate_cut"]),
               "appreciation": dict(real_dep_year1=-A["real_appreciation"])}
    combined = {}
    for option, times in combo.items():
        if option not in changes or times != 1:
            raise ValueError(f"{option} x {times} cannot be solved jointly")
        combined.update(changes[option])
    return required_with(observed, A) - required_with(observed, A, **combined)


def end_period(start_month, assumptions=ASSUMPTIONS):
    """Month at which the horizon ends, e.g. 2026-10 + 5 years -> 2031-10."""
    return pd.Period(start_month, "M") + 12 * assumptions["horizon_years"]
