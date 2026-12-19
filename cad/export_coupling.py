"""
Parametric 3D model of a 7 in API casing coupling, exported for FEA in Autodesk Fusion.

Geometry (simplified API 8-round long-thread coupling):
    * OD 7.656 in, length 10.0 in
    * Tapered threaded bore from each end, taper 1:16 on diameter (3/4 in per ft)
    * Threads modelled as axisymmetric 8-per-inch V-grooves (not a true helix).
      This keeps the stress concentration at the thread roots while making the
      model light and easy to mesh.

Outputs (in this folder):
    coupling_7in.step   solid for Fusion / any CAD-FEA package
    coupling_7in.stl    mesh for 3D printing or viewers
    coupling_mesh.npz   vertices/triangles used by the Streamlit 3D viewer

Run:  python cad/export_coupling.py
Requires:  pip install cadquery
"""

from pathlib import Path

import cadquery as cq
import numpy as np

HERE = Path(__file__).resolve().parent

# ---- parameters (inches) -------------------------------------------------------
OD = 7.656            # coupling outside diameter
LENGTH = 10.0         # coupling length
BORE_FACE = 7.040     # thread pitch-diameter at the coupling face
TAPER = 1 / 16        # change in diameter per unit length
THREAD_LEN = 4.5      # threaded length from each face
TPI = 8               # threads per inch (8-round)
THREAD_H = 0.0556     # half of the 8-round thread height, as groove depth
CHAMFER = 0.06


def inner_profile():
    """(r, z) points of the threaded bore from z = 0 to LENGTH (one half mirrored)."""
    pitch = 1.0 / TPI
    n = int(THREAD_LEN * TPI)
    pts = []
    for k in range(n + 1):
        z = k * pitch
        r_mean = (BORE_FACE - TAPER * z) / 2
        pts.append((r_mean, z))                                   # crest
        if k < n:
            z_root = z + pitch / 2
            r_root = (BORE_FACE - TAPER * z_root) / 2 + THREAD_H   # groove into the coupling
            pts.append((r_root, z_root))
    r_mid = pts[-1][0]
    half = pts + [(r_mid, LENGTH / 2)]
    other = [(r, LENGTH - z) for r, z in reversed(half[:-1])]
    return half + other


def build_coupling():
    ro = OD / 2
    inner = inner_profile()
    profile = [(ro, 0.0), (ro, LENGTH)] + list(reversed(inner))
    # close the polygon from the bore back to the outer face at z = 0
    wp = cq.Workplane("XZ").polyline(profile).close()
    solid = wp.revolve(360, (0, 0, 0), (0, 1, 0))
    try:
        solid = solid.faces("not(|Z or %CYLINDER)").edges().chamfer(CHAMFER)
    except Exception:
        pass   # chamfer is cosmetic
    return solid


def main():
    part = build_coupling()
    cq.exporters.export(part, str(HERE / "coupling_7in.step"))
    cq.exporters.export(part, str(HERE / "coupling_7in.stl"), tolerance=0.01, angularTolerance=0.1)
    verts, tris = part.val().tessellate(0.02, 0.2)
    v = np.array([(p.x, p.y, p.z) for p in verts])
    t = np.array(tris)
    np.savez_compressed(HERE / "coupling_mesh.npz", vertices=v, triangles=t)
    bb = part.val().BoundingBox()
    print(f"Coupling exported: {bb.xlen:.3f} x {bb.ylen:.3f} x {bb.zlen:.3f} in, "
          f"volume {part.val().Volume():.1f} in^3, {len(t)} triangles")


if __name__ == "__main__":
    main()
