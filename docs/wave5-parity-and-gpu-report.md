# Wave 5 Metal GPU, Curvature-Adaptive STEP, and V&V Report

Date: 2026-12-25. Host: macOS arm64, Apple M5 GPU, 16 GB unified RAM, 10 CPU
cores, `laptop_safe` guard profile (`5734 MB` single-job RAM cap, `3` thread cap,
`2867 MB` GPU VRAM cap, `50 ms` GPU batch cap).

## 1. Live Apple Silicon Metal GPU D3Q19 LBM (`packages/gpu`, `bloodcfd`)

| Benchmark | Grid | Steps | Elapsed (ms) | Throughput (MLUPS) | Max RSS | Total Mass |
|---|---|---|---|---|---|---|
| `blood_gpu_lbm_metal` | `64 x 64 x 64` (262,144 cells) | 100 | **69.047 ms** | **379.66 MLUPS** | **79.8 MB** | 262143.968750 |
| `blood_gpu_lbm_metal` | `128 x 64 x 64` (524,288 cells) | 50 | **140.123 ms** | **187.08 MLUPS** | **145.0 MB** | 524287.937500 |
| `bloodcfd run --mode lbm_3d` | `64 x 32 x 32` (65,536 cells) | 50 | **< 20 ms** | **215.08 MLUPS** | **< 80 MB** | 65535.992188 |

## 2. Curvature-Adaptive STEP Meshing & Flagships (`anvil`, `runs/flagships/`)

Adding `Mesh.MeshSizeFromCurvature 12`, `-clmin`, `Mesh.Optimize 1`, and
`Mesh.OptimizeNetgen 1` to `anvil` boosted `coldplate_v1_serpentine_fluid.step`
(`--size 3.0 --order 1`) minimum scaled Jacobian from `0.0876` to `0.1430` (+63%)
and improved max aspect ratio from `4.529` to `3.602` (-20%).

Refreshed flagship CAD runs (`python3 scripts/run_flagships.py`):

| Flagship | Nodes | 3D Tets | Mesh Time | Max RSS |
|---|---|---|---|---|
| 01 Cold Plate (`coldplate_v1_serpentine_fluid.step`) | 11,177 | 40,372 | 1.68 s | 137.19 MB |
| 02 QDD Actuator (`qdd_v2_high_cooling_light_assembly.step`) | 86,293 | 259,610 | 44.40 s | 401.31 MB |
| 03 Humanoid Hand (`palm_frame_revD.step`) | 11,698 | 42,536 | 2.85 s | 161.95 MB |
| 04 Rear Wing (`v1_swept_baseline_cfd_wall_clean.step`) | 4,346 | 12,559 | 2.87 s | 162.98 MB |
| 05 Rocket TCA (`tca_sector_30deg.step`) | 50,351 | 172,341 | 16.57 s | 374.75 MB |

## 3. Expanded V&V Packs & CLI Multiphysics

- `crucible vv --run`: **8/8 passed** (added `vv_thermal_h8_3d_conduction` at exact `10000.0 W/m2` and ASME V&V 20 `vv_static_gci_convergence` at `gci_fine = 0.00765 <= 0.05`).
- `bloodcfd vv --run`: **3/3 passed** (`vv_cfd_rans_sa_channel_3d`, `vv_cfd_cht_fluid_solid_3d`, `vv_cfd_compressible_hllc_3d`).
- CLI 3D multiphysics modes: `crucible` supports `modal_3d` and `thermoelastic_3d` in JSON cases; `bloodcfd` supports `rans_3d`, `cht_3d`, `compressible_3d`, and live Metal GPU `lbm_3d`.
- Full test suite (`sh scripts/verify.sh`): **102/102** Blood tests and **28/28** integration checks pass.
