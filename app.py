"""
Casing Design & Integrity Calculator — Streamlit dashboard.
Run:  streamlit run app.py
"""

from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.api5c3 import (GRADE_YIELD, Casing, body_yield, burst_rating, candidates,
                        collapse_rating)
from src.design import (DESIGN_FACTORS, default_program, evaluate, frac_gradient_ppg,
                        load_profile, min_safety_factors, pore_pressure_ppg, select_casing)

st.set_page_config(page_title="Casing Design Calculator", layout="wide")
st.title("Casing Design & Integrity Calculator")
st.caption("API TR 5C3 burst / collapse / tension · triaxial von Mises · "
           "4-string HPHT casing program · parametric coupling CAD for FEA")

with st.sidebar:
    st.header("Design factors")
    factors = {
        "burst": st.number_input("Burst", 1.0, 2.0, DESIGN_FACTORS["burst"], 0.05),
        "collapse": st.number_input("Collapse", 0.8, 2.0, DESIGN_FACTORS["collapse"], 0.05),
        "tension": st.number_input("Tension", 1.0, 3.0, DESIGN_FACTORS["tension"], 0.05),
        "triaxial": st.number_input("Triaxial", 1.0, 2.0, DESIGN_FACTORS["triaxial"], 0.05),
    }

program = default_program()
tab1, tab2, tab3, tab4 = st.tabs(["Casing program", "String analysis",
                                  "Rating calculator", "Coupling CAD / FEA"])

# ---------------------------------------------------------------- tab 1
with tab1:
    rows = []
    for s in program:
        best, _ = select_casing(s, factors)
        if best is None:
            rows.append({"String": s.name, "Shoe (ft)": s.shoe, "Selected": "none passes"})
            continue
        m = min_safety_factors(evaluate(s, best))
        rows.append({"String": s.name, "Shoe (ft)": s.shoe, "Selected": best.label,
                     "Burst rating (psi)": round(burst_rating(best)),
                     "Collapse rating (psi)": round(collapse_rating(best)[0]),
                     **{f"SF {k}": round(v, 2) for k, v in m.items()}})
    st.dataframe(pd.DataFrame(rows), width="stretch")
    z = np.linspace(0, 15000, 300)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=pore_pressure_ppg(z), y=z, name="Pore pressure", line=dict(color="crimson")))
    fig.add_trace(go.Scatter(x=frac_gradient_ppg(z), y=z, name="Fracture gradient", line=dict(color="royalblue")))
    top = 0
    for s in program:
        fig.add_trace(go.Scatter(x=[s.mud_ppg, s.mud_ppg], y=[top, s.shoe], mode="lines",
                                 line=dict(color="gray", width=8), opacity=0.5,
                                 name=f"Mud {s.mud_ppg} ppg → {s.name}"))
        fig.add_hline(y=s.shoe, line_dash="dot", annotation_text=f"{s.name} shoe")
        top = s.shoe
    fig.update_yaxes(autorange="reversed", title="TVD (ft)")
    fig.update_xaxes(title="Equivalent mud weight (ppg)")
    fig.update_layout(height=600)
    st.plotly_chart(fig, width="stretch")

# ---------------------------------------------------------------- tab 2
with tab2:
    s = program[st.selectbox("Casing string", range(len(program)),
                             format_func=lambda i: program[i].name, index=2)]
    best, table = select_casing(s, factors)
    options = [c.label for c in candidates(s.od)]
    default = options.index(best.label) if best is not None else 0
    choice = st.selectbox("Casing to check", options, index=default)
    c = candidates(s.od)[options.index(choice)]
    ev = evaluate(s, c)
    m = min_safety_factors(ev)
    cols = st.columns(4)
    for col, k in zip(cols, ["burst", "collapse", "tension", "triaxial"]):
        ok = m[k] >= factors[k]
        col.metric(f"Min SF {k}", f"{m[k]:.2f}", f"needs {factors[k]:.2f}",
                   delta_color="normal" if ok else "inverse")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=ev.net_burst, y=ev.depth_ft, name="Net burst load"))
    fig.add_trace(go.Scatter(x=ev.net_collapse, y=ev.depth_ft, name="Net collapse load"))
    fig.add_vline(x=burst_rating(c), line_color="blue", line_dash="dash",
                  annotation_text=f"Burst rating {burst_rating(c):,.0f}")
    fig.add_vline(x=collapse_rating(c)[0], line_color="red", line_dash="dash",
                  annotation_text=f"Collapse rating {collapse_rating(c)[0]:,.0f}",
                  annotation_position="bottom right")
    fig.update_yaxes(autorange="reversed", title="TVD (ft)")
    fig.update_xaxes(title="Pressure (psi)")
    fig.update_layout(height=550)
    st.plotly_chart(fig, width="stretch")
    st.markdown("**All catalogue options, cheapest first** (cost index = weight × grade factor):")
    st.dataframe(table.round(2), width="stretch")

