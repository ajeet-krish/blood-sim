# blood-sim

Agent-first simulation workspace written in Blood: finite element analysis
(`crucible`), computational fluid dynamics (`blood-cfd`) and CAD-to-mesh
meshing (`anvil`).

Status: specification stage. The workspace layout, the Crucible v2 contract
and the architecture are drafted in `docs/` for sign-off. No solver code is
implemented at this revision.

## Workspace members

| Member | Role | Status |
|---|---|---|
| `crucible` | Structural, thermal and multiphysics FEA solver and CLI | Specs approved for sign-off; implementation follows sign-off |
| `blood-cfd` | CFD and conjugate heat transfer solver (port of vortex-cfd) | Scaffold only, port starts in a later round |
| `anvil` | CAD-to-mesh generator (port of anvil-mesh) | Scaffold only, port starts in a later round |

Shared packages: `contract`, `linalg`, `mesh`, `vv`.

The existing `crucible-fea`, `vortex-cfd` and `anvil-mesh` repositories are
kept untouched as reference implementations during the rewrite.

## Product intent

Crucible is a production-oriented finite element solver that agents can run
headlessly and engineers can sign off from:

- deterministic, fail-closed verification with a sign-off pack per run;
- analytical, patch, manufactured and NAFEMS benchmarks as release gates;
- typed Blood-native case files, with a lossless JSON projection for agents
  and MCP clients;
- policy-driven approval for headless runs, with explicit consent outside
  the safe envelope;
- declared units with an audit trail, SI results, reports, plots and VTU
  export;
- laptop scale on macOS arm64 and Linux, up to hundreds of thousands of
  degrees of freedom in the first release.

## Documents

- `docs/contract-v2.md`: the Crucible v2 contract (case model, verbs, exit
  codes, approval policy, units, artifacts, verification, migration).
- `docs/architecture.md`: workspace layout, numerics, verification design,
  testing strategy, risks.
- `docs/limitations.md`: known limitations register referenced by sign-off
  packs.

## Toolchain

Blood `0.0.22` is installed locally at `~/.blood` and pinned in
`workspace.blood` when the workspace packages land. Commands:

```sh
export PATH="$HOME/.blood/bin:$PATH"
blood --version
blood check
blood test
```

## Build and run (once implementation lands)

```sh
blood check
blood test
blood lint
blood build crucible.main -o build/crucible
./build/crucible capabilities
./build/crucible vv --run
```

## License

MIT.
