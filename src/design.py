"""
Casing program design: load cases, safety factors and automatic selection.

Synthetic HPHT development well (vertical, depths TVD from RKB, illustrative numbers):
    Pore pressure normal (8.6 ppg) to 5,000 ft, ramping to 15.5 ppg at 15,000 ft.

Load cases (simplified working-stress design, common teaching practice)
  Burst
    * Surface & intermediate strings: gas kick to surface. Gas from the next
      section TD (at its pore pressure) fills the casing, gas gradient 0.1 psi/ft.
      The internal pressure is capped at the shoe fracture pressure: the shoe
      breaks down before the casing sees more.
    * Production string: tubing leak near surface. Shut-in tubing pressure
      (reservoir pressure minus a gas column) acts on top of the packer fluid.
    * Back-up (outside): 8.6 ppg pore-fluid gradient.
  Collapse
    * Surface & intermediate strings: lost circulation at the next TD. The mud
      level drops until the remaining column of next-section mud balances a
      normally-pressured thief zone; the casing is empty above that level.
    * Production string: full evacuation (gas depletion), inside = 0.
    * Outside: the mud weight the casing was run in.
  Tension
    * Buoyed weight of the string below each depth while running.
  Triaxial
    * Von Mises stress at the inner wall from the burst case plus tension.

Minimum design factors: burst 1.10, collapse 1.00, tension 1.60, triaxial 1.25.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .api5c3 import Casing, body_yield, burst_rating, candidates, collapse_rating, von_mises_inner

G = 0.052                 # psi/ft per ppg
GAS_GRADIENT = 0.10       # psi/ft
BACKUP_PPG = 8.6
STEEL_PPG = 65.5

DESIGN_FACTORS = {"burst": 1.10, "collapse": 1.00, "tension": 1.60, "triaxial": 1.25}


def pore_pressure_ppg(z):
    z = np.asarray(z, dtype=float)
    return 8.6 + 6.9 * np.clip((z - 5000) / 10000, 0, None) ** 1.3


def frac_gradient_ppg(z):
    z = np.asarray(z, dtype=float)
    return 11.5 + (17.5 - 11.5) * np.clip(z / 15000, 0, 1) ** 0.7


@dataclass
class CasingString:
    name: str
    od: float
    shoe: float            # ft TVD
    mud_ppg: float         # mud weight the casing is run and cemented in
    next_td: float         # TD of the next hole section
    next_mud_ppg: float    # mud weight used to drill the next section
    production: bool = False


def default_program():
    return [
        CasingString("Surface 20in", 20.0, 1500.0, 9.0, 5000.0, 9.5),
        CasingString("Intermediate 13-3/8in", 13.375, 5000.0, 9.5, 11000.0, 12.5),
        CasingString("Intermediate 9-5/8in", 9.625, 11000.0, 12.5, 15000.0, 16.0),
        CasingString("Production 7in", 7.0, 15000.0, 16.0, 15000.0, 16.0, production=True),
    ]


def load_profile(s: CasingString, step=100.0, packer_fluid_ppg=9.0) -> pd.DataFrame:
    z = np.arange(0.0, s.shoe + 1, step)
    if z[-1] != s.shoe:
        z = np.append(z, s.shoe)
    backup = G * BACKUP_PPG * z

    # ---- burst
    if s.production:
        p_res = G * pore_pressure_ppg(s.shoe) * s.shoe
        sitp = p_res - GAS_GRADIENT * s.shoe
        p_in_burst = sitp + G * packer_fluid_ppg * z
    else:
        p_res = G * pore_pressure_ppg(s.next_td) * s.next_td
        gas = p_res - GAS_GRADIENT * (s.next_td - z)
        p_frac_shoe = G * frac_gradient_ppg(s.shoe) * s.shoe
        cap = p_frac_shoe - GAS_GRADIENT * (s.shoe - z)
        p_in_burst = np.minimum(gas, cap)
    net_burst = p_in_burst - backup

    # ---- collapse
    p_out_collapse = G * s.mud_ppg * z
    if s.production:
        p_in_collapse = np.zeros_like(z)
    else:
        p_thief = G * BACKUP_PPG * s.next_td
        level = s.next_td - p_thief / (G * s.next_mud_ppg)        # depth of fluid level
        p_in_collapse = np.where(z > level, G * s.next_mud_ppg * (z - level), 0.0)
    net_collapse = p_out_collapse - p_in_collapse

    return pd.DataFrame({"depth_ft": z, "p_in_burst": p_in_burst, "p_out_burst": backup,
                         "net_burst": net_burst, "p_in_collapse": p_in_collapse,
                         "p_out_collapse": p_out_collapse, "net_collapse": net_collapse})


def evaluate(s: CasingString, c: Casing, loads: pd.DataFrame | None = None) -> pd.DataFrame:
    """Safety factors along the string for one casing choice."""
    loads = load_profile(s) if loads is None else loads
    z = loads.depth_ft.values
    bf = 1 - s.mud_ppg / STEEL_PPG
    tension = c.weight * bf * (s.shoe - z)                      # buoyed weight below z
    burst = burst_rating(c)
    collapse, _ = collapse_rating(c)
    fy = body_yield(c)
    with np.errstate(divide="ignore"):
        sf_burst = np.where(loads.net_burst > 0, burst / loads.net_burst, np.inf)
        sf_collapse = np.where(loads.net_collapse > 0, collapse / loads.net_collapse, np.inf)
        sf_tension = np.where(tension > 0, fy / tension, np.inf)
    vme = np.array([von_mises_inner(c, pi, po, t) for pi, po, t in
                    zip(loads.p_in_burst, loads.p_out_burst, tension)])
    sf_triax = c.yp / np.maximum(vme, 1.0)
    out = loads.copy()
    out["tension_lbf"] = tension
    out["sf_burst"], out["sf_collapse"] = sf_burst, sf_collapse
    out["sf_tension"], out["sf_triaxial"] = sf_tension, sf_triax
    return out


def min_safety_factors(ev: pd.DataFrame):
    return {k: float(ev[f"sf_{k}"].min()) for k in DESIGN_FACTORS}


def passes(ev: pd.DataFrame, factors=DESIGN_FACTORS):
    m = min_safety_factors(ev)
    return all(m[k] >= factors[k] for k in factors)


def select_casing(s: CasingString, factors=DESIGN_FACTORS):
    """Cheapest catalogue casing (weight x grade cost) passing every design factor."""
    loads = load_profile(s)
    rows = []
    for c in candidates(s.od):
        ev = evaluate(s, c, loads)
        m = min_safety_factors(ev)
        ok = all(m[k] >= factors[k] for k in factors)
        rows.append({"casing": c.label, "weight": c.weight, "grade": c.grade,
                     "cost_index": c.cost_index, "passes": ok,
                     **{f"min_sf_{k}": v for k, v in m.items()}, "_obj": c})
    table = pd.DataFrame(rows).sort_values("cost_index").reset_index(drop=True)
    ok = table[table.passes]
    best = ok.iloc[0]["_obj"] if not ok.empty else None
    return best, table.drop(columns="_obj")


def design_program(program=None, factors=DESIGN_FACTORS):
    program = default_program() if program is None else program
    summary = []
    for s in program:
        best, table = select_casing(s, factors)
        if best is None:
            summary.append({"string": s.name, "shoe_ft": s.shoe, "selected": "NONE PASSES"})
            continue
        ev = evaluate(s, best)
        m = min_safety_factors(ev)
        coll, regime = collapse_rating(best)
        summary.append({"string": s.name, "shoe_ft": s.shoe, "selected": best.label,
                        "burst_rating_psi": burst_rating(best),
                        "collapse_rating_psi": coll, "collapse_regime": regime,
                        "body_yield_klbf": body_yield(best) / 1000,
                        **{f"min_sf_{k}": v for k, v in m.items()}})
    return pd.DataFrame(summary)
