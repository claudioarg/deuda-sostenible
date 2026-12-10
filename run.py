"""Rebuild every table and figure in results/.

Usage: python run.py [--download] [--target RATIO] [--years N] [--scenario NAME]
Without options it uses the files in data/ (downloading them first if missing) and the values
in deuda.model.ASSUMPTIONS. --download fetches a new vintage. With --target, --years or
--scenario it only prints the requirement for that goal and does not touch results/.
"""
import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from deuda import data as D
from deuda.model import (ASSUMPTIONS, COMBOS, JOINT_COMBOS, SPENDING_LINES, TAX_LINES, annual_gdp,
                         combinations, effective_fx_rate, end_period, ex_post_real_rate,
                         joint_contribution, options_table, path, real_growth, required_pb,
                         requirement_table, scenario_factors, scenario_inputs, sensitivity_grid,
                         twelve_month_sum)

ROOT = Path(__file__).parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"

def observed_inputs(folder):
    debt = D.load_debt(folder)
    imig = D.load_imig(folder)
    gdp = D.load_gdp(folder)
    cpi = D.load_cpi(folder)
    bcra = D.load_bcra(folder)
    meta = D.load_meta(folder)

    debt_month = debt.index.max()
    end = min(debt_month, imig.index.max(), cpi.index.max())
    if end != debt_month:
        raise ValueError(f"debt runs to {debt_month} but IMIG/CPI only to {end}: "
                         "the ratio would mix months; wait for the fiscal data or use an older bulletin")
    gdp_lag = debt_month.asfreq("Q") - gdp["nominal"].index[-1]
    if gdp_lag.n > 2:
        raise ValueError(f"last GDP quarter {gdp['nominal'].index[-1]} is {gdp_lag.n} quarters "
                         f"before the debt month {debt_month}")
    gdp_year, m0, m1, price_factor = annual_gdp(gdp["nominal"], cpi, end)
    fx = bcra["fx_a3500"].dropna()
    window = fx[(fx.index > (end - 12).end_time) & (fx.index <= end.end_time)]
    fx_avg = window.mean()
    fx_end = window.iloc[-1]
    last = debt.loc[debt_month]
    gdp_usd = gdp_year / fx_avg
    r_ex_post, dep_nominal, inflation = ex_post_real_rate(bcra["deposit_rate_30d"], cpi, end)

    def share(cols):
        return twelve_month_sum(imig, cols, end) / gdp_year

    return dict(
        debt_month=str(debt_month), fiscal_month=str(end),
        gdp_quarters=f"{gdp['nominal'].index[-4]}-{gdp['nominal'].index[-1]}",
        gdp_year_pesos_m=gdp_year, gdp_price_factor=price_factor, gdp_usd_m=gdp_usd,
        fx_avg=fx_avg, fx_end=fx_end,
        gross_debt_usd_m=last["gross_debt"], fx_debt_usd_m=last["fx"],
        peso_cer_usd_m=last["peso_cer"], peso_non_cer_usd_m=last["peso_non_cer"],
        # Standard ratio: the end-month stock in pesos (Finanzas converts peso debt to USD at the
        # end-month rate, so it goes back at that rate) over 12-month nominal GDP.
        d0=last["gross_debt"] * fx_end / gdp_year,
        d0_avg_fx=last["gross_debt"] / gdp_usd,
        w_fx=last["fx"] / last["performing"],
        i_fx=effective_fx_rate(debt),
        fx_interest_12m_usd_m=debt["fx_interest_paid"].iloc[-12:].sum(),
        growth=real_growth(gdp["real"]),
        # Today's balance in the model is the recurring one (see ASSUMPTIONS["non_recurring_lines"]).
        pb=share(["resultado_primario"]) - share(ASSUMPTIONS["non_recurring_lines"]),
        pb_cash=share(["resultado_primario"]),
        non_recurring={c: share([c]) for c in ASSUMPTIONS["non_recurring_lines"]},
        interest_share=share(["intereses_netos"]),
        capital_revenue_share=share(["ingresos_capital"]),
        r_peso_ex_post=r_ex_post, deposit_nominal_12m=dep_nominal, cpi_12m=inflation,
        spending={k: share(v) for k, v in SPENDING_LINES.items()},
        taxes={k: share(v) for k, v in TAX_LINES.items()},
        meta=meta,
    )


def end_label(obs):
    return end_period(obs["debt_month"]).strftime("%b %Y")


def pct(x, digits=1):
    return f"{100 * x:.{digits}f}%"


