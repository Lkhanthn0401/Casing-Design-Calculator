# Casing Design & Integrity Calculator

A Python casing design tool for a 4-string HPHT well. It applies **API TR 5C3** burst, collapse and tension ratings and a triaxial von Mises check to worst-case load cases, **automatically picks the cheapest casing that passes**, and exports a **parametric 3D casing coupling** (STEP) for FEA in Autodesk Fusion.

![Casing program](figures/casing_program.png)

## Why this matters

Casing is what keeps a well from collapsing, bursting or leaking for its whole life, and it is one of the biggest costs in a well. Each string must survive the worst thing that can happen to it:
- a **gas kick** filling the casing from the bottom (burst),
- the casing being **emptied** by lost circulation or depletion (collapse),
- its own **weight** while running in (tension),
- all of these **at the same time** (triaxial).

The aim is the lightest, cheapest pipe that still passes every check.

## What it does

| Part | Method |
|---|---|
| Burst rating | API internal yield (Barlow with 12.5% wall tolerance) |
| Collapse rating | API TR 5C3 four-regime formula (yield, plastic, transition, elastic) chosen by D/t |
| Tension rating | Pipe body yield strength |
| Triaxial | Von Mises at the bore from the Lamé thick-wall equations plus axial stress |
| Load cases | Gas kick to surface (capped by shoe fracture), tubing leak, lost circulation / partial evacuation, full evacuation, running weight |
| Selection | Searches a catalogue of API 5CT weights and grades; picks the lowest cost index (weight × grade factor) that meets every design factor |
| CAD | Parametric 7 in coupling with a 1:16 taper and 8-round thread grooves, exported to STEP and STL with CadQuery |
| Dashboard | Streamlit: program summary, load-vs-rating plots per string, rating calculator, 3D coupling viewer with STEP download |

Minimum design factors: **burst 1.10, collapse 1.00, tension 1.60, triaxial 1.25** (adjustable in the app).

## Results

| String | Shoe | Selected | Min SF burst | Min SF collapse | Min SF tension | Min SF triaxial |
|---|---|---|---|---|---|---|
| Surface 20 in | 1,500 ft | 20" 94# J55 | 2.51 | 2.33 | 12.2 | 3.13 |
| Intermediate 13-3/8 in | 5,000 ft | 13-3/8" 68# N80 | 1.56 | 1.34 | 5.35 | 1.97 |
| Intermediate 9-5/8 in | 11,000 ft | 9-5/8" 47# P110 | 1.15 | 1.18 | 3.57 | 1.43 |
| Production 7 in | 15,000 ft | 7" 35# P110 | 1.26 | 1.04 | 2.82 | 1.46 |

- **Burst near the surface drives the intermediate strings.** In a gas kick, gas is light, so surface pressure stays almost as high as reservoir pressure, while the backing fluid outside is weakest at the top. The lighter 9-5/8" 43.5# P110 fails there, so the tool picks 47#.
- **13-3/8" 68# J55 misses by 2%.** Its burst safety factor is 1.08 against 1.10, so the tool upgrades the grade to N80 rather than the weight.
- **Collapse governs the HPHT production string.** Full evacuation against 16 ppg mud at 15,000 ft is 12,480 psi, so the 7" needs 35# P110 (13,030 psi collapse resistance, SF 1.04).
- **Tension is never critical** in this vertical well (minimum SF 2.8), which is typical. It matters more in deep or deviated wells.

![Load envelopes](figures/load_envelopes.png)

![Safety factors](figures/safety_factors.png)

## Coupling CAD and FEA

![Coupling](figures/coupling.png)

`cad/export_coupling.py` builds the coupling from parameters (OD 7.656 in, length 10 in, 1:16 taper, 8 threads/in) and exports:
- `cad/coupling_7in.step`: open in **Autodesk Fusion → Simulation → Static Stress**
- `cad/coupling_7in.stl`: mesh for viewers or 3D printing

**FEA load case** (7 in coupling at surface, worst combined load from the design):
- Internal pressure on the threaded bore: **10,590 psi** (tubing-leak burst case)
- Axial tension: **397 klbf** (buoyed string weight)
- Material: P110 (yield 110,000 psi)

The threads are modelled as axisymmetric grooves rather than a true helix. This keeps the stress concentration at the thread roots while keeping the mesh light.

## Physics verification

| Test | Benchmark |
|---|---|
| Burst and collapse for 10 API sizes (20", 13-3/8", 9-5/8", 7"; J55 to P110) | Published API 5CT tables, within 1% (collapse) and 0.5% (burst) |
| Collapse regime | Correct regime (elastic, transition, plastic) for every table entry |
| D/t regime limits for 80 ksi | API TR 5C3: 13.38 / 22.47 / 31.02 |
| Collapse curve | Continuous across the regime boundaries |
| 7" 29# P110 body yield | 929,000 lbf (API table) |
| Von Mises | Reduces to axial stress with no pressure; matches Barlow hoop stress for a thin wall |
| Design | Every selected string meets all four design factors; weaker pipe gives lower safety factors |

```
python -m pytest -v      →  18 passed
```

## How to run

```bash
pip install -r requirements.txt
python -m pytest -v                 # physics checks
streamlit run app.py                # dashboard
python make_figures.py              # README figures

pip install -r requirements-cad.txt # optional, for the CAD export
python cad/export_coupling.py       # rebuild the STEP / STL coupling
```

## Project structure

```
├── app.py                    Streamlit dashboard
├── make_figures.py           README figures
├── src/
│   ├── api5c3.py             API TR 5C3 ratings, von Mises, catalogue
│   └── design.py             pressure profile, load cases, safety factors, selection
├── cad/
│   ├── export_coupling.py    parametric CadQuery coupling → STEP / STL
│   ├── render_coupling.py    README image
│   └── coupling_7in.step
└── tests/test_casing.py      physics benchmarks
```

## Limitations

- Simplified working-stress load cases. A full design would add cementing, injection, temperature-induced axial loads, wear and corrosion.
- Uses uniaxial API ratings. Biaxial collapse reduction under tension, and API TR 5C3 ductile-rupture burst, are not applied.
- One weight and grade per string. No tapered strings.
- The pressure profile, mud weights and cost factors are illustrative.

## Next steps

- [ ] Biaxial collapse (collapse reduced by tension) and temperature loads for HPHT
- [ ] Tapered strings: heavier pipe only where loads are highest
- [ ] Run the Fusion FEA and compare the peak thread-root stress with the 110 ksi yield strength

## Author

Lakshmi Khanthn, Mechanical Engineering, Universiti Teknologi PETRONAS

## License

MIT
