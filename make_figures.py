"""Generate README figures and print the numbers quoted in README.md.  Run: python make_figures.py"""

import matplotlib.pyplot as plt
import numpy as np

from src.api5c3 import Casing, burst_rating, collapse_rating
from src.design import (DESIGN_FACTORS, default_program, design_program, evaluate,
                        frac_gradient_ppg, load_profile, pore_pressure_ppg, select_casing)

prog = default_program()
summary = design_program(prog)
print(summary.round(2).to_string())

# 1. Well schematic with pore pressure / fracture gradient / mud weights
z = np.linspace(0, 15000, 300)
fig, (ax0, ax1) = plt.subplots(1, 2, figsize=(12, 7), gridspec_kw={"width_ratios": [1, 1.4]}, sharey=True)
for s, row in zip(prog, summary.itertuples()):
    half = s.od / 2
    ax0.plot([-half, -half], [0, s.shoe], color="k", lw=2)
    ax0.plot([half, half], [0, s.shoe], color="k", lw=2)
    ax0.plot([-half - 0.6, -half], [s.shoe, s.shoe], color="k", lw=2)
    ax0.plot([half, half + 0.6], [s.shoe, s.shoe], color="k", lw=2)
    ax0.plot([half + 0.6, 11], [s.shoe, s.shoe], color="gray", lw=0.6, ls=":")
    ax0.text(11.3, s.shoe, f"{row.selected}\nshoe {s.shoe:,.0f} ft", va="center", fontsize=8)
ax0.set_xlim(-12, 24); ax0.set_xticks([])
ax0.set_ylabel("TVD (ft)"); ax0.set_title("Casing program (auto-selected)")
ax1.plot(pore_pressure_ppg(z), z, color="crimson", lw=2, label="Pore pressure")
ax1.plot(frac_gradient_ppg(z), z, color="royalblue", lw=2, label="Fracture gradient")
top = 0
for s in prog:
    ax1.plot([s.mud_ppg, s.mud_ppg], [top, s.shoe], color="gray", lw=4, alpha=0.6)
    top = s.shoe
ax1.plot([], [], color="gray", lw=4, alpha=0.6, label="Mud weight per section")
ax1.invert_yaxis(); ax1.set_xlabel("Equivalent mud weight (ppg)")
ax1.set_title("HPHT pressure profile"); ax1.grid(alpha=0.3); ax1.legend(loc="lower left")
fig.tight_layout(); fig.savefig("figures/casing_program.png", dpi=150)

# 2. Load envelopes vs ratings for the 9-5/8 in string: selected vs a lighter option
s = prog[2]
best, table = select_casing(s)
light = Casing(9.625, 43.5, 0.435, "P110")
lp = load_profile(s)
fig, axes = plt.subplots(1, 2, figsize=(12, 6.5), sharey=True)
for ax, kind in zip(axes, ["burst", "collapse"]):
    load = lp[f"net_{kind}"]
    ax.plot(load, lp.depth_ft, color="k", lw=2.5, label=f"Net {kind} load")
    ax.plot(load * DESIGN_FACTORS[kind], lp.depth_ft, "k--", lw=1, label=f"Load × design factor {DESIGN_FACTORS[kind]}")
    for c, col in [(best, "green"), (light, "red")]:
        rating = burst_rating(c) if kind == "burst" else collapse_rating(c)[0]
        ax.axvline(rating, color=col, lw=2, label=f"{c.label} rating {rating:,.0f} psi")
    ax.set_xlabel("Pressure (psi)"); ax.set_title(f"{kind.capitalize()}: {s.name}")
    ax.grid(alpha=0.3); ax.legend(fontsize=8, loc="lower left")
axes[0].invert_yaxis(); axes[0].set_ylabel("TVD (ft)")
fig.tight_layout(); fig.savefig("figures/load_envelopes.png", dpi=150)
print("9-5/8 options:\n", table.head(8).round(2).to_string())

# 3. Minimum safety factors per string vs design factors
fig, ax = plt.subplots(figsize=(10, 4.5))
keys = list(DESIGN_FACTORS)
x = np.arange(len(summary))
for i, k in enumerate(keys):
    vals = summary[f"min_sf_{k}"].clip(upper=4)
    ax.bar(x + (i - 1.5) * 0.2, vals, 0.2, label=f"{k} (min {DESIGN_FACTORS[k]})")
ax.axhline(1.0, color="k", lw=0.8)
ax.set_xticks(x, [f"{a}\n{b}" for a, b in zip(summary.string, summary.selected)], fontsize=8)
ax.set_ylabel("Minimum safety factor (capped at 4)")
ax.set_title("Every string meets the burst, collapse, tension and triaxial design factors")
ax.legend(fontsize=8, ncol=4, loc="upper right"); ax.grid(axis="y", alpha=0.3)
fig.tight_layout(); fig.savefig("figures/safety_factors.png", dpi=150)
