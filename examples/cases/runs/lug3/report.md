# Crucible result: lug_static

- Run: `lug_static-26d31a5022ef`
- Analysis: static_linear (stable)
- Contract: crucible.result.v2
- Verdict: **verified**
- Approval: auto (plan `26d31a5022ef3cafe7e183b78895b953349fd8deb77c3d3aade2e34d7e93c4b7`)
- Acceptance: pass
- V&V pack: vv-static-v2
- Fields hash: `ca90706868468b7277dac4c82fa72e50d75b919c4b772ddb92fb3bef4cc165df`
- Evidence hash: `376b52ca22b3390f00f331124f307e386fc17ccdf1b37eb4cc50ce4ed427d9f1`

## Metrics (SI)
- `max_displacement_m`: 0.0002362566046658209
- `max_von_mises_pa`: 165555275.13424298
- `min_von_mises_pa`: 6323809.05339131
- `max_reaction_force_n`: 973.9229224616834
- `strain_energy_j`: 1.218639977469912
- `external_work_j`: 1.2186399774699126

## Mandatory checks
- `boundary_resolution`: pass (value 1.0, limit 1.0 eq_true) all boundary selectors resolved and non-empty
- `mesh_validity`: pass (value 5.286843722068048e-8, limit 1e-20 ge) minimum element Jacobian determinant over Gauss points
- `material_assignment`: pass (value 1.0, limit 1.0 eq_true) every domain element assigned to exactly one material
- `linear_residual`: pass (value 6.212377484440721e-11, limit 1e-8 le) relative residual of the reduced linear system
- `solver_convergence`: pass (value 1.0, limit 1.0 eq_true) method pcg_ic0, iterations 225
- `reaction_balance`: pass (value 3.995848957744076e-12, limit 1e-6 le) global applied force and moment balance against reactions
- `equilibrium`: pass (value 1.1191998755773877e-11, limit 1e-6 le) internal nodal force balance at free degrees of freedom
- `energy_balance`: pass (value 5.466206813254986e-16, limit 1e-6 le) strain energy against external work
- `finite_values`: pass (value 1.0, limit 1.0 eq_true) all metrics, displacements and stresses are finite
- `stress_sanity`: pass (value 1.0, limit 1.0 eq_true) von Mises bounds and resting stress state checked; max 165555275.13424298 Pa, min 6323809.05339131 Pa

## Acceptance
- `max_von_mises_pa` le 503000000.0 (low 0.0, high 0.0): value 165555275.13424298, margin 337444724.865757, source: 7075-T6 yield 503 MPa

## Method and explanation
Intent: linearly elastic static response
Method: displacement finite element static analysis with pure Blood element kernels and solver pcg_ic0
Verification: mandatory checks evaluated; failed mandatory checks: none; verdict verified
- Not checked: verified_scope limits in docs/limitations.md
- Not checked: contact, plasticity, buckling, nonlinear geometry, fatigue and dynamics are not checked
- Not checked: mesh convergence of the submitted mesh is not checked by a single run
- Not checked: experimental validation is not claimed
- Do not conclude: do not use this result outside the listed stability and material scope
- Do not conclude: do not treat a verified solve as a validated design or certification
- Do not conclude: do not claim buckling, fatigue or contact safety from this run

## Limitations register
- L-001: small-strain linear elasticity only
- L-002: isotropic linear elastic materials only
- L-003: steady heat conduction only; no transient or capacity effects
- L-010: no contact, tied, bolted or thermal-contact interfaces
- L-011: no shells, beams or axisymmetric elements; no T20, H20 or wedge elements
- L-012: no gravity, body force or centrifugal load
- L-013: no temperature-dependent material properties or phase change
- L-014: no plasticity, creep or damage
- L-020: no fatigue or durability metrics
- L-021: no buckling, harmonic or transient dynamics
- L-022: no mesh adaptation or refinement inside Crucible
- L-023: no exchange coupling import in this release
- L-025: H8 standard formulation may exhibit shear locking in bending
- L-032: radiation uses local surface-to-environment exchange only

## Artifacts
- `fields.vtu` sha256 `acfcccf2bcac5c40c5b7e1d51c95713557421ec072d831c61191810ef9a2c0a7` (618876 bytes)
- `plots/displacement.png` sha256 `3ad2ea74444edfea32f894cdc28a1d773f7a89f2e51d6523107001d6f44920e8` (806948 bytes)
- `plots/von_mises.png` sha256 `84cb25be3576f0967e295e94275f610993bf5afa0376d3cc50edbec2407b2394` (806948 bytes)
