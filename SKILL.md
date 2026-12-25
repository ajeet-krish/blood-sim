---
name: crucible
description: Run verified linear static and steady thermal finite element analyses with the Blood Crucible CLI or MCP server on Gmsh MSH 4.1 meshes (T10, H8, Q4, Q8). Use for compact JSON evidence, fail-closed mandatory checks, approval policy, sign-off packs, VTU fields, reports and V&V benchmarks.
---

# Crucible (v2 slice)

Binary: `build/crucible` (build with `blood build crucible.main -o ./build/crucible`).
Contract: `docs/contract-v2.md`, schema `schema/case-v2.schema.json`.

## Flow

```sh
build/crucible capabilities
build/crucible inspect mesh.msh [--scaffold]
build/crucible check case.json
build/crucible plan case.json
build/crucible run case.json --out runs/<name> [--approve <plan_hash>]
build/crucible result runs/<name> [--full]
build/crucible check runs/<name>        # acceptance: exit 0 only on pass
build/crucible report runs/<name>
```

Never guess set names, fields or metrics: `capabilities`, `inspect`, the
schema and `docs/agent-usage.md` are authoritative.

## Rules

- stdout is one compact JSON object; logs are in `logs/solver.log`.
- Read `verdict`, `failed_checks`, `acceptance.outcome` and `caveats` before relaying numbers. `failed` (exit 8) must never be reported as verified.
- `plan.approval`: `auto` runs headlessly; `confirm` needs `--approve <plan_hash>`; `blocked` needs the case fixed (confirmations) and cannot be bypassed by approval.
- Existing output directory with a different plan needs `--overwrite`, which itself needs explicit approval.
- Cases may only tighten tolerances (`linear_residual`, `reaction_balance`, `equilibrium`, `energy_balance`).
- Supported: static_linear (solid_3d, plane_stress, plane_strain) and steady_thermal (solid_3d, plane). Units si or mm_t_s (static only). Thermal SI only.
- MCP: `build/crucible mcp` exposes the same verbs as JSON-RPC tools.
- Scope limits: docs/limitations.md. Implementation deltas: docs/implementation-status.md.
