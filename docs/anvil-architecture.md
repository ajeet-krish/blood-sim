# Anvil Architecture

Status: draft for sign-off. Date: 2026-12-24.

This document describes the package layout, process model, algorithms and
verification design for the Blood rewrite of Anvil. It complements
`docs/anvil-contract.md`, which is the normative behavioural contract.

## 1. Workspace integration

Anvil is the `anvil` workspace member. It depends on shared package
`contract` for SHA-256, error envelope shape and exit code constants. It does
not depend on `crucible`, `linalg` or `vv`. It may read the published
`crucible.case.v2` schema contract for starter case generation, but it does
not compile against Crucible code.

Shared package relationship:

- `packages/contract`: canonical exit codes, SHA-256 hex, error envelope,
  units names. Used directly.
- `packages/mesh`: MSH 4.1 reader. The shared reader currently supports Tri3,
  Tri6, Tet10, H8, Q4, Q8 and Line elements, but not Tet4 (gmsh type 4),
  physical group overlap analysis or element quality. Anvil therefore owns
  a focused MSH 4.1 reader under `anvil/msh.blood`. A later shared package
  enhancement can absorb it; see Section 12.
- `packages/vv`: GCI and V&V helpers. Not used by the first Anvil slice.
- `crucible`: read only schema compatibility for starter cases; no code
  dependency.

Binary name: `anvil`, built from `anvil.main` with
`blood build anvil.main -o anvil/build/anvil`. Toolchain pinned to Blood
0.0.22 in `workspace.blood`.

Implementation version: `0.2.0`, contract `anvil-contract-v2`, schema family
`anvil.*.v2`.

## 2. Blood process capability

Blood 0.0.22 exposes a native process service:

- `std.sys.command(program)` builds a `std.sys.Command`.
- `std.sys.arg`, `std.sys.in_dir`, `std.sys.timeout` configure arguments,
  working directory and timeout.
- `std.sys.Process.run_status(cmd)` returns `std.sys.Output` with status,
  stdout, stderr, timeout flag and elapsed milliseconds.
- `std.sys.Process` is part of the host layer set and is available to
  `anvil.main` with `needs { std.sys.Process, std.sys.Fs, std.sys.Stdio,
  std.sys.Env }`.

There is no Blood process limitation forcing a design change. No FFI, no C
binding, no shell invocation, no Gmsh or OpenCASCADE linkage is needed.
External gmsh is executed directly as an argv vector and its output is
captured as bytes and parsed in Blood.

Capability notes for the package manifest:

- `anvil.main` declares Fs, Stdio, Env and Process needs.
- The package does not request network, database, scheduler or clock
  capabilities. Wall timing comes from `std.sys.Output.elapsed_ms`.
- Tests that need filesystem isolation can use `provide { std.sys.MemFs }`;
  process-based tests run through the integration Python script.

## 3. Package layout

```text
anvil/
  package.blood        package metadata, entry anvil.main, dep contract
  main.blood           main() wiring CLI dispatch and stdout/exit code
  registry.blood       single registry value: schemas, verbs, selectors,
                       checks, gates, defaults, exit codes, error codes,
                       limitations, MCP tool list metadata
  spec.blood           typed MeshSpec, Group, Selector, Sizing, QualityGates,
                       Resources; JSON decode; strict validation; canonical
                       spec JSON
  spec_build.blood     typed constructors for Blood-native specs
  geometry.blood       gmsh discovery, doctor probes, CAD inspect through
                       gmsh OpenCASCADE, MSH inspect dispatch, units inference,
                       selector resolution
  gmsh.blood           recipe generation, gmsh process execution, capture,
                       timeout handling, attempt logging
  msh.blood            strict ASCII MSH 4.1 reader for generated and input
                       meshes; physical groups; element blocks; node map
  quality.blood        element measures, Jacobians, scaled Jacobian, aspect
                       ratio, group counts, mandatory checks and gates
  plan.blood           output path resolution, estimate, approval policy,
                       plan hash canonicalization
  starter.blood        crucible.case.v2 starter case generator
  output.blood         result, signoff, plan, approval, summary, reports,
                       hashes and atomic publication
  batch.blood          anvil.batch.v2 manifest parsing and sequential runner
  vv.blood             vv-anvil-v2 pack and benchmarks
  mcp.blood            JSON-RPC 2.0 stdio loop and registry-derived tools
  cli.blood            arg parsing, verb routing, aliases, handlers, help
  *_tests.blood        Blood-native unit tests
  examples/            CAD fixtures and v2 specs used by examples and tests
  verify.py            Python/shell integration checks against built binary
  verify.sh            wrapper: build, blood test anvil, run verify.py
```

