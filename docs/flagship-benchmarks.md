# All 5 Flagship CAD Benchmarks (ParaView VTU Meshes & Plots)

Date: 2026-12-25. Host: macOS arm64, 16 GB unified RAM, 10 CPU cores,
`laptop_safe` guard profile (`5734 MB` single-job RAM cap, `3` thread cap,
`50 ms` GPU batch cap).

Reproduce all meshes, ParaView `.vtu` files, and comparison PNG plots with:

```sh
python3 scripts/run_flagships.py
```

Outputs are written under `runs/flagships/` (git-ignored) so all `.vtu` meshes
and `.png` plots stay available locally without bloating git history.

## Master Summary

| Flagship | CAD STEP Source | Nodes | 3D Tets | Mesh Time | Max RSS | CFD/FEA Benchmark | ParaView Mesh (`.vtu`) |
|---|---|---|---|---|---|---|---|
| 01 Cold Plate | `coldplate_v1_serpentine_fluid.step` | 6,938 | 23,074 | 0.72 s | 89.05 MB | `rans_3d` 0.08 s (4.02 MB), 3D CHT + contact + modal | `runs/flagships/01_coldplate/01_coldplate_mesh.vtu` |
| 02 QDD Actuator | `qdd_v2_high_cooling_light_assembly.step` | 69,308 | 195,963 | 31.60 s | 444.48 MB | `rans_3d` 0.07 s (3.97 MB), 3D CHT + modal | `runs/flagships/02_qdd_actuator/02_qdd_actuator_mesh.vtu` |
| 03 Humanoid Hand | `palm_frame_revD.step` | 5,560 | 18,481 | 0.95 s | 88.94 MB | `crucible` lug 0.30 s (32.92 MB), 3D static + modal | `runs/flagships/03_humanoid_hand/03_humanoid_hand_mesh.vtu` |
| 04 Rear Wing | `v1_swept_baseline_cfd_wall_clean.step` | 4,346 | 12,559 | 1.30 s | 90.55 MB | `lbm_3d` 0.04 s (4.78 MB), CLT + buckling | `runs/flagships/04_rear_wing/04_rear_wing_mesh.vtu` |
| 05 Rocket TCA | `tca_sector_30deg.step` | 49,226 | 170,772 | 9.33 s | 328.94 MB | `rans_3d` 0.07 s (3.78 MB), HLLC nozzle + CHT + J2 + fatigue | `runs/flagships/05_rocket_tca/05_rocket_tca_mesh.vtu` |

All 5 flagship runs stayed under **445 MB** max RSS (under 8% of the `5734 MB`
`laptop_safe` cap), with zero swaps and zero OS responsiveness impact.

## ParaView Inspection Notes

Each `<id>_mesh.vtu` contains both 3D tetrahedra (`cell_dim = 3`) and surface
triangles (`cell_dim = 2`) with `scaled_jacobian` and `aspect_ratio` cell data:

1. Open `runs/flagships/<id>/<id>_mesh.vtu` in ParaView.
2. Color by `scaled_jacobian` or `aspect_ratio`, or apply `Threshold` on `cell_dim = 3` and `Clip`/`Slice` to inspect internal channels, gears, and walls.
3. Open `runs/flagships/<id>/cfd_fields.vtu` (or `runs/flagships/03_humanoid_hand/crucible_lug/fields.vtu`) for 3D field contours.

## Engineering Plots

- Master dashboard: `runs/flagships/00_flagships_summary.png`
- Cold Plate: `runs/flagships/01_coldplate/plots/01_mesh_overview.png`, `02_solver_results.png`
- QDD Actuator: `runs/flagships/02_qdd_actuator/plots/01_mesh_overview.png`, `02_solver_results.png`
- Humanoid Hand: `runs/flagships/03_humanoid_hand/plots/01_mesh_overview.png`, `02_solver_results.png`
- Rear Wing: `runs/flagships/04_rear_wing/plots/01_mesh_overview.png`, `02_solver_results.png`
- Rocket TCA: `runs/flagships/05_rocket_tca/plots/01_mesh_overview.png`, `02_solver_results.png`
