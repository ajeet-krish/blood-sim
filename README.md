# blood-sim

Agent-first simulation workspace written in Blood: finite element analysis
(`crucible`), computational fluid dynamics (`bloodcfd`, scaffold) and
CAD-to-mesh meshing (`anvil`, scaffold), with shared packages `contract`,
`linalg`, `mesh` and `vv`.

Status: first verified Crucible v2 slice implemented and tested. The signed-off
contract is `docs/contract-v2.md`; what this build implements, and where it
differs, is recorded in `docs/implementation-status.md`.

## Quick start

```sh
export PATH="$HOME/.blood/bin:$PATH"
sh scripts/verify.sh                     # build, blood test, 17 integration checks
./build/crucible version
./build/crucible capabilities
./build/crucible vv --run
./build/crucible inspect examples/meshes/lug_bracket.msh
./build/crucible check examples/cases/lug_static.json
./build/crucible plan examples/cases/lug_static.json
./build/crucible run examples/cases/lug_static.json --out runs/lug
./build/crucible result runs/lug
./build/crucible report runs/lug
```

Build the binary: `blood build crucible.main -o ./build/crucible`. Toolchain:
Blood 0.0.22 pinned in `workspace.blood`.

## What Crucible does in this release

- Linear static structural analysis: 3D T10/H8 and 2D Q4/Q8, plane stress or
  plane strain, nodal forces, pressure, traction, constraints, reactions,
  von Mises stress.
- Steady thermal analysis: multi-material conduction, volumetric heat
  generation, prescribed temperature, boundary heat flux, convection and
  nonlinear radiation.
- Compact JSON contract with fail-closed mandatory checks, structured errors,
  policy-driven approval (auto, confirm, blocked), deterministic sign-off pack,
  VTU field export, zero-dependency PNG plots and HTML/Markdown reports.
- MCP stdio server, batch runner, GCI helper, and typed Blood-native cases
  (`crucible.case_build` plus `examples/blood_case`).
- V&V: 26 Blood tests, 17 integration checks and two built-in Q4 benchmarks.
  A 205,632 DOF T10 cantilever solves verified in 15.5 s and 1.71 GB RSS on an
  Apple Silicon laptop (`docs/verification.md`).

Physics outside this slice (modal, thermoelastic, buckling, nonlinear,
plasticity, contact, composites, fatigue, dynamics, exchange) is declared
planned in the contract and not callable yet. See `docs/limitations.md` and
`docs/implementation-status.md` before relying on any feature.

## Layout

```text
workspace.blood        workspace members and toolchain pin
crucible/              FEA library, elements, solvers, verification, CLI, MCP
packages/contract      SHA-256, units, error envelopes
packages/linalg        sparse CSR, dense Cholesky, PCG with IC(0)/Jacobi
packages/mesh          MSH 4.1 reader and physical sets
packages/vv            GCI implementation
examples/              meshes, JSON cases, and a typed Blood case package
benchmarks/            gmsh geometry and 200k DOF cantilever case
schema/                JSON Schemas for case, plan, result, signoff, errors
scripts/               verify.py and verify.sh integration checks
docs/                  contract, architecture, verification, agent usage, status
```

## Documents

- `docs/master-architecture-roadmap.md`: master architecture and phased roadmap across `crucible`, `bloodcfd`, and `anvil`.
- `docs/contract-v2.md`: signed-off Crucible v2 contract.
- `docs/architecture.md`: design and roadmap.
- `docs/verification.md`: measured evidence and open evidence gaps.
- `docs/agent-usage.md`: agent workflow and case format.
- `docs/limitations.md`: known limitations register.
- `docs/implementation-status.md`: implemented scope, deviations, next steps.
- `SKILL.md`: concise skill for coding agents.

## License

MIT.