Rules: no code outside `anvil/`; no build output or run directory committed;
no dependency on root scripts or other members.

## 4. Module responsibilities and data flow

### 4.1 CLI and dispatch

`anvil.cli.dispatch(args)` parses argv, routes verbs and aliases, and returns
`(stdout_text, exit_code)`. On errors it builds the shared structured error
envelope with `contract.error_envelope`. `main` prints one trailing newline
only.

Argument parsing supports:

- Positional arguments.
- Value flags: `--approve`, `--out`, `--timeout-s`, `--section`.
- Boolean flags: `--overwrite`, `--force`, `--pretty`, `--json`, `--full`,
  `--list`, `--run`, `--all`, `--help`, `-h`.
- Unknown flags are `usage_error` exit 2.
- `--json` is accepted and ignored. `--pretty` re-encodes the same object
  with pretty formatting and never changes content.

Verb routing:

- `version`, `capabilities`, `doctor`, `help`, `mcp` are read-only or
  protocol verbs.
- `inspect` and `geometry inspect` share one handler.
- `check`, `plan`, `run`, and `mesh generate` share one pipeline with
  different termination points.
- `result` and `report` read published run directories.
- `vv` and `batch` call the same inspect/plan/run functions, not a parallel
  path.
- `sweep`, `gci`, `convert`, `case new` return `not_supported` exit 2 with
  planned hints.

`anvil.cli.spec_main(spec)` is the Blood-native analog of Crucible
`case_main`: a compiled Blood program supplies a typed `MeshSpec`, and the
same dispatch handlers run `check`, `plan` and `run` against it. The typed
spec is canonical; JSON is decoded into the same Blood types before
validation.

### 4.2 Specification validation

`spec.blood` defines the typed model. JSON decode is performed through
`std.json` structs. Because the standard decoder does not reject unknown
keys, a strict key check runs before or alongside decode:

- A small JSON key scanner using `std.json.Cursor` walks objects at each
  known level and rejects any key not in the registry for that object.
- Type and syntax failures map to `schema_error` with a field path.
- Domain failures map to `validation_error` or `bad_units`.
- Planned-only values (`target: "bloodcfd"`, `output_format: "msh22"` or
  `"su2"`, unsupported inspection formats) map to `not_supported`.

Canonical spec JSON is produced from the typed structs with fixed field
order and no map iteration, so its bytes are stable. `spec_sha256` is the
SHA-256 of canonical spec JSON.

### 4.3 gmsh discovery and doctor

Discovery order:

1. If `GMSH_BIN` is set, it is authoritative. If it does not point to an
   existing executable file, gmsh is reported missing. There is no fallback
   when the user explicitly sets the variable.
2. Search each directory in `PATH` for `gmsh`.
3. Check standard locations `/opt/homebrew/bin/gmsh`,
   `/usr/local/bin/gmsh`, `/usr/bin/gmsh`.

Discovery uses `std.sys.Env.var`, `std.sys.Fs.exists` and executable file
checks through stat/open when available. A candidate is confirmed by running
`gmsh --version` with a short timeout and parsing the first non-empty line.
`doctor` reports path, version, found and ready flags. A set `GMSH_BIN` that
is invalid also makes doctor report not ready, which allows deterministic
missing-gmsh tests by setting `GMSH_BIN` to a nonexistent path.

`doctor` always exits 0 when it can produce the diagnostic object. When not
ready it includes a `hint` string naming installation or `GMSH_BIN`. Other
commands that need gmsh call the same discovery and return
`dependency_missing` exit 2 with `next: anvil doctor`.

### 4.4 Geometry inspection through external gmsh

For CAD inputs, Anvil writes a temporary MSH 4.1 inspection recipe in a
temporary directory local to the process and runs:

