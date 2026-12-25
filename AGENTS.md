# blood-sim workspace guide

Agent-first simulation workspace written in Blood: `crucible` (FEA),
`blood-cfd` (CFD, scaffold) and `anvil` (meshing, scaffold), plus shared
packages `contract`, `linalg`, `mesh` and `vv`.

## Status

First verified Crucible v2 slice is implemented: linear static (T10, H8, Q4,
Q8) and steady thermal (conduction, generation, flux, convection, radiation),
policy-driven approval, fail-closed checks, sign-off pack, VTU, PNG plots,
reports, MCP stdio, batch, GCI, and typed Blood cases. See
`docs/implementation-status.md` for deviations and open items.

## Toolchain and commands

Blood 0.0.22 is installed at `~/.blood` and pinned in `workspace.blood`.

```sh
export PATH="$HOME/.blood/bin:$PATH"
blood check
blood test
blood build crucible.main -o ./build/crucible
sh scripts/verify.sh
./build/crucible vv --run
```

## Rules

- No em dashes, no double hyphens, no triple hyphens in prose, comments or
  docs; CLI flags in literal command syntax are the exception.
- Write Blood in its native style (no `let mut`, labels > expressions,
  services and needs declared, `@derive` for JSON). Keep pure Blood solver
  paths mandatory and verified.
- Mandatory checks are solver-owned and fail closed. Cases may only tighten
  tolerances. A mandatory failure exits 8 with no verified claim, plots or
  field outputs.
- Tests are Blood-native (unit and property tests) plus shell/Python
  integration checks. Run `sh scripts/verify.sh` before claiming a change is
  verified.
- Commit often with conventional commit messages (`type: description`).
  Never commit build outputs, `.blood/`, or generated `runs/` directories.
- `../crucible-fea`, `../vortex-cfd` and `../anvil-mesh` are reference
  repositories; do not modify them from this workspace.
- Do not guess contract fields: `docs/contract-v2.md`, `schema/case-v2.schema.json`
  and `capabilities` are authoritative; `docs/implementation-status.md` lists
  what is actually wired in this build.