# ---------------------------------------------------------------- tab 3
with tab3:
    c1, c2, c3 = st.columns(3)
    od = c1.number_input("OD (in)", 2.0, 30.0, 9.625, 0.125)
    wall = c2.number_input("Wall thickness (in)", 0.1, 1.5, 0.472, 0.001, format="%.3f")
    grade = c3.selectbox("Grade", list(GRADE_YIELD), index=list(GRADE_YIELD).index("P110"))
    cc = Casing(od, 0.0, wall, grade)
    coll, regime = collapse_rating(cc)
    r1, r2, r3, r4 = st.columns(4)
    r1.metric("D/t", f"{cc.dt:.2f}")
    r2.metric("Burst (internal yield)", f"{burst_rating(cc):,.0f} psi")
    r3.metric("Collapse", f"{coll:,.0f} psi", regime)
    r4.metric("Pipe body yield", f"{body_yield(cc) / 1000:,.0f} klbf")
    dts = np.linspace(8, 60, 400)
    curve = [collapse_rating(Casing(10.0, 0, 10.0 / d, grade))[0] for d in dts]
    fig = go.Figure(go.Scatter(x=dts, y=curve, name=f"{grade} collapse"))
    fig.add_trace(go.Scatter(x=[cc.dt], y=[coll], mode="markers", marker=dict(size=12, color="red"),
                             name="This pipe"))
    fig.update_yaxes(type="log", title="Collapse resistance (psi)")
    fig.update_xaxes(title="D/t")
    fig.update_layout(height=420, title="API collapse curve: yield → plastic → transition → elastic")
    st.plotly_chart(fig, width="stretch")

# ---------------------------------------------------------------- tab 4
with tab4:
    mesh_file = Path("cad/coupling_mesh.npz")
    step_file = Path("cad/coupling_7in.step")
    if mesh_file.exists():
        mesh = np.load(mesh_file)
        v, t = mesh["vertices"], mesh["triangles"]
        fig = go.Figure(go.Mesh3d(x=v[:, 0], y=v[:, 1], z=v[:, 2], i=t[:, 0], j=t[:, 1], k=t[:, 2],
                                  color="lightsteelblue", flatshading=True))
        fig.update_layout(height=550, scene=dict(aspectmode="data"))
        st.plotly_chart(fig, width="stretch")
    else:
        st.info("Run `python cad/export_coupling.py` to generate the coupling model.")
    if step_file.exists():
        st.download_button("Download coupling STEP for Fusion FEA", step_file.read_bytes(),
                           file_name="coupling_7in.step")
    prod = program[3]
    best7, _ = select_casing(prod, factors)
    lp = load_profile(prod)
    tension_top = best7.weight * (1 - prod.mud_ppg / 65.5) * prod.shoe if best7 else 0
    st.markdown(f"""
**FEA load case for the 7 in coupling at surface (worst combined load)**
* Internal pressure on the threaded bore: **{lp.p_in_burst.iloc[0]:,.0f} psi** (tubing-leak burst case)
* Axial tension: **{tension_top / 1000:,.0f} klbf** (buoyed weight of the string)
* Material: P110, minimum yield 110,000 psi

In Fusion: *Simulation → Static Stress*, apply the pressure to the bore faces, fix one end face,
apply the tension to the other, then compare peak von Mises with 110 ksi. Expect the highest stress
at the root of the last engaged thread.""")