def md(frame):
    cols = list(frame.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    lines += ["| " + " | ".join(str(v) for v in row) + " |" for row in frame.itertuples(index=False)]
    return "\n".join(lines)


def build(obs):
    A = ASSUMPTIONS
    req = requirement_table(obs)
    goal = A["goals"][A["part2_goal"]]
    grid = sensitivity_grid(obs, [0.0, 0.01, round(obs["growth"], 3), 0.03, 0.04],
                            [round(obs["r_peso_ex_post"], 3), 0.0, 0.03, 0.06], goal)
    opts, base_req = options_table(obs, {"spending": obs["spending"], "taxes": obs["taxes"]})
    gap = base_req - obs["pb"]
    combos = combinations(opts, gap, COMBOS)
    joint = {name: joint_contribution(obs, COMBOS[name]) for name in JOINT_COMBOS}
    combos["total_joint"] = combos.combination.map(joint)
    return req, grid, opts, base_req, gap, combos


def chart(obs, path_png):
    A = ASSUMPTIONS
    start = int(obs["debt_month"][:4])
    years = list(range(start, start + 1 + A["horizon_years"]))
    fig, axes = plt.subplots(1, 3, figsize=(13, 4), sharey=True)
    for ax, scen in zip(axes, A["scenarios"]):
        a = scenario_factors(scenario_inputs(scen, obs), obs)
        ax.plot(years, 100 * path(obs["d0"], a, obs["pb"]), color="black", lw=2,
                label=f"Primary balance stays at {pct(obs['pb'])}")
        for goal, target in A["goals"].items():
            pb = required_pb(obs["d0"], a, target)
            ax.plot(years, 100 * path(obs["d0"], a, pb), lw=1.5, ls="--",
                    label=f"{goal}: {pct(pb)} a year")
        ax.set_title(f"{scen} scenario")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=7, loc="lower left")
    axes[0].set_ylabel("Gross debt, % of GDP")
    fig.suptitle("Debt paths: today's primary balance vs the balance each goal requires", fontsize=11)
    fig.tight_layout()
    fig.savefig(path_png, dpi=130)
    plt.close(fig)


def write_results(obs, req, grid, opts, base_req, gap, combos):
    RESULTS.mkdir(exist_ok=True)
    req.to_csv(RESULTS / "requirement.csv", index=False, float_format="%.5f")
    grid.to_csv(RESULTS / "sensitivity_growth_rate.csv", float_format="%.5f")
    opts.to_csv(RESULTS / "options.csv", index=False, float_format="%.5f")
    combos.to_csv(RESULTS / "combinations.csv", index=False, float_format="%.5f")
    chart(obs, RESULTS / "debt_paths.png")
    summary = {k: v for k, v in obs.items()}
    summary.update(horizon_end=str(end_period(obs["debt_month"])), data_sha256=D.checksums(DATA),
                   part2_goal=ASSUMPTIONS["part2_goal"], part2_scenario=ASSUMPTIONS["part2_scenario"],
                   part2_required_pb=base_req, part2_gap=gap,
                   assumptions={k: v for k, v in ASSUMPTIONS.items()})
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2, default=float))

    # Markdown tables pasted into the README.
    t1 = req.assign(**{
        "Growth": req.growth.map(pct), "Peso real rate": req.peso_real_rate.map(pct),
        "FX rate": req.fx_rate.map(pct),
        "Real depreciation year 1": req.real_depreciation_year1.map(lambda x: pct(x, 0)),
        "Required primary balance": req.required_pb.map(pct),
        "Gap vs today": req.gap.map(lambda x: f"{100 * x:+.1f} pp"),
        f"Debt in {end_label(obs)} if balance stays at today's": req.end_ratio_at_current_pb.map(pct),
    }).rename(columns={"scenario": "Scenario", "goal": "Goal"})[
        ["Scenario", "Goal", "Growth", "Peso real rate", "FX rate", "Real depreciation year 1",
         "Required primary balance", "Gap vs today", f"Debt in {end_label(obs)} if balance stays at today's"]]
    g = grid.map(pct)
    g.index = [f"growth {pct(x)}" for x in grid.index]
    g.columns = [f"peso real rate {pct(c)}" for c in grid.columns]
    t2 = g.reset_index().rename(columns={"index": "Real growth"})
    t3 = opts.assign(**{
        "Line, % of GDP": opts.line_share_gdp.map(lambda x: "" if pd.isna(x) else pct(x, 2)),
        "Contribution, pp of GDP": opts.contribution.map(lambda x: f"{100 * x:.2f}"),
        "Share of gap": opts.share_of_gap.map(lambda x: pct(x, 0)),
    }).rename(columns={"kind": "Kind", "option": "Option"})[
        ["Kind", "Option", "Line, % of GDP", "Contribution, pp of GDP", "Share of gap"]]
    t4 = combos.assign(**{
        "Total, pp of GDP": combos.total.map(lambda x: f"{100 * x:.2f}"),
        "Gap, pp": combos.gap.map(lambda x: f"{100 * x:.2f}"),
        "Gap left, pp (negative = surplus)": combos.gap_left.map(lambda x: f"{100 * x:.2f}"),
    }).rename(columns={"combination": "Combination", "parts": "Parts"})[
        ["Combination", "Parts", "Total, pp of GDP", "Gap, pp", "Gap left, pp (negative = surplus)"]]
    text = "\n\n".join(["## Requirement\n" + md(t1), "## Sensitivity\n" + md(t2),
                        "## Options\n" + md(t3), "## Combinations\n" + md(t4)])
    (RESULTS / "tables.md").write_text(text + "\n", encoding="utf-8")