```text
gmsh -nt 1 -2 inspect.geo -o inspect.msh
```

The recipe fixes the OpenCASCADE factory, merges the absolute geometry path,
forces MSH 4.1 ASCII and uses characteristic length factor 0.2. The process
timeout uses the spec or CLI timeout (default 600 s). stdout and stderr are
captured for error detail but are not printed on success.

The inspection MSH is parsed with the Anvil MSH 4.1 reader, which extracts:

- Node coordinates and global bounding box.
- Entity table counts and rows: points, curves, surfaces, volumes with
  bounding boxes and boundary entity tags.
- Element blocks keyed by dimension, entity tag and element type.
- Surface triangles and their entity tags.

Surface and curve metrics:

- Triangle area and area-weighted centroid and normal are accumulated per
  surface entity.
- The average normal is the normalized sum of area-weighted triangle
  normals. Orientation comes from gmsh tessellation.
- Curve length is computed from line element endpoints or polyline
  tessellation associated with the curve entity.
- Entity bounding boxes come from the MSH entity rows and triangle/point
  bounds.

Volume metrics:

- For a closed oriented boundary, signed tetrahedron volumes from the origin
  sum to the enclosed volume (divergence theorem). For each volume entity,
  its boundary surface tags from the MSH entity table identify contributing
  triangles. The absolute signed sum is the entity volume; total
  `solid_volume` is the sum over volume entities. If a volume has no usable
  boundary mapping, the global sum over all surface triangles is used as a
  fallback and a caveat is noted.
- `bbox_volume` is the product of bounding box extents.
- `free_volume` is `max(0, bbox_volume - solid_volume)`.
- Volumes and areas are estimates at the fixed inspection resolution, not
  exact OpenCASCADE mass properties.

Units inference:

- STEP: scan the header text (bounded prefix) for `SI_UNIT` tokens. Presence
  of `MILLI` and `METRE` yields `mm`; `SI_UNIT` and `METRE` without `MILLI`
  yields `m`. Basis and confidence are recorded.
- IGES: parse the Global section fixed-width records to read the unit flag
  parameter. Map millimeter and meter flags to `mm` and `m`; other Units
  names are reported as declared unsupported units.
- BREP: no metadata, default `m`, confidence `default`.
- MSH 4.1: no metadata, default `m`, confidence `default`.

MSH inspect uses the same reader without invoking gmsh and reports mesh
counts and physical groups.

Temp directory hygiene: temporary directories are named with the process id
and an attempt counter, removed on normal return and on handled failures.

### 4.5 Selector resolution

`geometry.blood` resolves each group selector against the inspected entity
lists of the group dimension:

- `entity_ids`: validate membership and deduplicate in input order, then
  sort ascending for determinism.
- `plane` / `bbox`: compare entity bounding boxes in raw CAD coordinates
  with default tolerance 1e-4; containment is used on both sides.
- `all`: take all entity ids of the dimension sorted ascending.

Resolved entities are stored in the plan and written into `recipe.geo` as
explicit gmsh physical groups. Selectors resolving to zero entities produce
an empty resolved list; recipe emission omits that physical declaration, and
verification treats the expected group as present with zero elements, which
fails `empty_physical_group:<name>` exit 8.

Selectors resolving to multiple entities under `plane` or `bbox` produce a
blocking confirmation and are recorded in plan. Explicit `entity_ids` with
multiple ids and `all` are accepted without ambiguity confirmation.

### 4.6 gmsh recipe and execution

Recipe generation (`gmsh.blood`) writes deterministic text:

```geo
SetFactory("OpenCASCADE");
// optional: Geometry.OCCTargetUnit = "M"; when scale_to_si with mm
Merge "<resolved geometry path>";
Mesh.MshFileVersion = 4.1;
Mesh.Binary = 0;
Mesh.Algorithm = 6;
Mesh.Algorithm3D = 1;
Mesh.ElementOrder = <1 or 2>;
Mesh.SecondOrderIncomplete = 0;
Mesh.CharacteristicLengthMin = <resolved min>;
Mesh.CharacteristicLengthMax = <resolved max>;
Physical Surface("name") = {resolved ids};   // per group, appropriate dimension keyword
Physical Volume("name") = {resolved ids};
```

