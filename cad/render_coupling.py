"""Render the coupling mesh and its half-section for the README.  Run: python cad/render_coupling.py"""
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

HERE = Path(__file__).resolve().parent
m = np.load(HERE / "coupling_mesh.npz")
v, t = m["vertices"], m["triangles"]

fig = plt.figure(figsize=(12, 6))
ax = fig.add_subplot(1, 2, 1, projection="3d")
# cut away a quarter so the threaded bore is visible
keep = ~((v[t].mean(axis=1)[:, 0] > 0) & (v[t].mean(axis=1)[:, 1] < 0))
tri = v[t[keep]]
normals = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
normals /= np.linalg.norm(normals, axis=1, keepdims=True) + 1e-12
shade = 0.35 + 0.65 * np.clip(normals @ np.array([0.4, -0.6, 0.7]), 0, 1)
pc = Poly3DCollection(tri, facecolors=plt.cm.Greys(0.3 + 0.6 * shade), edgecolor="none")
ax.add_collection3d(pc)
ax.set_xlim(-4.5, 4.5); ax.set_ylim(-4.5, 4.5); ax.set_zlim(0, 10)
ax.set_box_aspect((1, 1, 1.15)); ax.view_init(18, -60); ax.set_axis_off()
ax.set_title('7 in API casing coupling (quarter cut-away)')

import sys; sys.path.insert(0, str(HERE))
from export_coupling import inner_profile, OD, LENGTH
r, z = np.array(inner_profile()).T
ax2 = fig.add_subplot(1, 2, 2)
ax2.fill(np.concatenate([r, [OD / 2, OD / 2]]), np.concatenate([z, [LENGTH, 0]]), color="silver", ec="k", lw=0.6)
ax2.set_xlim(3.3, 3.9)
ax2.set_xlabel("Radius (in)"); ax2.set_ylabel("Axial position (in)")
ax2.set_title("Half-section (radial scale exaggerated):\n1:16 taper with 8-round thread grooves")
ax2.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(HERE.parent / "figures" / "coupling.png", dpi=150)
