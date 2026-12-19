"""
Casing strength ratings from API TR 5C3 / ISO 10400 (minimum performance properties).

Units: diameters and wall in inches, yield strength Yp and pressures in psi, force in lbf.

Burst (internal yield, Barlow with 12.5% wall tolerance)
    P_burst = 0.875 * 2 * Yp * t / D

Collapse: four regimes selected by the D/t ratio
    Yield       P = 2 Yp ((D/t) - 1) / (D/t)^2
    Plastic     P = Yp (A / (D/t) - B) - C
    Transition  P = Yp (F / (D/t) - G)
    Elastic     P = 46.95e6 / ((D/t) ((D/t) - 1)^2)
with the empirical constants A, B, C, F, G functions of Yp.

Pipe body yield (tension)
    F_y = Yp * pi/4 (D^2 - d^2)

Triaxial (von Mises) stress at the inner wall, Lame thick-wall solution
    s_r = -p_i
    s_t = (p_i (ro^2 + ri^2) - 2 p_o ro^2) / (ro^2 - ri^2)
    s_a = F_axial / A_s
    s_vme = sqrt(0.5 ((s_a - s_t)^2 + (s_t - s_r)^2 + (s_r - s_a)^2))
"""

from __future__ import annotations

from dataclasses import dataclass
from math import pi, sqrt

GRADE_YIELD = {"J55": 55_000, "K55": 55_000, "N80": 80_000, "L80": 80_000,
               "C90": 90_000, "T95": 95_000, "P110": 110_000, "Q125": 125_000}

# Relative cost per lb of steel (illustrative, used only to rank designs)
GRADE_COST = {"J55": 1.00, "K55": 1.00, "N80": 1.15, "L80": 1.20, "C90": 1.35,
              "T95": 1.40, "P110": 1.30, "Q125": 1.50}


@dataclass(frozen=True)
class Casing:
    od: float          # in
    weight: float      # lb/ft nominal
    wall: float        # in
    grade: str

    @property
    def id(self):
        return self.od - 2 * self.wall

    @property
    def yp(self):
        return GRADE_YIELD[self.grade]

    @property
    def dt(self):
        return self.od / self.wall

    @property
    def area(self):
        return pi / 4 * (self.od ** 2 - self.id ** 2)

    @property
    def label(self):
        return f'{self.od:g}" {self.weight:g}# {self.grade}'

    @property
    def cost_index(self):
        return self.weight * GRADE_COST[self.grade]


def burst_rating(c: Casing) -> float:
    return 0.875 * 2 * c.yp * c.wall / c.od


def collapse_constants(yp):
    a = 2.8762 + 0.10679e-5 * yp + 0.21301e-10 * yp ** 2 - 0.53132e-16 * yp ** 3
    b = 0.026233 + 0.50609e-6 * yp
    c = -465.93 + 0.030867 * yp - 0.10483e-7 * yp ** 2 + 0.36989e-13 * yp ** 3
    ba = b / a
    f = (46.95e6 * (3 * ba / (2 + ba)) ** 3) / (
        yp * (3 * ba / (2 + ba) - ba) * (1 - 3 * ba / (2 + ba)) ** 2)
    g = f * ba
    return a, b, c, f, g


def collapse_regime_limits(yp):
    """D/t boundaries between yield/plastic, plastic/transition, transition/elastic."""
    a, b, c, f, g = collapse_constants(yp)
    dt_yp = (sqrt((a - 2) ** 2 + 8 * (b + c / yp)) + (a - 2)) / (2 * (b + c / yp))
    dt_pt = yp * (a - f) / (c + yp * (b - g))
    dt_te = (2 + b / a) / (3 * b / a)
    return dt_yp, dt_pt, dt_te


def collapse_rating(c: Casing) -> tuple[float, str]:
    yp, dt = c.yp, c.dt
    a, b, cc, f, g = collapse_constants(yp)
    dt_yp, dt_pt, dt_te = collapse_regime_limits(yp)
    if dt <= dt_yp:
        return 2 * yp * (dt - 1) / dt ** 2, "yield"
    if dt <= dt_pt:
        return yp * (a / dt - b) - cc, "plastic"
    if dt <= dt_te:
        return yp * (f / dt - g), "transition"
    return 46.95e6 / (dt * (dt - 1) ** 2), "elastic"


def body_yield(c: Casing) -> float:
    return c.yp * c.area


def von_mises_inner(c: Casing, p_in: float, p_out: float, axial_force: float) -> float:
    ro, ri = c.od / 2, c.id / 2
    s_r = -p_in
    s_t = (p_in * (ro ** 2 + ri ** 2) - 2 * p_out * ro ** 2) / (ro ** 2 - ri ** 2)
    s_a = axial_force / c.area
    return sqrt(0.5 * ((s_a - s_t) ** 2 + (s_t - s_r) ** 2 + (s_r - s_a) ** 2))


# A small catalogue of common API 5CT sizes: (nominal weight lb/ft, wall in, grades made)
CATALOGUE = {
    20.0:   [(94.0, 0.438, ["J55", "K55"]), (106.5, 0.500, ["J55", "K55"]),
             (133.0, 0.635, ["J55", "K55"])],
    13.375: [(54.5, 0.380, ["J55", "K55"]), (61.0, 0.430, ["J55", "K55"]),
             (68.0, 0.480, ["J55", "K55", "N80", "L80", "P110"]),
             (72.0, 0.514, ["N80", "L80", "P110"])],
    9.625:  [(40.0, 0.395, ["J55", "K55", "N80", "L80"]), (43.5, 0.435, ["N80", "L80", "P110"]),
             (47.0, 0.472, ["N80", "L80", "P110", "Q125"]),
             (53.5, 0.545, ["N80", "L80", "P110", "Q125"])],
    7.0:    [(26.0, 0.362, ["N80", "L80", "P110"]), (29.0, 0.408, ["N80", "L80", "P110"]),
             (32.0, 0.453, ["N80", "L80", "P110"]), (35.0, 0.498, ["N80", "L80", "P110", "Q125"]),
             (38.0, 0.540, ["N80", "L80", "P110", "Q125"])],
}


def candidates(od):
    return [Casing(od, w, t, g) for (w, t, grades) in CATALOGUE[od] for g in grades]