Dimension keyword mapping: `Curve` for dim 1, `Surface` for dim 2, `Volume`
for dim 3. If `scale_to_si` is true with `units == mm`, geometry scaling and
size scaling factors are applied consistently: the target unit is set on the
OpenCASCADE import and length bounds are multiplied by 0.001. This path is
verified in tests; if a gmsh version ignores the target unit option for a
specific format, the factor is applied to length bounds and the mesh bbox is
checked, with any needed workaround recorded as a documented deviation.

Execution command:

```text
gmsh -nt 1 -<dimension> recipe.geo -o mesh.msh
```

The working directory is the staging directory so stdout paths remain
short. The command timeout comes from resources. The captured log includes a
stable attempt header (`attempt 1`, characteristic sizes, element count if
known), sections for stdout and stderr, exit status and timed_out flag.
Timing data is written separately to `logs/timing.json`.

Time handling:

- If gmsh reports timed out, the attempt returns timeout; the CLI returns
  exit 5 `timeout` and removes the stage directory. No run directory is
  published.
- If gmsh exits nonzero or the mesh file is absent, the attempt is recorded
  and final verification fails `gmsh_run`, publishing a failed result with
  exit 8.
- If gmsh binary is missing, discovery fails before any staging; exit 2
  `dependency_missing`.

### 4.7 Target element count loop

When sizing is `element_size`, one gmsh run is executed with resolved min
and max characteristic lengths.

When sizing is `target_elements`:

1. Compute initial characteristic size deterministically from inspected
   geometry: `cbrt(solid_volume / target)` for 3D or
   `sqrt(total_surface_area / target)` for 2D. If the measure is zero, use
   bounding box measures. Clamp to explicit `min_size` and `max_size` when
   given.
2. Run gmsh and count domain elements by parsing the resulting MSH 4.1.
3. If relative error is within tolerance, stop and verify the final mesh
   fully.
4. Otherwise adjust size by `(achieved / target)^(1 / dimension)`, clamp to
   explicit bounds, and repeat. At most 3 adjustments are made after the
   initial run, for at most 4 gmsh invocations.
5. The final run's recipe and mesh are the candidates for verification. If
   the count is still outside tolerance, check `target_elements` fails and
   the failed run publishes no mesh, exit 8.

All attempt logs are concatenated into `logs/gmsh.log`; the published
`recipe.geo` is the final attempt recipe. The result sizing object records
attempt count, final characteristic min and max, achieved count and
relative error.

### 4.8 Quality verification

`quality.blood` parses the final MSH 4.1 and evaluates checks in the fixed
contract order.

Element kinds:

- 3D domain: Tet4 (gmsh type 4, 4 nodes) order 1, Tet10 (type 11, 10
  nodes) order 2. Gmsh Tet10 node order is mapped to the Crucible/VTK
  convention by swapping the last two mid nodes in the shared mesh reader
  convention; the quality formulas use gmsh's natural ordering through the
  same mapping as `packages/mesh` so measures remain consistent.
- 3D boundary: Tri3 (type 2) or Tri6 (type 9) faces.
- 2D domain: Tri3 or Tri6.
- 2D boundary: Line2 (type 1) or Line3 (type 8).

Point elements (type 15) and zero-dimension entities are ignored for
element counts, quality metrics and physical group element counts. Other
element types in non-point dimensions fail `expected_elements`.

Measures and Jacobians:

- Tet4 signed volume uses `det(b - a, c - a, d - a) / 6`. Triangle area and
  signed normal use the cross product of two edges. Positive orientation is
  the gmsh output convention; the implementation verifies the sign on a
  generated fixture and flips the sign convention only if gmsh ordering
  differs.
- Tet10 and Tri6 quadratic shape functions are evaluated at the element
  centroid and corner vertices to obtain the Jacobian matrix J. Linear
  elements have constant J and only need one evaluation.
- Degenerate threshold: triangle measure <= 1e-18, tetrahedron measure <=
  1e-22, matching the reference numeric floors.
