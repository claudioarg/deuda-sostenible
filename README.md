# Deuda sostenible: what primary surplus keeps Argentina's debt stable or falling?

**Under the standard debt ratio (69.4% of GDP), bringing gross debt to 50% of GDP by October
2031 needs a primary surplus of 3.66% of GDP every year, against a recurring 0.90% today
(1.37% as reported), and the answer swings from 1.86% to 7.80% depending mainly on real
interest rates and growth.**

This project asks: **what primary balance does the Treasury need, every year for five years, to
keep debt-to-GDP stable, or to bring it down to 50% or 40% of GDP, given today's interest rates,
growth and the exchange rate? And which mix of options could close the gap?**

This is a **requirement calculation, not a forecast**. It does not say what will happen to the
debt, and it does not recommend any option. It shows what each goal requires under stated
assumptions.

Data: debt to October 2026 (Secretaria de Finanzas bulletin dated 31/10/2026), fiscal accounts
and CPI to October 2026, GDP to the second quarter of 2026, BCRA exchange rate to 9 December 2026
(deposit rate to 4 December). All downloaded on 2026-12-10; the SHA-256 of each file is in
`results/summary.json` (`data_sha256`).

## Findings

- **Starting point.** Gross debt of the Central Administration is USD 489,634 m at the end of
  October 2026, **69.4% of GDP** (the stock in pesos at the end-October exchange rate over
  nominal GDP of the 12 months to October). Half of it (50.4%) is in foreign currency.
- **Today's primary balance.** The surplus of the last 12 months is 1.37% of GDP as reported.
  Without capital revenue (0.12%, mainly the January 2026 dam sale) and property income other
  than the FGS's (0.35%, part of it paid by other public bodies), the **recurring surplus is
  0.90% of GDP**. The model uses the recurring figure.
- **Stabilising needs no surplus under central assumptions** (observed growth 2.43%, a 3% real
  rate on peso debt, the observed 3.65% effective rate on FX debt): the ratio is stable with a
  balance of -0.25% of GDP, and the recurring 0.90% brings debt to 63.7% of GDP by October 2031.
  This rests on the assumed 3% real peso rate, which is not measured from market data.
- **Getting to 50% takes 3.66% of GDP a year** in the central scenario, 2.76 points more than
  the recurring balance; 40% takes 5.68%.
- **The assumptions matter more than the goal.** In a tight scenario (no growth, 6% real peso
  rates, FX rate 3 points higher, a 10% real depreciation in year one) merely stabilising needs
  4.29%, and at today's recurring balance debt reaches 88.1% of GDP. In a benign scenario (4%
  growth, 0% real peso rate) 50% needs 1.86%.
- **Part 2 (50%, central scenario, gap 2.76 points).** None of the three illustrative
  combinations closes the gap on its own: mostly spending gives 1.64 points, mostly revenue
  1.57, and growth, rates and the exchange rate 1.87 added up (1.83 computed jointly).

![Debt paths](results/debt_paths.png)

## Results

### Required primary balance, by goal and scenario

| Scenario | Goal | Required primary balance (% of GDP, every year) | Gap vs today's recurring 0.90% | Debt in Oct 2031 if the balance stays at today's |
|---|---|---:|---:|---:|
| Benign | Stabilise at today's ratio | -2.29% | -3.20 pp | 54.5% |
| Benign | 50% of GDP | 1.86% | +0.96 pp | 54.5% |
| Benign | 40% of GDP | 4.00% | +3.10 pp | 54.5% |
| Central | Stabilise at today's ratio | -0.25% | -1.15 pp | 63.7% |
| Central | 50% of GDP | 3.66% | +2.76 pp | 63.7% |
| Central | 40% of GDP | 5.68% | +4.78 pp | 63.7% |
| Tight | Stabilise at today's ratio | 4.29% | +3.38 pp | 88.1% |
| Tight | 50% of GDP | 7.80% | +6.90 pp | 88.1% |
| Tight | 40% of GDP | 9.61% | +8.71 pp | 88.1% |

### Sensitivity: primary balance needed for 50% of GDP by October 2031

Rate on FX debt at the observed 3.65%, no real depreciation. The first column uses the ex-post
real return on 30-day bank deposits (-4.9%): it is what savers earned in the last 12 months,
**not the Treasury's cost of borrowing**, and is shown only as a bound.