def report(obs, req, base_req, gap, combos):
    lines = [
        f"Data downloaded on {obs['meta']['downloaded_on']}",
        f"Debt month {obs['debt_month']}, fiscal/CPI month {obs['fiscal_month']}, GDP quarters {obs['gdp_quarters']}",
        f"Gross debt USD {obs['gross_debt_usd_m']:,.0f} m; FX share {pct(obs['w_fx'])}; "
        f"CER {obs['peso_cer_usd_m']:,.0f} m; non-CER pesos {obs['peso_non_cer_usd_m']:,.0f} m",
        f"GDP 12 months to {obs['fiscal_month']}: ARS {obs['gdp_year_pesos_m'] / 1e6:,.1f} trillion "
        f"(price factor {obs['gdp_price_factor']:.3f}); USD {obs['gdp_usd_m']:,.0f} m at average A3500 {obs['fx_avg']:,.1f}",
        f"Debt/GDP: {pct(obs['d0'])} (debt in pesos at end-month FX {obs['fx_end']:,.2f}, used) ; "
        f"{pct(obs['d0_avg_fx'])} (GDP in USD at average FX, sensitivity only)",
        f"Primary balance 12m: {pct(obs['pb_cash'], 2)} of GDP as reported; recurring {pct(obs['pb'], 2)} (used), "
        "excluding " + ", ".join(f"{k} {pct(v, 2)}" for k, v in obs["non_recurring"].items()),
        f"Interest {pct(obs['interest_share'], 2)} of GDP; horizon {obs['debt_month']} to {end_period(obs['debt_month'])}",
        f"Effective FX rate {pct(obs['i_fx'], 2)} (USD {obs['fx_interest_12m_usd_m']:,.0f} m paid in 12 months)",
        f"Real growth (last 4 quarters y/y) {pct(obs['growth'], 2)}",
        f"Ex-post real deposit rate {pct(obs['r_peso_ex_post'], 1)} (nominal {pct(obs['deposit_nominal_12m'], 1)}, "
        f"CPI {pct(obs['cpi_12m'], 1)})",
        f"Part 2 goal {ASSUMPTIONS['part2_goal']} ({ASSUMPTIONS['part2_scenario']}): required "
        f"{pct(base_req, 2)}, gap {100 * gap:.2f} pp",
    ]
    for r in combos.itertuples():
        joint = "" if pd.isna(r.total_joint) else f" (computed jointly {100 * r.total_joint:.2f})"
        lines.append(f"  Combination {r.combination}: {100 * r.total:.2f} pp{joint}, gap left {100 * r.gap_left:.2f} pp")
    for r in req.itertuples():
        lines.append(f"  {r.scenario:8s} {r.goal:28s} required {pct(r.required_pb, 2):>7s} "
                     f"gap {100 * r.gap:+.2f} pp  {end_label(obs)} at today's pb {pct(r.end_ratio_at_current_pb)}")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--target", type=float, help="debt/GDP goal, e.g. 0.45")
    parser.add_argument("--years", type=int, help="years to reach it")
    parser.add_argument("--scenario", choices=list(ASSUMPTIONS["scenarios"]))
    parser.add_argument("--start", type=float, help="starting debt/GDP instead of the measured one")
    args = parser.parse_args(argv)

    if args.download or not (DATA / D.FILES["meta"]).exists():
        D.download(DATA)
    obs = observed_inputs(DATA)

    if args.start is not None:
        if not 0 < args.start < 2:
            parser.error("--start is a ratio to GDP, e.g. 0.59")
        obs["d0"] = args.start
    if any(v is not None for v in (args.target, args.years, args.scenario, args.start)):
        if args.target is not None and not 0 <= args.target < 2:
            parser.error("--target is a ratio to GDP, e.g. 0.45")
        years = ASSUMPTIONS["horizon_years"] if args.years is None else args.years
        if years < 1:
            parser.error("--years must be at least 1")
        scen = args.scenario or "Central"
        assumptions = dict(ASSUMPTIONS, horizon_years=years)
        a = scenario_factors(scenario_inputs(scen, obs, assumptions), obs, assumptions)
        pb = required_pb(obs["d0"], a, args.target)
        goal = "today's ratio" if args.target is None else pct(args.target)
        print(f"Debt/GDP today {pct(obs['d0'])}. To reach {goal} in {years} years "
              f"({scen} scenario) the primary balance must be {pct(pb, 2)} of GDP every year; "
              f"today's recurring balance is {pct(obs['pb'], 2)} (gap {100 * (pb - obs['pb']):+.2f} pp).")
        return

    req, grid, opts, base_req, gap, combos = build(obs)
    write_results(obs, req, grid, opts, base_req, gap, combos)
    text = report(obs, req, base_req, gap, combos)
    (RESULTS / "run_output.txt").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
