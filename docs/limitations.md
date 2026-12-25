# Crucible Known Limitations Register

Status: initial register for the first verified slice. Date: 2026-12-24.

Every sign-off pack references this register by path and content hash. An
entry is removed only when the corresponding benchmark and verification
evidence ship and the contract capability is promoted.

## Model and physics limitations (first release)

| Id | Limitation | Scope impact | Planned resolution |
|---|---|---|---|
| L-001 | Small-strain linear elasticity only | Large deflections, compliant mechanisms and follower loads are out of scope | Nonlinear round (Total Lagrangian) |
| L-002 | Isotropic linear elastic materials only | Orthotropic and composite laminates are out of scope | Composites round |
| L-003 | Steady heat conduction only; no transient or thermal capacity effects | Heating and cooling transients are out of scope | Transient and dynamics round |
| L-010 | No contact, tied, bolted or thermal-contact interfaces | Assemblies with touching parts or bolted joints are out of scope | Contact round |
| L-011 | No shells, beams or axisymmetric elements; no T20, H20 or wedge elements | Thin-walled structures and axisymmetric bodies are out of scope | Element extension rounds with patch tests |
| L-012 | No gravity, body force or centrifugal load | Self-weight and rotating parts are out of scope | Load extension round |
| L-013 | No temperature-dependent material properties or phase change | High-gradient thermal cases with property drift are out of scope | Material model round |
| L-014 | No plasticity, creep or damage | Yield and permanent deformation are out of scope | Plasticity round |
| L-020 | No fatigue or durability metrics | Infinite-life and SN margins are out of scope | Fatigue round |
| L-021 | No buckling, harmonic or transient dynamics | Stability and vibration are out of scope | Buckling and dynamics rounds |
| L-022 | No mesh adaptation or refinement inside Crucible | Refined meshes must be generated externally and passed in | `anvil` integration round |
| L-023 | No exchange coupling import in this release | One-way FSI and CHT mapping are out of scope | Exchange round with `blood-cfd` |
| L-024 | 2D formulations require a constant thickness and Q4 or Q8 elements | Variable-thickness plates are out of scope | Shell and plate round |
| L-025 | H8 standard formulation may exhibit shear locking in bending | Bending results on coarse H8 meshes may be stiff | Incompatible modes or enhanced assumed strain if benchmarks require |
| L-026 | Temperatures in thermal analysis are absolute Kelvin only | Gauge temperatures and Celsius inputs are rejected | No change planned; convert at authoring |

## Solver and numerical limitations

| Id | Limitation | Scope impact | Planned resolution |
|---|---|---|---|
| L-030 | Direct solver fill and memory grow with 3D mesh size | Large 3D systems depend on iterative AMG or optional FFI backends | AMG tuning and optional CHOLMOD or MUMPS rounds |
| L-031 | Iterative convergence depends on conditioning and mesh quality | Ill-conditioned models can fail the convergence check closed | Preconditioner improvements gated by benchmarks |
| L-032 | Radiation solve uses a local surface-to-environment exchange only | Radiation between facing surfaces and view factors are out of scope | View-factor or enclosure model round |
| L-033 | No contact conductance path for thermal interfaces | Bolted interface conductance belongs to the contact round | Contact round |
| L-034 | Planning estimates are conservative and may refuse a run that would fit | Large cases may need explicit approval or a raised budget | Better symbolic estimates from measured data |

## Evidence and platform limitations

| Id | Limitation | Scope impact | Planned resolution |
|---|---|---|---|
| L-040 | Determinism is claimed for the same build, backend and platform, independent of thread count | Cross-platform bit identity is not claimed | Documented in the sign-off record |
| L-041 | Solution verification uses analytical, manufactured and NAFEMS benchmarks | No experimental validation claim is made | Validation round with published test data when available |
| L-042 | Cross-solver code-to-code comparison is not part of the release gate | Parity with commercial codes is not claimed | Optional benchmark round |
| L-043 | macOS arm64 and Linux only | Windows is unsupported | Later platform round |
| L-044 | Optional FFI backends are validated only when their libraries are present | Results can differ in hash between backends | Backend identity recorded in every sign-off pack |
| L-045 | Blood 0.0.22 is a pre-alpha compiler | Toolchain upgrades can require code changes | Pinned toolchain and deliberate upgrades |
| L-046 | No experimental validation data exists for the case studies | Results are solution-verified only | Explicit validation round |

## Implementation limitations of the first build

| Id | Limitation | Scope impact | Planned resolution |
|---|---|---|---|
| L-047 | Assembly and iterative solve are single-threaded in this build | Thread count does not speed up a run yet | Deterministic parallel assembly and threaded PCG round |
| L-048 | Built-in V&V has two Q4 benchmarks only | NAFEMS, T10/Q8/H8 and convergence-order evidence are not yet release gates | Benchmark suite expansion round |
| L-049 | Direct solve is dense Cholesky up to 800 free DOF; no sparse LDLt or AMG | Large cases use PCG IC(0) with Jacobi fallback | Sparse direct and AMG round |
| L-050 | No optional FFI accelerators are wired | Performance relies on pure Blood only | FFI backend seam round |
| L-051 | No v1 job converter, parameterized sweep overrides or drift detection in this build | Existing FEA-studies jobs need manual translation | Migration and tooling round |
| L-052 | JSON unknown keys are not rejected by the decoder | Agent-authored JSON can carry ignored extra fields | Strict JSON validation round |