| Real growth | -4.9% (ex-post deposit rate) | peso real rate 0.0% | 3.0% | 6.0% |
|---|---:|---:|---:|---:|
| 0.0% | 2.7% | 4.2% | 5.2% | 6.1% |
| 1.0% | 2.1% | 3.6% | 4.5% | 5.4% |
| 2.4% (observed) | 1.3% | 2.8% | 3.7% | 4.6% |
| 3.0% | 1.0% | 2.4% | 3.3% | 4.2% |
| 4.0% | 0.4% | 1.9% | 2.7% | 3.6% |

### Which debt ratio?

The Finanzas bulletin reports peso debt in USD converted at the end-month exchange rate
(ARS 1,537.35 at the end of October 2026). The standard ratio converts it back at that same rate
and divides by 12-month nominal GDP: **69.4%**. An earlier version of this project divided the
USD stock by GDP converted at the 12-month average rate (ARS 1,450.6), which gives 65.5% but
values the peso half of the debt at a rate it never had. It is kept only as a sensitivity:
starting from 65.5%, the 50% goal needs 2.89% in the central scenario (see Usage).
Press figures for the consolidated Treasury and BCRA debt are not used, because this project has
no official source for them.

## Data and sources

All files are downloaded by `deuda/data.py` from the official source, with a 30-second limit per
request. The readers check that the debt months are contiguous and the stocks plausible, that
the IMIG lines add up to the reported primary balance, that the last GDP quarter is at most two
quarters old, and that the debt and fiscal data end in the same month; a failed check stops the
run.

