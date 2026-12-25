# Wave 6 Head-to-Head Market Parity Benchmarks

All measurements below were recorded on Apple M5 macOS under laptop-safe guardrails (`<= 50%` CPU thread cap, `<= 50%` RAM cap, `50 ms` GPU batch cap) using `/usr/bin/time -l` via `scripts/benchmark_market_parity.py`. Raw outputs and the comparison chart are written to `runs/flagships/market_parity.json` and `runs/flagships/wave6_market_parity.png`.

## Binary Footprint Comparison

| Tool | Role | Binary Size (MB) |
| :--- | :--- | ---: |
| `blood-sim` (`crucible`) | Pure-Blood 3D FEA solver | 2.04 |
| `blood-sim` (`bloodcfd`) | Pure-Blood 3D CFD + Metal GPU LBM | 0.88 |
| `blood-sim` (`anvil`) | Pure-Blood STEP/STL/BL mesher | 0.80 |
| `blood-sim` (`blood-sim`) | Unified orchestrator + FSI/CHT | 0.43 |
| `crucible-fea` (`crucible`) | Reference FEA solver | 2.08 |
| `vortex-cfd` (`vortex`) | Reference Rust CFD solver | 4.44 |
| `SU2_CFD` (`v8.4.0`) | Open-source C++ CFD suite | 15.75 |

## Solver Runtime & Memory Comparison

| Benchmark | Tool | Configuration | Wall Time (s) | Peak RSS (MB) | Observed Result |
| :--- | :--- | :--- | ---: | ---: | :--- |
| 3D Linear Static FEA | `blood-sim` (`crucible`) | `benchmarks/beam_static.json`, 205,920 DOF (`Tet10` / `Hex8`) | 8.0035 | 661.84 | `verdict: verified` |
| 3D Cantilever Static FEA | `crucible-fea` | `bench cantilever_3d --nx 24` | 0.1044 | 26.23 | `status: ok` |
| 3D Metal GPU LBM (WMLES) | `blood-sim` (`blood_gpu_lbm_metal`) | `64x64x64` (`262,144` cells), 100 steps, `--obstacle` | 0.0811 | 79.70 | `603.59 MLUPS` (`43.431 ms` kernel, Apple M5) |
| 3D SA RANS CFD (CPU) | `blood-sim` (`bloodcfd`) | `24x12x8` (`2,304` cells), 40 steps, Spalart-Allmaras | 0.3980 | 10.09 | `verdict: verified` (`12.210`) |
| 2D CPU LBM Bench | `vortex-cfd` (`vortex`) | `64x64x1` (`4,096` cells), 300 steps (`rayon`) | 0.0286 | 7.20 | `61.44 MLUPS` (`20 ms`) |
| 3D Euler CFD | `SU2_CFD` (`v8.4.0`) | `10x5x5` `anvil` SU2 box mesh, JST, 20 iters, 3 threads | 0.0661 | 10.93 | `Exit Success (SU2_CFD)` |

## Key Takeaways

1. **Compact Native Footprint**: All four `blood-sim` binaries combined total `4.15 MB`, which is smaller than `vortex-cfd` (`4.44 MB`) alone and `3.8x` smaller than `SU2_CFD` (`15.75 MB`).
2. **GPU LBM Throughput**: Moving from AoS (`379.66 MLUPS`) to coalesced SoA WMLES (`603.59` to `630.62 MLUPS` on Apple M5) delivers roughly `10x` higher cell-update throughput than the CPU `rayon` LBM baseline (`61.44 MLUPS`) while staying under `80 MB` peak RSS.
3. **Full-Scale 3D FEA & CFD Interoperability**: `blood-sim` solves a 205,920-DOF 3D static case in `8.00 s` under `662 MB` RSS with fail-closed verification, and `anvil` exports `.su2` meshes directly consumable by `SU2_CFD`.
