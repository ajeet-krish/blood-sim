# Crucible result: lug_static

- Run: `lug_static-420bef105d8b`
- Analysis: static_linear (stable)
- Contract: crucible.result.v2
- Verdict: **verified**
- Approval: auto (plan `420bef105d8b55428077d65e32ebf8d3344e4b65b5e68e3ea6569847bf3e72e1`)
- Acceptance: fail
- V&V pack: vv-static-v2
- Fields hash: `2440ccdddf02916a1e606ff2cf8be88490fbfe53fdc455cdb8211a61b24d2abc`
- Evidence hash: `50fc2d99af70ff3ce13e19f9140ec49cbf3b77bcbd98990e7aad696ea92d0b4b`

## Metrics (SI)
- `max_displacement_m`: 0.0028980810172339186
- `max_von_mises_pa`: 2030811374.9805996
- `min_von_mises_pa`: 77572057.72125793
- `max_reaction_force_n`: 11946.78784886431
- `strain_energy_j`: 183.37011145429943
- `external_work_j`: 183.37011145430077

## Mandatory checks
- `boundary_resolution`: pass (value 1.0, limit 1.0 eq_true) all boundary selectors resolved and non-empty
- `mesh_validity`: pass (value 5.286843722068048e-8, limit 1e-20 ge) minimum element Jacobian determinant over Gauss points
- `material_assignment`: pass (value 1.0, limit 1.0 eq_true) every domain element assigned to exactly one material
- `linear_residual`: pass (value 9.079078202856404e-11, limit 1e-8 le) relative residual of the reduced linear system
- `solver_convergence`: pass (value 1.0, limit 1.0 eq_true) method pcg_ic0, iterations 224
- `reaction_balance`: pass (value 5.69382790429348e-12, limit 1e-6 le) global applied force and moment balance against reactions
- `equilibrium`: pass (value 1.635469477795933e-11, limit 1e-6 le) internal nodal force balance at free degrees of freedom
- `energy_balance`: pass (value 7.284831386285651e-15, limit 1e-6 le) strain energy against external work
- `finite_values`: pass (value 1.0, limit 1.0 eq_true) all metrics, displacements and stresses are finite
- `stress_sanity`: pass (value 1.0, limit 1.0 eq_true) von Mises bounds and resting stress state checked; max 2030811374.9805996 Pa, min 77572057.72125793 Pa

## Acceptance
- `max_von_mises_pa` le 503000000.0 (low 0.0, high 0.0): value 2030811374.9805996, margin -1527811374.9805996, source: 7075-T6 yield 503 MPa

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
- `fields.vtu` sha256 `50ee690ea5e3c0ba356205e66637a5124bdf414d93d86b53fcd7445e8030fe1e` (620310 bytes)
- `plots/displacement.png` sha256 `3ad2ea74444edfea32f894cdc28a1d773f7a89f2e51d6523107001d6f44920e8` (806948 bytes)
- `plots/von_mises.png` sha256 `84cb25be3576f0967e295e94275f610993bf5afa0376d3cc50edbec2407b2394` (806948 bytes)
