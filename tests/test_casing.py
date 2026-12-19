"""Physics benchmarks for the casing design calculator.  Run:  python -m pytest -v"""

import numpy as np
import pytest

from src.api5c3 import (Casing, body_yield, burst_rating, collapse_rating,
                        collapse_regime_limits, von_mises_inner)
from src.design import DESIGN_FACTORS, default_program, design_program, evaluate, load_profile

# Published API 5CT / TR 5C3 minimum performance values (psi), rounded to 10 psi
API_TABLE = [
    # (OD, weight, wall, grade, collapse, burst, collapse regime)
    (20.0, 94.0, 0.438, "J55", 520, 2110, "elastic"),
    (13.375, 68.0, 0.480, "J55", 1950, 3450, "transition"),
    (13.375, 72.0, 0.514, "N80", 2670, 5380, "transition"),
    (9.625, 40.0, 0.395, "N80", 3090, 5750, "transition"),
    (9.625, 43.5, 0.435, "N80", 3810, 6330, "plastic"),
    (9.625, 47.0, 0.472, "P110", 5300, 9440, "plastic"),
    (9.625, 53.5, 0.545, "P110", 7950, 10900, "plastic"),
    (7.0, 26.0, 0.362, "L80", 5410, 7240, "plastic"),
    (7.0, 29.0, 0.408, "P110", 8530, 11220, "plastic"),
    (7.0, 32.0, 0.453, "P110", 10780, 12460, "plastic"),
]


@pytest.mark.parametrize("od,w,t,g,collapse,burst,regime", API_TABLE)
def test_ratings_match_api_tables(od, w, t, g, collapse, burst, regime):
    c = Casing(od, w, t, g)
    p_coll, reg = collapse_rating(c)
    assert reg == regime
    assert p_coll == pytest.approx(collapse, rel=0.01)
    assert burst_rating(c) == pytest.approx(burst, rel=0.005)


def test_collapse_regime_boundaries_n80():
    # API TR 5C3 D/t limits for 80 ksi: yield/plastic 13.38, plastic/transition 22.47,
    # transition/elastic 31.02
    dt_yp, dt_pt, dt_te = collapse_regime_limits(80_000)
    assert dt_yp == pytest.approx(13.38, abs=0.02)
    assert dt_pt == pytest.approx(22.47, abs=0.02)
    assert dt_te == pytest.approx(31.02, abs=0.02)


def test_collapse_is_continuous_across_regimes():
    """Collapse resistance should not jump at the D/t regime boundaries."""
    for dt_b in collapse_regime_limits(110_000):
        t = 7.0 / dt_b
        lo = collapse_rating(Casing(7.0, 0, t * 1.0005, "P110"))[0]
        hi = collapse_rating(Casing(7.0, 0, t * 0.9995, "P110"))[0]
        assert lo == pytest.approx(hi, rel=0.01)


def test_body_yield():
    c = Casing(7.0, 29.0, 0.408, "P110")
    # API: 7 in 29# P110 pipe body yield = 929,000 lbf
    assert body_yield(c) == pytest.approx(929_000, rel=0.005)


def test_von_mises_reduces_to_axial_stress():
    c = Casing(7.0, 29.0, 0.408, "P110")
    assert von_mises_inner(c, 0, 0, 500_000) == pytest.approx(500_000 / c.area)


def test_lame_hoop_stress_thin_wall_limit():
    """For a thin wall, hoop stress at the bore ~ p * r / t (Barlow)."""
    c = Casing(20.0, 0, 0.05, "J55")
    p = 100.0
    s_vme = von_mises_inner(c, p, 0, 0)
    hoop = p * (c.od / 2) / c.wall
    assert s_vme == pytest.approx(hoop, rel=0.02)


def test_load_cases_are_physical():
    for s in default_program():
        lp = load_profile(s)
        assert lp.depth_ft.iloc[-1] == pytest.approx(s.shoe)
        assert (lp.p_in_collapse >= 0).all()
        assert (lp.p_out_collapse >= 0).all()


def test_selected_program_meets_all_design_factors():
    prog = design_program()
    assert not (prog.selected == "NONE PASSES").any()
    for k, df in DESIGN_FACTORS.items():
        assert (prog[f"min_sf_{k}"] >= df).all()


def test_weaker_pipe_has_lower_safety_factor():
    s = default_program()[2]
    strong = evaluate(s, Casing(9.625, 53.5, 0.545, "P110"))
    weak = evaluate(s, Casing(9.625, 43.5, 0.435, "N80"))
    assert weak.sf_burst.min() < strong.sf_burst.min()
    assert weak.sf_collapse.min() < strong.sf_collapse.min()