- Non-positive Jacobian: determinant of J <= 0 at any sample point. Because
  a valid curved element can theoretically have a small positive determinant
  at all sample points and still fold between them, the small first-slice
  sample set is stated in the limitations; corner plus centroid sampling is
  deterministic and cheap.
- Scaled Jacobian: `det(J) / product of column norms` for the 3D Jacobian,
  `det2 / (norm0 * norm1)` in the element plane for 2D. Minimum over sample
  points is the element value; gate checks the minimum over domain elements.
- Aspect ratio: over corner-node edges only, longest edge divided by
  shortest edge. Minimum values are 1. Degenerate zero edges are caught by
  the measure checks.

Physical group and domain coverage analysis:

- MSH physical names map (dim, tag) to name. Entity rows map (dim, entity
  tag) to physical tags. Element blocks map (dim, entity tag, type) to
  element indices. Group element count is the number of non-point elements
  of the group's dimension in tagged entities. Domain groups must partition
  all domain elements exactly once; overlap or gaps fail
  `domain_group_coverage`.
- All declared groups appear in result physical groups even when absent or
  empty, with element count 0 on failed runs.

### 4.9 Plan, approval and reuse

`plan.blood`:

1. Resolve paths and canonical spec; compute spec hash and geometry SHA-256.
2. Run geometry inspection (gmsh) to infer units and resolve selectors.
3. Build confirmation list: units omitted/inferred, units mismatch without
   acknowledgement, ambiguous plane/bbox selectors.
4. Validate size bounds and quality gate bounds.
5. Compute resolved sizing estimate and estimated domain elements.
6. Resolve output path: explicit `--out` resolved to absolute, or
   `<spec_dir>/runs/<id>-<plan_hash_prefix>`. Because the default path
   embeds the hash prefix, plan hash computation uses the explicit output
   path string when given; when absent the canonical out field is empty and
   the default path is derived after hashing. This matches Crucible behavior:
   without `--out`, moving the spec changes paths only through the spec path
   resolution, not through a circular hash.
7. Decide approval mode and reasons.
8. Compute plan hash from canonical fields in the contract.

`run` repeats load, resolve, and plan; refuses blocked confirmations with
`confirmation_required`; checks reuse; computes mode and approval; checks
approve hash; runs generation and verification; publishes.

Reuse reads `<out_dir>/result.json`, decodes it, requires `plan_hash` equal
and `verdict == "verified"` and not overwrite, and returns the compact
summary with `reused: true`. It does not call the mesher. Plan-time
resolution still needs geometry inspection for selector validation unless
reuse short-circuits before selectors? To keep correctness and hashes
identical, run resolves plan as usual, which invokes inspect (cheap) and
gmsh version, then checks reuse before invoking the mesher. This means reuse
does not re-mesh but still validates current inputs; a changed geometry hash
or spec gives a different plan hash and misses reuse.

Approval modes and reasons are computed exactly as the contract table.
Balanced constants live in `registry.blood`.

State transitions are pure functions over `PlanState` and covered by unit
tests: blocked never runs, confirm without hash never runs, mismatch never
runs, auto with matching or absent hash runs, overwrite always requires
explicit approval, reuse only for verified same plan, failed verification
never writes mesh or signoff.

### 4.10 Atomic publication and artifacts

Staging directory: sibling `.anvil_stage_<id>_<pid>` (collision retry
suffix if it exists). All outputs are written with `std.sys.Fs.write` and
logs created under `logs/`. On verified success:

1. Write plan, approval, recipe, mesh, starter case, logs, timing, reports.
2. Compute artifact hashes and sizes; write result, then signoff.
3. If target exists after approved overwrite, rename target to
   `.anvil_old_<id>_<pid>`.
4. Rename stage to target.
5. Remove old directory if moved.
6. If any step fails, restore old directory when possible, remove stage and
   return `io_error` exit 2.

On verification failure, write failed result, plan, approval, recipe when
available, logs and timing into the stage, and publish the directory the same
way without mesh, starter, signoff or reports. The CLI prints the structured
`verification_failed` error envelope, not the summary, with next command
`anvil result <run_dir>`.

Reports (`report.md`, `report.html`) are generated from the result struct and
plan facts with fixed templates. No timestamps, host paths or non-deterministic
map order are included. HTML is self-contained with inline CSS.

