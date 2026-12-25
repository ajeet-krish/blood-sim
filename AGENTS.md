# blood-sim workspace guide

Agent-first simulation workspace written in Blood: `crucible` (FEA),
`blood-cfd` (CFD, ported from vortex-cfd in a later round) and `anvil`
(meshing, ported from anvil-mesh in a later round), plus shared packages
`contract`, `linalg`, `mesh` and `vv`.

## Status

Specification stage. `docs/contract-v2.md`, `docs/architecture.md` and
`docs/limitations.md` are drafted for sign-off. No solver code exists yet.
Implementation follows contract sign-off.

## Toolchain

Blood 0.0.22 is installed at `~/.blood`. Add it to PATH:

```sh
export PATH="$HOME/.blood/bin:$PATH"
blood --version
```

The workspace pins `toolchain: "0.0.22"` in `workspace.blood` once packages
land. Upgrades to the pinned toolchain are deliberate and must pass the full
test suite, V&V benchmark suite and integration script.

## Commands (once packages land)

- Check, test, lint, build: `blood check`, `blood test`, `blood lint`,
  `blood build crucible.main -o build/crucible`
- V&V benchmarks: `./build/crucible vv --run`
- Integration and determinism: `sh scripts/verify.sh`

## Rules

- Follow the project conventions: no em dashes, no double hyphens, no triple
  hyphens in prose, comments or docs; CLI flags in literal command syntax are
  the exception.
- Use Blood-native mechanisms first: `@derive`, `std.json`, `std.bytes`,
  `std.tasks` scoped parallelism, `std.sync`, services and caps, `std.simd`
  after profiling, `@budget` in hot-path tests, property tests, `pkg/verify`
  model checks.
- Pure Blood solver path is mandatory and verified. Optional FFI backends
  (Accelerate BLAS, CHOLMOD, MUMPS) sit behind one seam and are never
  required to build or test.
- Solver-owned mandatory checks and thresholds are fail-closed. Cases may
  only tighten limits. A mandatory check failure exits 8 with no verified
  claim, no plots and no field outputs.
- The registry is the single source of truth for analyses, elements, checks,
  metrics, plots, units, exit codes, error codes and MCP tools.
- Tests are Blood-native: unit tests, property tests, model tests and shell
  integration tests. No external test framework.
- Deterministic outputs: thread-count independent hashes and artifact bytes
  for the same build and platform; timings stay out of hashed content.
- Commit often with conventional commit messages (`type: description`).
  Never commit build outputs, `~/.blood`, or generated run directories.
- `../crucible-fea`, `../vortex-cfd` and `../anvil-mesh` are reference
  repositories. Do not modify them from this workspace.
- Do not guess contract fields. `docs/contract-v2.md` and the generated
  registry are authoritative.
