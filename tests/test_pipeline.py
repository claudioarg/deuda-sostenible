import csv
import json
from pathlib import Path

import pytest

import run

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (ROOT / "data" / "download_meta.json").exists(),
                                reason="run `python run.py --download` first")


def test_observed_inputs_and_tables_match_summary():
    obs = run.observed_inputs(run.DATA)
    assert 0.3 < obs["d0"] < 1.2
    assert obs["d0_avg_fx"] >= obs["d0"] * 0.9
    assert obs["pb"] <= obs["pb_cash"]  # the recurring balance excludes one-off revenue
    req, grid, opts, base_req, gap, combos = run.build(obs)
    assert gap == pytest.approx(base_req - obs["pb"])
    summary = json.loads((ROOT / "results" / "summary.json").read_text())
    assert summary["d0"] == pytest.approx(obs["d0"])
    assert summary["part2_gap"] == pytest.approx(gap)
    # every combination option exists in the options table
    ids = set(opts.id)
    for parts in run.COMBOS.values():
        assert set(parts) <= ids


def test_fixtures_reproduce_the_summary():
    """The trimmed offline fixtures give the same inputs as the full download."""
    obs = run.observed_inputs(ROOT / "tests" / "fixtures")
    summary = json.loads((ROOT / "results" / "summary.json").read_text())
    for key in ("d0", "d0_avg_fx", "pb", "pb_cash", "w_fx", "i_fx", "growth", "r_peso_ex_post"):
        assert obs[key] == pytest.approx(summary[key]), key


def test_readme_numbers_match_summary():
    """Fails when a rerun changes a headline figure that the README still quotes."""
    s = json.loads((ROOT / "results" / "summary.json").read_text())
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    req = {(r["scenario"], r["goal"]): r for r in csv.DictReader((ROOT / "results" / "requirement.csv").read_text().splitlines())}
    central = req[("Central", "50% of GDP")]
    figures = [
        f"{100 * s['d0']:.1f}%", f"{100 * s['d0_avg_fx']:.1f}%", f"{100 * s['pb']:.2f}%",
        f"{100 * s['pb_cash']:.2f}%", f"{100 * s['w_fx']:.1f}%", f"{100 * s['i_fx']:.2f}%",
        f"{100 * s['growth']:.2f}%", f"{100 * s['part2_required_pb']:.2f}%",
        f"{100 * s['part2_gap']:.2f} points", f"{100 * float(central['end_ratio_at_current_pb']):.1f}%",
        s["horizon_end"][:4], s["meta"]["downloaded_on"],
    ]
    missing = [f for f in figures if f not in readme]
    assert not missing, f"README does not quote {missing}: rerun run.py and update the README"


def test_cli_goal_prints_without_touching_results(capsys):
    before = (ROOT / "results" / "summary.json").stat().st_mtime
    run.main(["--target", "0.5", "--years", "3", "--start", "0.59"])
    out = capsys.readouterr().out
    assert "59.0%" in out and "50.0%" in out and "3 years" in out
    assert (ROOT / "results" / "summary.json").stat().st_mtime == before


def test_cli_rejects_bad_input():
    with pytest.raises(SystemExit):
        run.main(["--target", "45"])
    with pytest.raises(SystemExit):
        run.main(["--years", "0", "--target", "0.5"])