### 4.11 Starter case generation

`starter.blood` builds a `crucible.case.v2` JSON object from the verified
mesh groups, mesh units and dimension/order rules in the contract. It
restricts emission to 3D `element_order == 2` Tet10 meshes because Crucible
v2 validates domain sets against T10 or H8 only. It never invents acceptance
criteria. It writes `starter_case.json` into the stage before publication.

The integration suite runs the built Crucible binary's `check` verb on the
generated starter case against the generated mesh where a Crucible binary is
available (built into a temporary directory, never modifying Crucible
sources).

## 5. Data structures and hashing

- All output JSON types use `@derive(std.Json)` Blood structs with fixed
  field order. Maps used in outputs are constructed in deterministic key
  order; where order matters, arrays are preferred.
- `plan_hash` canonical object is a dedicated struct encoded with
  `std.json.encode` and hashed with `contract.sha256_text`. The object
  includes resolved selectors and gate values, not timings or host data.
- `mesh_sha256` and `recipe_sha256` are `contract.sha256_hex` over the file
  bytes read back from disk after writing.
- `evidence_hash` hashes a canonical string of deterministic result facts:
  verdict, plan hash, spec/geometry/mesh/recipe hashes, ordered check id,
  status and value, and ordered metrics.
- File hashing uses one shared helper with size and lowercase hex SHA-256.

## 6. Testing strategy

Blood-native unit tests under `anvil/*_tests.blood`:

- Registry completeness and `capabilities` compact byte budget.
- Spec JSON decode, unknown-key rejection, validation rules, sizing
  exclusivity, gate bounds, group dimension rules, id and name patterns.
- Units inference from STEP header samples, IGES global samples, BREP and
  MSH defaults.
- Selector resolution on synthetic entity tables: entity ids, plane
  containment, bbox containment, tolerance, all, zero match, multiple match
  ambiguity.
- MSH 4.1 parser tests for Tet4, Tet10, Tri3, Tri6, Line2, Line3, physical
  groups and missing sections.
- Element quality tests on synthetic units: regular and inverted Tet4,
  Tri3, Tet10, Tri6, scaled Jacobian range, aspect ratio, degenerate
  thresholds.
- Plan hash stability and sensitivity to every field, geometry hash, flags,
  timeout and output path.
- Approval state transitions, reuse predicate and starter case JSON shape
  for si and mm_t_s.
- Deterministic report text and summary encoders.
- Error envelope and exit code mapping.
- Typed spec round trip through `spec_build` and canonical JSON.

Shell/Python integration checks in `anvil/verify.py` (driven by
`anvil/verify.sh`):

1. Build `anvil.main` into `anvil/build/anvil`, run `blood check anvil` and
   `blood test anvil`.
2. `capabilities`, `doctor`, and `help plan --json` return exit 0 and stdout
   under 2048 bytes; version and schema identifiers match.
3. STEP inspect on the bracket fixture returns 7 surfaces, inferred mm,
   bbox, positive solid and free volumes, and both blocking confirmations.
4. BREP and IGES inspect fixtures return expected format, bbox and
   confirmation behavior (fixtures provided under `anvil/examples`).
5. MSH 4.1 inspect on a generated mesh returns nodes, elements and physical
   groups.
6. Approval gate and idempotent reuse: mismatched hash exits 4
   `approval_mismatch`; a confirm-mode spec (timeout above balanced default
   or overwrite) requires matching `--approve`; missing approve exits 4
   `approval_required`; explicit approval runs verified; repeat returns
   `reused: true` with identical hashes; auto-mode spec runs without approve.
7. Empty group spec plans exit 0 and runs exit 8 with `verdict: failed`,
   `empty_physical_group:missing_face`, no `mesh.msh`; failed result.json
   exists.
8. Quality threshold gate failure (for example high min_elements or
   impossible min_scaled_jacobian) exits 8 with failed check id.
9. Missing gmsh: with `GMSH_BIN` set to a nonexistent path, `doctor` exits 0
   with `ready: false`, `gmsh_found: false` and a hint; inspect exits 2
   `dependency_missing` with next `anvil doctor`.