| Data | Source | Last period used |
|---|---|---|
| Gross debt of the Central Administration by currency (sheet A.2, A.3) and payments by currency (A.5), USD m | Secretaria de Finanzas, [monthly debt data](https://www.argentina.gob.ar/economia/finanzas/datos-mensuales-de-la-deuda/datos) (`boletin_mensual_31_10_2026.xlsx`) | October 2026 (preliminary) |
| Monthly fiscal accounts of the national public sector, cash basis (IMIG): revenue by tax, spending by line, primary balance, interest | Secretaria de Hacienda via [datos.gob.ar](https://infra.datos.gob.ar/catalog/sspm/dataset/452/distribution/452.3/download/imig-mensual.csv) | October 2026 |
| Quarterly GDP at current and 2004 prices (cuadros 1 and 8) | INDEC, [`sh_oferta_demanda_09_26.xls`](https://www.indec.gob.ar/ftp/cuadros/economia/sh_oferta_demanda_09_26.xls) | Q2 2026 |
| National CPI | INDEC, [`serie_ipc_divisiones.csv`](https://www.indec.gob.ar/ftp/cuadros/economia/serie_ipc_divisiones.csv) | October 2026 |
| Official wholesale exchange rate (Com. A 3500, id 5) and 30-day fixed-term deposit rate (id 12) | [BCRA statistics API v4](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias) | 9 December 2026 |

## Method

One year of debt dynamics, in ratios to GDP:

```
d[t+1] = a[t] * d[t] - pb
a[t]   = [ w_fx * (1 + i_fx) / (1 + pi_us) * (1 + q[t]) + (1 - w_fx) * (1 + r_peso) ] / (1 + g)
```

`d` debt/GDP, `pb` primary balance/GDP, `g` real growth, `w_fx` share of debt in foreign currency,
`i_fx` its nominal interest rate, `pi_us` US inflation, `q` real depreciation of the peso,
`r_peso` the real rate on peso debt (CER-linked and nominal alike). With a constant real exchange
rate, dollar debt costs `(1 + i_fx)/(1 + pi_us)` in real pesos. The constant primary balance that
takes `d0` to a target in N years solves `d_N = d0 * prod(a) - pb * sum_t prod(a[t+1:])`.

Measured from the data (`run.py`):

1. **GDP.** INDEC's quarterly current-price levels are annualised, so the mean of the last four
   quarters (Q3 2025 to Q2 2026) is one year of GDP. It is moved to the prices of the 12 months
   to October 2026 with the CPI (factor 1.100), giving ARS 1,084.0 trillion.
2. **Debt/GDP.** Gross debt in USD times the end-October official rate, over that GDP: 69.4%.
3. **Primary balance and budget lines.** 12-month sums from IMIG over the same GDP. Today's
   balance is the recurring one: the reported 1.37% minus capital revenue (`ingresos_capital`)
   and property income other than the FGS's (`resto_rentas_propiedad`), which gives 0.90%.
4. **Effective rate on FX debt.** Foreign-currency interest paid in the last 12 months
   (USD 9,228 m) over the average FX debt of the previous 12 months: 3.65%. It is low because
   much FX debt is owed to the IMF, other lenders and the BCRA at below-market rates.
5. **Real growth.** The last four quarters over the four before, at 2004 prices: 2.43%.

Assumed (all in `ASSUMPTIONS` in [`deuda/model.py`](deuda/model.py)): a horizon of 5 years from
the latest debt month (October 2026 to October 2031), US inflation 2.5%, and three scenarios.
The real rates on peso debt (0%, 3%, 6%) are round assumptions, not market yields.

| Scenario | Real growth | Real rate on peso debt | Rate on FX debt | Real depreciation in year 1 |
|---|---:|---:|---:|---:|
| Benign | 4.0% | 0.0% | observed (3.65%) | 0% |
| Central | observed (2.43%) | 3.0% | observed (3.65%) | 0% |
| Tight | 0.0% | 6.0% | observed + 3 points | 10% |

## Part 2: how could the 50% goal be reached?

Goal: 50% of GDP by October 2031, central scenario. Required primary balance 3.66% of GDP;
recurring balance today 0.90%; **gap 2.76 points of GDP a year.** Each option below is sized
from the data, and its contribution is in points of GDP of primary balance a year (for growth,
rates, the exchange rate and asset sales: how much it lowers the required balance).

**The tax and spending options are mechanical.** "10% more revenue" means 10% more of what the
national government collected in the last 12 months, with no response of the tax base, and no
rate or base change is implied. IMIG revenue is the national share after revenue sharing with
the provinces (coparticipacion), so for shared taxes such as VAT and income tax a rate rise
would need a larger gross increase, and part of it would go to the provinces. Spending cuts are
also assumed to have no effect on growth.

| Kind | Option | Line, % of GDP | Contribution, pp | Share of gap |
|---|---|---:|---:|---:|
| Spending cut | Contributory pensions: cut 10% | 6.18% | 0.62 | 22% |
| Spending cut | Non-contributory pensions: cut 10% | 0.51% | 0.05 | 2% |
| Spending cut | Family allowances and AUH: cut 10% | 1.03% | 0.10 | 4% |
| Spending cut | PAMI (INSSJP) benefits: cut 10% | 0.87% | 0.09 | 3% |
| Spending cut | Other social programmes: cut 10% | 0.81% | 0.08 | 3% |
| Spending cut | Energy subsidies: cut 10% | 0.77% | 0.08 | 3% |
| Spending cut | Transport subsidies: cut 10% | 0.29% | 0.03 | 1% |
| Spending cut | Wages: cut 10% | 1.81% | 0.18 | 7% |
| Spending cut | Other operating spending: cut 10% | 0.55% | 0.05 | 2% |
| Spending cut | Current transfers to provinces: cut 10% | 0.20% | 0.02 | 1% |
| Spending cut | Universities: cut 10% | 0.47% | 0.05 | 2% |
| Spending cut | Capital spending: cut 10% | 0.33% | 0.03 | 1% |
| Tax revenue | VAT: raise revenue 10% | 3.11% | 0.31 | 11% |
| Tax revenue | Income tax (Ganancias): raise revenue 10% | 1.57% | 0.16 | 6% |
| Tax revenue | Social security contributions: raise revenue 10% | 5.40% | 0.54 | 20% |
| Tax revenue | Tax on bank transactions: raise revenue 10% | 1.55% | 0.16 | 6% |
| Tax revenue | Export duties: raise revenue 10% | 0.74% | 0.07 | 3% |
| Tax revenue | Import duties: raise revenue 10% | 0.52% | 0.05 | 2% |
| Tax revenue | Wealth tax (Bienes Personales): raise revenue 10% | 0.10% | 0.01 | 0% |
| Growth | Real growth 1 point higher every year | | 0.59 | 21% |
| Interest rates | Real rate on peso debt 1 point lower | | 0.30 | 11% |
| Interest rates | Rate on FX debt 1 point lower (cheaper lenders or market access) | | 0.30 | 11% |
| Exchange rate | One-off 10% real appreciation in year 1 | | 0.69 | 25% |
| Asset sales | One-off proceeds equal to capital revenue of the last 12 months, used to repay debt | 0.12% | 0.02 | 1% |

Capital revenue is outside the recurring balance, so the asset-sale option does not count the
same money twice.

What each kind of option requires, and its main trade-offs:

- **Spending cuts.** Pensions and wages are the large lines; cutting them in real terms means
  benefits or pay growing less than inflation, which falls on retirees and public employees and
  is legally and politically contested. Subsidies and capital spending are small lines today,
  so even large further cuts add little; lower capital spending can reduce future growth.
- **Taxes.** Social security contributions and VAT are the broad bases. Raising them (rates,
  fewer exemptions or better compliance) weighs on formal employment and consumption. Export
  duties and the bank-transaction tax are widely seen as distortive and their reduction is under
  debate; raising them is listed for completeness, not because it is likely.
- **Growth.** The most powerful lever over five years, but not a policy that can be switched on;
  it depends on investment, exports (for example energy and mining) and the world economy.
- **Lower interest rates.** Peso rates fall with lower inflation risk and deeper markets; FX rates
  fall with lower country risk. Refinancing with the IMF or other multilaterals is usually cheaper
  than the market but adds conditions and does not reduce the stock.
- **Real appreciation** cuts the peso value of dollar debt, but it can reverse quickly and hurts
  exports; a depreciation works the other way (see the tight scenario).
- **Asset sales** (privatisations, concessions) reduce debt once. At the scale of the last 12
  months of capital revenue (0.12% of GDP) they hardly move the requirement.
- **More borrowing** finances the gap but does not close it: it raises the stock that the goal
  is about. It is not in the table for that reason.

### Three combinations

| Combination | Parts | Total, pp | Gap left, pp (negative = surplus) |
|---|---|---:|---:|
| A. Mostly spending | 10% real cut in contributory pensions; 20% in wages; 30% in energy subsidies, transport subsidies, other operating spending and capital spending; 10% in other social programmes | 1.64 | 1.12 |
| B. Mostly revenue | 10% more from VAT, social security contributions and the bank-transaction tax; 20% more from income tax, export duties and import duties | 1.57 | 1.19 |
| C. Growth, rates and the exchange rate | 1 point more growth a year, peso and FX rates 1 point lower, a one-off 10% real appreciation | 1.87 (1.83 computed jointly) | 0.89 |

Contributions are added up; for combination C the model is also solved with all changes at
once, which gives slightly less because the effects interact. The combinations are illustrations
of size, not proposals, none is ranked above another, and none is scaled up to close the gap.

## Limits: what these results do not show

- **Gross debt, not debt held by the market.** Part of gross debt is held by other public
  bodies (BCRA, FGS, Banco Nacion), and interest on it partly returns to the state. The monthly
  bulletin used here does not split holders. The Secretaria de Finanzas quarterly bulletin does,
  but it is not yet read by this project, so the market-held ratio is not measured.
- **Peso real rates are assumed.** The 0%, 3% and 6% real rates on peso debt are not taken from
  CER-linked bond yields or from LECAP yields deflated by expected inflation. The answer is most
  sensitive to this input (see the sensitivity table).
- **One rate for all peso debt.** CER-linked, fixed-rate and zero-coupon instruments are treated
  as one block with one real rate. Capitalised interest and inflation indexation are included
  only through that rate, not instrument by instrument, and the currency mix is held constant.
- **No feedback.** A spending cut or a tax rise can lower growth, and a larger surplus can lower
  interest rates. The model keeps growth and rates fixed when the primary balance changes.
- **GDP is estimated.** The latest GDP is Q2 2026, moved to October prices with the CPI; GDP
  deflator and CPI are assumed to move together. The Q3 2026 national accounts, due in December,
  will change the denominator.
- **Primary balance is the national public sector on a cash basis** (IMIG); provinces are
  outside the debt and the balance. The recurring balance removes all of the "other property
  income" line, although part of it may recur, so it is a cautious figure.
- **10% cuts and rises are sizes, not feasible policies**, and some taxes in the table are being
  cut by law.

## Usage

Tested with Python 3.11.

```bash
pip install -r requirements.txt
python run.py              # downloads data/ if missing, rebuilds results/
python run.py --download   # fetch a new vintage first (changes the results)
pytest
```

The parser tests run offline on trimmed copies of the real files in `tests/fixtures/`
(rebuilt with `python tests/fixtures/make_fixtures.py`). A test fails when a headline number in
this README no longer matches `results/summary.json`, so rerun and update the README after
`--download`.

Use it as a calculator (prints only, does not touch `results/`):

```bash
python run.py --target 0.45 --years 4                 # 45% of GDP in 4 years, central scenario
python run.py --scenario Tight                        # what stabilising needs in the tight scenario
python run.py --start 0.655 --target 0.5              # start from the average-FX ratio instead
```

Example output:

```
Debt/GDP today 65.5%. To reach 50.0% in 5 years (Central scenario) the primary balance must be 2.89% of GDP every year; today's recurring balance is 0.90% (gap +1.98 pp).
```

Raw files go to `data/` (gitignored). Results: `results/run_output.txt` (all figures quoted
above), `requirement.csv`, `sensitivity_growth_rate.csv`, `options.csv`, `combinations.csv`,
`summary.json`, `tables.md` and `debt_paths.png`.

MIT licence (see `LICENSE`). Built with AI assistance.