10. Starter case validates: generate a T10 bracket mesh, confirm
    `starter_case.json` exists, run Crucible `check` on it with a temporary
    Crucible binary build, expect exit 0 and `valid: true`.
11. Deterministic hashes: plan twice returns identical `plan_hash`; mesh
    generation to two different output directories returns identical
    `mesh_sha256` and `recipe_sha256`; repeating a verified run reuses.
12. Batch smoke: manifest with one valid and one failing spec completes with
    correct counts and `batch.jsonl`.
13. MCP smoke: initialize, tools/list, tools/call version and capabilities.

## 7. Schemas and drift checks

Schemas under `schema/anvil-*.json` are checked against Blood output types
by encoding fixture values and validating required keys and field names
through a Python schema check in `verify.py` (or a Blood unit test for key
sets). The mesh spec schema is the authoritative input contract; tests
reject unknown keys and missing required keys at both Blood decode and JSON
schema levels.

Published schemas:

- `schema/anvil-mesh-spec-v2.schema.json`
- `schema/anvil-inspect-v2.schema.json`
- `schema/anvil-plan-v2.schema.json`
- `schema/anvil-result-v2.schema.json`
- `schema/anvil-signoff-v2.schema.json`
- `schema/anvil-batch-v2.schema.json`

The shared error envelope uses `schema/error-v2.schema.json`.

## 8. Reference parity mapping

| Reference item | Anvil v2 behavior |
|---|---|
| `geometry inspect file` | Supported with `inspect` alias; adds volumes, MSH 4.1, unified confirmation fields |
| `capabilities`, `doctor`, `help` | Supported, byte budgets retained; doctor missing gmsh exits 0 with ready false and hint |
| `check`, `plan` | Supported; units and ambiguity confirmations; plan hash adds gmsh version, policy, specs |
| `mesh generate --approve` | Supported with `run` alias; Crucible approval semantics (auto needs no approve; confirm requires hash; blocked refuses) |
| `--force` | Accepted alias for `--overwrite` |
| `mesh-spec-v1` JSON | Replaced by `anvil.mesh-spec.v2`; no v1 converter in slice |
| `crucible-fea` / `vortex-cfd` targets | Renamed `crucible` / `bloodcfd`; `bloodcfd` planned, `not_supported` now |
| `msh41` FEA output | Supported: Tet4/Tet10 3D, Tri3/Tri6 2D |
| `msh22` / `su2` CFD output | Deferred to second milestone, `not_supported` |
| `starter_job.json` (v1) | Replaced by `starter_case.json` (`crucible.case.v2`) for 3D T10 |
| `result.json` with verdict/reused | Preserved plus signoff, plan, approval, reports, logs |
| Empty group exit 8 no mesh | Preserved |
| Selectors entity_ids, plane, bbox, all | Preserved with explicit Blood resolution; multi-match plane/bbox blocks |
| Quality gates min/max elements | Preserved; adds mandatory jacobian/degenerate checks and scaled Jacobian/aspect ratio gates |
| `--approve` always required | Deliberate deviation: Crucible semantics per sign-off (auto headless, confirm requires hash) |

## 9. Optional future geometry library: bloodvh

`bloodvh` is an MIT-licensed Blood bounding volume hierarchy library for
triangle meshes (raycast, closest point, overlap tests). It is compatible
with Blood 0.0.22 and could be useful in later milestones for:

- Blood-native surface queries during confirmation, such as picking faces
  by ray or classifying boundary faces for BC assignment.
- Closest-point queries for exchange interface mapping with `bloodcfd`.
- Overlap and contact candidates for multi-body CAD or interface extraction.
- Mesh probe and point-in-mesh queries on generated meshes.

It is not used in the first slice: gmsh OpenCASCADE already provides CAD
geometry queries, Anvil only parses MSH for quality checks, and adding a
package dependency would expand the build without addressing a first-slice
requirement. If adopted later, it should be a workspace dependency used
inside Anvil only, with its own license notice.

## 10. Schemas, registry and generated surfaces

`registry.blood` holds one value tree used by:

- `capabilities` output (verbs, targets, formats, selectors, checks, gates,
  exit codes, defaults, schemas, limits);
- `help` topic summaries;
- `mcp` `tools/list` tool metadata;
- validation of spec enums and limits where applicable;
- tests that fail if registry declarations are incomplete or exceed the
  compact byte budget.

Tool schemas are generated from the registry table rather than hand-written
parallel JSON where practical. MCP tool calls call the same CLI dispatch
code, so approval policy, errors and output shapes cannot diverge.

## 11. Performance and resource behavior

- Each run invokes gmsh once for inspect (including plan) and once for
  meshing, plus up to 3 extra meshing attempts for `target_elements`.
- Reuse avoids the meshing invocation but still validates inputs and
  recomputes the plan hash.
- MSH parsing and quality analysis are single-pass Blood loops over lines,
  nodes and elements. Memory is proportional to mesh nodes and elements.
  For a typical 100k element mesh this is tens of megabytes.
- gmsh is single-threaded for deterministic mesh bytes. The balanced default
  timeout is 600 s per gmsh invocation; estimated domain elements above
  2,000,000 require explicit approval.
- No concurrency is used in the first slice. Batch runs sequentially.

## 12. Shared package proposals

Not implemented here because Anvil may not edit shared packages:

1. `packages/mesh`: add Tet4 (gmsh type 4) parsing, strict unknown-key/format
   diagnostics, physical group overlap metadata and reusable quality measure
   helpers. Once present, `anvil/msh.blood` can be removed or reduced to
   adapters.
2. `packages/contract`: add shared acknowledgement object (`accept`,
   `reason`), confirmation record (`id`, `severity`, `field`, `message`,
   `resolution`) and artifact record (`path`, `media_type`, `size`,
   `sha256`) types so Crucible, Anvil and future members share exact field
   names.
3. `packages/contract`: expose registry vocabulary constants for shared
   verbs (`inspect`, `run`, `vv`, `batch`, `mcp`) and exit code mappings.

## 13. Risks and mitigations

| Risk | Mitigation |
|---|---|
| gmsh version differences change mesh output | Record gmsh version in plan hash, result and signoff; determinism claimed per version; tests pin and check version |
| gmsh inspect tessellation cost and temp files | Fixed characteristic length factor 0.2, bounded temp directory, cleanup on all handled paths; timeout supported |
| Volume estimates differ from exact CAD mass | Document tessellation basis and limitation; test fixture values; per-volume boundary mapping with fallback |
| Quadratic Jacobian sampling misses folds between sample points | Document sample set in limitations; later increase sample points or use gmsh quality metrics |
| Blood std.json decoder accepts unknown keys | Explicit key scanner in spec validation; unit tests reject unknown keys |
| Atomic publish edge cases on overwrite | Staging rename, old directory moved aside and restored on failure best effort; integration tests cover overwrite and failed publish |
| MSH 4.1 parser divergence from shared mesh reader | Focused parser tests for all supported kinds and gmsh fixture; propose shared extension |
| Missing gmsh environment differences | Explicit `GMSH_BIN` override, PATH scan, standard paths; doctor always diagnostic; missing binary tests deterministic via invalid GMSH_BIN |
| Scope creep into CFD | Clear `not_supported` for `bloodcfd`, MSH 2.2, SU2, boundary layers; second milestone defined |
| Agent output token growth | 2048 byte compact budgets, full evidence in files, single JSON payloads, tests enforce byte sizes |

## 14. Implementation increments

After sign-off, implementation proceeds in small verified commits:

1. Docs and schemas (this step): contracts, architecture, limitation register,
   schema files.
2. Registry, spec types, JSON parse/validate, canonical JSON, plan hash
   helpers and unit tests.
3. MSH 4.1 reader, units inference, geometry inspect CAD and MSH paths,
   gmsh discovery, doctor, selector resolution and unit tests.
4. Quality metrics, verification checks, gates and synthetic element tests.
5. Recipe generation, external gmsh execution, target count loop, starter
   case generation.
6. Plan, approval, run, reuse, atomic publication, result, signoff, reports.
7. Estimate, CLI wiring, aliases, help, version, capabilities, MCP, batch,
   V&V pack.
8. Examples, integration script, determinism and missing-gmsh checks, full
   verification evidence, final report.
