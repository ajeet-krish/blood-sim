# Anvil v2 Contract

Status: draft for sign-off. Date: 2026-12-24.

This document defines the contract for the `anvil` member of the `blood-sim`
workspace. It is the Blood rewrite of the reference `anvil-mesh` tool. It
governs the first verified slice: headless CAD-to-mesh generation for
`crucible` (FEA) through an external `gmsh` process, sharing the blood-sim
contract spine, with typed Blood specifications and a JSON projection.

No Blood implementation code exists at this revision. Implementation starts
only after this document and `docs/anvil-architecture.md` are signed off.

Related documents:
- `docs/anvil-architecture.md`: module layout, algorithms, process model and
  verification design.
- `docs/contract-v2.md`: Crucible v2 contract whose safety spine Anvil shares.
- `docs/anvil-limitations.md`: limitations register referenced by sign-off.
- `schema/anvil-mesh-spec-v2.schema.json`: normative JSON schema for the
  mesh specification.
- `schema/anvil-plan-v2.schema.json`, `schema/anvil-result-v2.schema.json`,
  `schema/anvil-signoff-v2.schema.json`,
  `schema/anvil-inspect-v2.schema.json`,
  `schema/anvil-batch-v2.schema.json`: published output schemas.

## 1. Scope of this contract

In scope for the first verified release:

- Geometry inspection for STEP (`.step`, `.stp`), BREP (`.brep`), and IGES
  (`.iges`, `.igs`) through external `gmsh` OpenCASCADE, plus read-only
  inspection of MSH 4.1 mesh files through pure Blood parsing.
- Geometry inspection output: inferred units with explicit
  `confirmations_needed`, bounding box, bounding box volume, solid volume,
  free volume, per-volume entities, curves, surfaces with areas, centroids,
  and normals, and physical group summaries for MSH input.
- Physical group selectors: `entity_ids`, `plane`, `bbox`, and `all`, with
  explicit resolution against inspected geometry and named physical sets.
- Mesh specification `anvil.mesh-spec.v2`: target element size or target
  element count, element order 1 or 2, dimension 2 or 3, output format MSH
  4.1, named physical groups with volume or surface domain sets and boundary
  sets, optional quality gates and timeout resource.
- Mesh generation for `crucible` through an external `gmsh` process only:
  deterministic recipe, plan hash, approval policy (`auto`, `confirm`,
  `blocked`), idempotent reuse, atomic publication, MSH 4.1 output with Tet4
  or Tet10 for 3D and Tri3 or Tri6 for 2D, starter case compatible with
  `crucible.case.v2` for 3D T10 meshes, `recipe.geo`, `result.json`,
  `signoff.json`, reports, and logs.
- Quality verification: mandatory fail-closed checks for gmsh execution,
  MSH parsing, nonempty mesh and physical groups, expected element kinds,
  degenerate elements, negative or non-positive Jacobians, and optional
  gates for element count, minimum scaled Jacobian, and maximum aspect ratio.
- Verbs shared with Crucible: `version`, `capabilities`, `doctor`, `inspect`
  (alias `geometry inspect`), `check`, `plan`, `run` (alias
  `mesh generate`), `result`, `report`, `vv`, `batch`, `help`, and `mcp`.
- V&V pack `vv-anvil-v2`, batch execution, MCP stdio server, and
  deterministic report generation.

Out of scope for this release (declared `planned` and rejected with
`not_supported`):

- Fluid mesh generation for `bloodcfd`: MSH 2.2 and SU2 output, boundary
  layer fields, wall groups, turbulence or solver boundary markers.
- Mesh inspection for STL, MSH 2.2 and SU2; geometry inspection only supports
  STEP, STEP alias STP, BREP, IGES, IGES alias IGS, and MSH 4.1.
- Hexahedral, prism, quad, or mixed element output; quad recombination;
  boundary layer meshing; non-tetrahedral 3D or non-triangular 2D meshes.
- Spline or non-linear CAD conversions, mesh boolean operations, mesh
  repair, mesh refinement, mesh coarsening, and embedded coarse meshes.
- Import of reference `mesh-spec-v1` files and `vortex-cfd` targets. A
  converter verb is not part of the first slice.
- Sweep, GCI, convert, and case scaffold verbs. These are declared planned
  in capabilities and rejected as `not_supported`.
- Licensing changes: no linkage against Gmsh or OpenCASCADE libraries; gmsh
  is invoked only as an external executable process.

## 2. Invariants

These invariants are product-owned. A mesh spec may tighten a quality gate;
it may not weaken a mandatory check.

1. **One model, two surfaces.** The Blood-native typed mesh spec is
   canonical. The JSON mesh spec is a lossless projection validated against
   `schema/anvil-mesh-spec-v2.schema.json`. Both surfaces run the same
   validation, planning and generation code.
2. **Fail closed.** A mandatory verification failure returns exit 8 with
   error code `verification_failed`. The result is labelled `failed`, no
   mesh or starter case is published, and the result is never described as
   verified.
3. **External gmsh only.** Geometry and meshing run through the external
   `gmsh` executable. Blood orchestrates, parses, verifies, and publishes.
   Missing gmsh never crashes; it returns a structured error with a doctor
   hint.
4. **Deterministic evidence.** For the same spec bytes, geometry bytes,
   `gmsh` version, build, platform, flags and output path, `plan_hash`,
   `mesh_sha256`, `recipe_sha256`, `evidence_hash`, `result.json`,
   `signoff.json`, `starter_case.json`, and report text are identical.
   Timings and host load are excluded from hashed content.
5. **Approval is recorded.** Every run has an approval record with `mode`
   (`auto` or `explicit`), the exact `plan_hash`, and any acknowledgements.
   Auto approval applies only to fully resolved, in-budget first-slice runs.
6. **Units are explicit and audited.** Coordinates must be meters or
   millimeters. Inferred or mismatched CAD units produce confirmations and
   block approval until resolved explicitly. There is no silent scaling.
7. **Outputs publish atomically.** A run directory is staged in a hidden
   sibling and published by rename. An existing published run directory is
   not overwritten without explicit approval bound to the new `plan_hash`.
8. **stdout is data.** Contract commands print compact UTF-8 JSON on stdout.
   gmsh logs, progress and diagnostics go to files under the run directory
   or to stderr, never to stdout.
9. **No silent skipping.** Missing groups, resolved-empty selectors, missing
   elements, unsupported element kinds, non-finite coordinates, degenerate
   elements and failed thresholds fail verification or validation. They are
   never ignored.
10. **Only the registry speaks.** Verbs, schemas, selectors, checks, gates,
    limits, default resources, exit codes, error codes and MCP tool schemas
    come from one Blood registry value. `capabilities`, `mcp`, `help` and
    tests enforce that declarations are complete and compact.

## 3. Authoring surfaces

### 3.1 Blood-native mesh spec (primary)

A mesh spec is a typed Blood value built with the `anvil` library, using the
types and constructors in `anvil.spec` and `anvil.spec_build`. The JSON spec
is encoded from and decoded into the same Blood types before validation.
Compiled Blood spec programs use `anvil.cli.spec_main(spec)`, which implements
the same verbs, flags, JSON output, approval policy, run directory layout and
exit codes as the `anvil` binary.

Illustrative Blood spec:

```blood
pub fn spec() -> anvil.MeshSpec {
    anvil.spec_build.mesh_spec(
        id: "bracket_fea",
        geometry: "bracket_fea.step",
        units: .Mm,
        target: .Crucible,
        dimension: 3,
        element_order: 2,
        output_format: .Msh41,
        sizing: .Size(element_size: 0.008),
        groups: [
            anvil.spec_build.group_plane("fixed_base", 2, "x", 0.0, 1.0e-4),
            anvil.spec_build.group_entity_ids("load_face", 2, [7]),
            anvil.spec_build.group_all("bracket_body", 3),
        ],
    )
}
```

### 3.2 JSON mesh spec (secondary machine interface)

The JSON spec is validated against `schema/anvil-mesh-spec-v2.schema.json`.
Schema identifier: `anvil.mesh-spec.v2`. File:
`schema/anvil-mesh-spec-v2.schema.json`.

```json
{
  "schema": "anvil.mesh-spec.v2",
  "id": "bracket_fea",
  "geometry": "bracket_fea.step",
  "units": "mm",
  "target": "crucible",
  "dimension": 3,
  "element_order": 2,
  "output_format": "msh41",
  "element_size": 0.008,
  "min_size": 0.003,
  "max_size": 0.010,
  "groups": [
    { "name": "fixed_base", "dim": 2,
      "selector": { "kind": "plane", "axis": "x", "value": 0.0, "tol": 1e-4 } },
    { "name": "load_face", "dim": 2,
      "selector": { "kind": "entity_ids", "ids": [7] } },
    { "name": "bracket_body", "dim": 3,
      "selector": { "kind": "all" } }
  ],
  "quality_gates": {
    "min_elements": 100,
    "min_scaled_jacobian": 0.1,
    "max_aspect_ratio": 10.0
  }
}
```

Rules:

- JSON keys are fixed. Unknown keys are `schema_error` (exit 2). Missing
  required keys are `schema_error` with a `field` path and a `hint`.
- Numeric values are finite JSON numbers. Strings are UTF-8. `schema` must
  equal `anvil.mesh-spec.v2`.
- Paths are resolved relative to the spec file. Absolute paths are
  permitted. The geometry file MUST exist and be readable before inspection
  or planning.
- The Blood type and the JSON schema are kept aligned by a drift test that
  encodes fixtures through both paths and checks field names, units,
  required status and enum values.

### 3.3 Mesh spec fields

Common fields:

| Field | Type | Required | Notes |
|---|---|---|---|
| `schema` | string const `anvil.mesh-spec.v2` | yes | schema identifier |
| `id` | string `^[a-z0-9_]{1,64}$` | yes | run directory base name |
| `geometry` | string, non-empty | yes | CAD path; relative to spec file or absolute |
| `units` | string enum `m`, `mm` | no | coordinate units; omitting it raises blocking confirmation `units_inferred` |
| `units_acknowledgement` | object `{accept: true, reason: string}` | no | resolves `units_mismatch` only |
| `scale_to_si` | boolean, default false | no | scale mesh coordinates and sizes to meters; `mm` times `scale_to_si` multiplies lengths by 0.001 |
| `target` | string enum `crucible`, `bloodcfd` | yes | `crucible` supported; `bloodcfd` is `not_supported` in this slice |
| `dimension` | integer 2 or 3 | yes | mesh dimension |
| `element_order` | integer 1 or 2 | yes | linear or quadratic elements |
| `output_format` | string enum `msh41`, `msh22`, `su2` | yes | `msh41` supported; `msh22` and `su2` are `not_supported` in this slice |
| `element_size` | number > 0 | one of this or `target_elements` | target characteristic size in spec units |
| `target_elements` | integer >= 1 | one of this or `element_size` | target domain element count |
| `element_count_tolerance` | number in (0, 1), default 0.15 | no | only allowed with `target_elements` |
| `min_size` | number > 0 | no | lower characteristic size bound |
| `max_size` | number > 0 | no | upper characteristic size bound; must be >= `min_size` |
| `groups` | array, minItems 1 | yes | named physical groups |
| `quality_gates` | object | no | optional fail-closed thresholds |
| `resources` | object `{timeout_s: integer}` | no | per gmsh timeout; default 600 s; above 600 requires explicit approval |

Sizing rules:

- Exactly one of `element_size` or `target_elements` must be present.
  Supplying both or neither is `schema_error` or `validation_error` exit 2.
- With `element_size`, `min_size` defaults to `0.5 * element_size` and
  `max_size` defaults to `element_size`. Explicit values override the
  defaults. gmsh receives the resolved minimum and maximum characteristic
  length bounds.
- With `target_elements`, a deterministic size estimate is computed from the
  inspected geometry, then up to 3 deterministic size adjustment runs of
  gmsh are allowed (at most 4 meshing attempts). Each attempt counts domain
  elements and adjusts the characteristic size by
  `(achieved / target)^(1 / dimension)`, clamped to explicit `min_size` and
  `max_size` bounds when given. Success requires
  `abs(achieved - target) / target <= element_count_tolerance`. Failure
  after all attempts is a mandatory quality check failure (`target_elements`)
  with exit 8.
- `min_size` greater than `max_size` is `validation_error`.

Groups:

| `groups[]` field | Type | Required | Notes |
|---|---|---|---|
| `name` | string `^[A-Za-z0-9_]{1,64}$` | yes | unique physical set name |
| `dim` | integer 1 to `dimension` | yes | entity dimension: 1 curve, 2 surface, 3 volume |
| `selector` | object | yes | one of the selector kinds below |

Validation requires at least one domain group (`dim == dimension`) and at
least one boundary group (`dim == dimension - 1`). A 3D dimensionless
surface-only spec and a 2D volume group are both validation errors.

Quality gates:

| Field | Type | Notes |
|---|---|---|
| `min_elements` | integer >= 1 | minimum achieved domain element count |
| `max_elements` | integer >= 1 | maximum achieved domain element count; must be >= `min_elements` |
| `min_scaled_jacobian` | number in (0, 1] | minimum achieved scaled Jacobian over domain elements |
| `max_aspect_ratio` | number >= 1 | maximum achieved corner edge ratio over domain elements |

`require_all_groups_nonempty` is not a toggle in v2. Every declared
physical group must be nonempty in every verified run. An explicit field with
value false is a schema error, not a bypass.

Resources:

- `timeout_s` is an integer from 1 to 86400, default 600. It applies to each
  external gmsh process invocation, including inspect tessellation and each
  sizing attempt.
- `threads` is not a spec field in the first slice. Meshing runs with one
  gmsh thread for deterministic output. A future field may be added with an
  explicit determinism statement.

## 4. Geometry inspect and units

### 4.1 Geometry formats

`inspect` (or `geometry inspect`) accepts:

- STEP: `.step`, `.stp`, inspected through external `gmsh` OpenCASCADE.
- BREP: `.brep`, inspected through external `gmsh` OpenCASCADE.
- IGES: `.iges`, `.igs`, inspected through external `gmsh` OpenCASCADE.
- MSH 4.1: `.msh`, inspected through pure Blood parsing; MSH 2.2 and binary
  MSH are rejected with `not_supported` or `bad_mesh`.

Unsupported extensions and unsupported formats are `not_supported` or
`validation_error` exit 2. Missing or unreadable files are `io_error` exit 2.
gmsh missing is `dependency_missing` exit 2 with a doctor hint. gmsh
tessellation failure is `geometry_error` exit 2.

### 4.2 CAD inspection output

CAD inspection runs a deterministic gmsh recipe:

```geo
SetFactory("OpenCASCADE");
Merge "<geometry>";
Mesh.MshFileVersion = 4.1;
Mesh.Binary = 0;
Mesh.CharacteristicLengthFactor = 0.2;
```

The tessellated MSH 4.1 file is parsed in Blood. The published inspection
object has schema `anvil.inspect.geometry.v2`:

- `schema`, `file`, `format` (`step`, `brep`, `iges`, or `msh41`), `bytes`,
  `sha256`.
- `units_inferred` (string), `units_basis` (string),
  `units_confidence` (`declared` or `default`).
- `bbox_min`, `bbox_max` (3-component arrays), `bbox_volume`.
- `solid_volume`, `free_volume`, `volume_count`, `volumes`.
- `curve_count`, `curves`.
- `surface_count`, `surfaces`.
- `physical_groups` (populated for MSH input; empty for CAD).
- `assumptions` and `confirmations_needed`.

Per-entity arrays are sorted by ascending `entity_id`:

- `volumes[]`: `entity_id`, `volume`, `centroid`, `bbox_min`, `bbox_max`.
- `curves[]`: `entity_id`, `length`, `centroid`, `bbox_min`, `bbox_max`.
- `surfaces[]`: `entity_id`, `triangles`, `area`, `centroid`, `avg_normal`,
  `bbox_min`, `bbox_max`.

Volume measurement:

- `solid_volume` is the total oriented surface integral volume of the CAD
  solids computed from the tessellation through the divergence theorem, in
  declared coordinate units cubed. Per-volume `volumes[].volume` uses the
  volume entity boundary surfaces. Values are tessellation estimates at the
  fixed inspection resolution, not exact OpenCASCADE mass properties.
- `bbox_volume` is the bounding box volume.
- `free_volume` is `bbox_volume - solid_volume`. If the difference is
  negative due to tessellation or orientation noise, it is clamped to 0 and
  a caveat is recorded.
- Centroid of a surface is area weighted. `avg_normal` is the area weighted
  normal direction normalized to unit length. All normals and centroids are
  in coordinate units as stored in the CAD file.

MSH 4.1 inspection:

- Reports `nodes`, `domain_elements`, `boundary_elements`,
  `element_types`, `physical_groups` with `name`, `dim`, `kind`
  (`volume`, `surface`, `edge`, `point`), `elements`, `nodes`, plus bbox,
  bbox_volume, assumptions and confirmations. CAD-only fields (`surfaces`,
  `volumes`, `curves`, `solid_volume`, `free_volume`) are empty or null in
  the JSON schema.

### 4.3 Units inference

- STEP: read the `SI_UNIT` declaration from the STEP header text. Support
  `.MILLI.` with `.METRE.` as `mm` and `SI_UNIT` with `.METRE.` as `m`.
  Header basis: `STEP SI_UNIT header`. If no unit token is found, infer `m`
  with basis `default SI meters (no explicit STEP unit token found)` and
  confidence `default`.
- IGES: read the global section unit flag. Map millimeters to `mm` and
  meters to `m`. Other units are reported as an inferred unit string with
  confidence `declared` and an unsupported-unit confirmation. If parsing
  fails, default to `m` with confidence `default`.
- BREP: no unit metadata. Infer `m` with basis `default SI meters (BREP has
  no unit metadata)` and confidence `default`.
- MSH 4.1: no unit metadata. Infer `m` with confidence `default` and emit an
  advisory assumption; coordinate units are whatever the consumer declares.

Inspection always emits `confirmations_needed` for CAD input:

- `units_inferred`: blocking, field `units`, message naming the inferred
  unit and basis, resolution "declare matching units in the mesh spec".
- `bc_face_mapping`: blocking, field `groups`, message naming the entity
  count, resolution "declare explicit named groups with selectors in the mesh
  spec".

For MSH input, inspection emits the units assumption and no blocking BC
mapping confirmation because physical groups already exist in the mesh.

### 4.4 Units policy for spec validation and approval

- Supported coordinate units are `m` and `mm`.
- If `units` is omitted from the spec, `check` and `plan` emit blocking
  confirmation `units_inferred` with the inferred value. Resolution: declare
  `units` explicitly in the spec.
- If `units` is declared and the CAD header declares a different unit
  (`units_confidence == declared` and `units_inferred != units`), `check` and
  `plan` emit blocking confirmation `units_mismatch`. Resolution: correct
  `units` or provide `units_acknowledgement` with `accept: true` and a
  non-empty `reason`. The acknowledgement is recorded in plan, approval,
  result and sign-off.
- If CAD unit metadata is absent or unreadable (`confidence == default`), an
  explicit spec `units` is authoritative and no mismatch confirmation is
  raised.
- If the CAD header declares a unit outside `m` and `mm` and the spec
  declares `m` or `mm`, the same `units_mismatch` confirmation applies and
  requires the acknowledgement to proceed; no automatic conversion is
  performed in the first slice.
- `scale_to_si` true scales coordinates and all length-like values by 0.001
  when `units == mm`, and by 1.0 when `units == m`. The resulting mesh
  coordinates are in meters and `mesh_units` is `m`.

## 5. Selectors and physical groups

Selectors are resolved in Blood against the inspected geometry entities of
the requested group dimension. The resolved entity id list is written
explicitly into `recipe.geo` as a gmsh physical group. gmsh selector
expressions are not used for group membership, so plan-time resolution and
run-time output are identical.

Selector kinds:

- `{ "kind": "entity_ids", "ids": [positive integers] }`: ids must be
  non-empty, unique and refer to existing entities of the group dimension.
  Unknown ids are `validation_error` with field `groups[i].selector.ids`.
  Explicit ids are never ambiguous, even when more than one id is listed.
- `{ "kind": "plane", "axis": "x"|"y"|"z", "value": number, "tol": number }`:
  `tol` defaults to `1e-4` and must be finite and positive. Resolves to
  entities of the group dimension whose bounding box is fully contained in
  the slab `[value - tol, value + tol]` along the axis. Coordinates are in
  raw CAD units, before `scale_to_si`.
- `{ "kind": "bbox", "min": [3 numbers], "max": [3 numbers], "tol": number }`:
  `tol` defaults to `1e-4` and must be finite and positive. Each axis must
  satisfy `min[d] <= max[d]`. Resolves to entities of the group dimension
  whose bounding box is fully contained in the expanded box
  `[min - tol, max + tol]`.
- `{ "kind": "all" }`: resolves to every entity of the group dimension.

Resolution rules:

- A `plane` or `bbox` selector that resolves to more than one entity raises
  blocking confirmation `ambiguous_selector` with field
  `groups[i].selector`, message naming the matched entity ids, and
  resolution "replace with entity_ids listing the intended entity ids".
  This is the BC face assignment ambiguity gate. `entity_ids` and `all` are
  explicit declarations and are never ambiguous.
- A selector that resolves to zero entities is not a validation error and
  does not block planning. Mesh generation proceeds, the empty physical
  group has zero elements, and mandatory check
  `empty_physical_group:<name>` fails closed with exit 8. This reproduces
  the reference empty-group behavior.
- Selector coordinate values and tolerances are in raw CAD coordinates, in
  the spec `units` system. If `scale_to_si` is true, the recipe applies the
  scale to gmsh sizes only; group membership is already resolved to entity
  ids, so selector values are not scaled in the recipe.
- Group declarations are emitted in spec order. Physical group id assignment
  is deterministic: sequential by declaration order starting at 1.

## 6. Sizing, quality gates and verification

### 6.1 Mandatory verification checks

Every mesh generation attempt is verified fail closed. Mandatory checks:

| Check id | Condition |
|---|---|
| `gmsh_run` | gmsh process exited with status 0 and wrote the mesh file; timeout is handled separately as exit 5 |
| `msh_parse` | output is ASCII MSH 4.1 and parses cleanly with finite node coordinates |
| `nonzero_mesh` | node count > 0 and domain element count > 0 |
| `expected_elements` | all non-point mesh elements are supported kinds for the requested dimension and order: 3D order 1 Tet4, 3D order 2 Tet10, 2D order 1 Tri3, 2D order 2 Tri6 for domain; Tri3/Tri6 boundary in 3D; Line2/Line3 boundary in 2D |
| `domain_group_coverage` | every domain element belongs to exactly one domain-dimension physical group |
| `empty_physical_group:<name>` | one check per declared group; element count of the group is >= 1 |
| `degenerate_elements` | zero degenerate non-point elements; measure threshold is 1e-18 for triangles and 1e-22 for tetrahedra |
| `negative_jacobian` | zero non-point elements with non-positive Jacobian determinant at any sample point |
| `target_elements` | present only when `target_elements` is used; achieved count is within `element_count_tolerance` of the target after at most 3 adjustments |

Each check record has `id`, `mandatory: true`, `status` (`pass` or `fail`),
`value`, `limit`, `comparison` (`le`, `ge`, `eq_true`), `unit`, `detail`, and
`override: false`. A mandatory check cannot be skipped. If a check cannot be
evaluated, it fails with detail.

Check ordering is fixed: `gmsh_run`, `msh_parse`, `nonzero_mesh`,
`expected_elements`, `domain_group_coverage`, then per-group checks in spec
order, then `degenerate_elements`, `negative_jacobian`, optional quality
gates in schema order (`min_elements`, `max_elements`,
`min_scaled_jacobian`, `max_aspect_ratio`), then `target_elements` when
present.

### 6.2 Optional quality gates

- `min_elements`: fails when `domain_elements < min_elements`.
- `max_elements`: fails when `domain_elements > max_elements`.
- `min_scaled_jacobian`: fails when the minimum scaled Jacobian over all
  domain elements is less than the gate. Scaled Jacobian at a sample point is
  `det(J) / (|J_col0| * |J_col1| * |J_col2|)` for 3D and
  `det(J) / (|J_col0| * |J_col1|)` for 2D, where J is the shape function
  Jacobian at the element vertices and centroid. It is signed and lies in
  [-1, 1]. Linear elements use their constant Jacobian; quadratic elements
  are sampled at vertices and centroid with full quadratic shape functions.
- `max_aspect_ratio`: fails when the maximum over domain elements of
  `longest corner edge / shortest corner edge` exceeds the gate. Corner edges
  are the 6 edges of a tetrahedron or 3 edges of a triangle using corner
  nodes only; degenerate edges make the element fail earlier.

Geometry quality is checked on domain elements for scaled Jacobian and
aspect ratio. Degenerate elements and non-positive Jacobians are checked on
all non-point elements, including boundary elements used by future solver
boundary conditions.

### 6.3 Failure behavior

- Mandatory check failure: stage the run artifacts, publish a failed run
  directory atomically containing `result.json` with `verdict: "failed"`,
  `failed_checks`, `plan.json`, `approval.json`, `recipe.geo` when written,
  and logs; exclude `mesh.msh`, `starter_case.json`, `signoff.json`,
  `report.md` and `report.html`. Exit 8 with structured error code
  `verification_failed` and `next` pointing to `anvil result <run_dir>`.
- gmsh process exited nonzero or did not write the mesh: check `gmsh_run`
  fails; same exit 8 failed publication path.
- gmsh timeout: exit 5 with error code `timeout`; no run directory is
  published and no verified claim is made.
- Missing gmsh binary: exit 2 with error code `dependency_missing` and next
  `anvil doctor`; no run directory is created. This is distinct from a
  present gmsh process that fails.
- CAD tessellation failure during inspect/plan: exit 2 with
  `geometry_error`; no run directory is created.

## 7. Command surface

All contract commands print compact JSON on stdout. `--pretty` changes
whitespace only. `--json` is accepted as a no-op for compatibility. Unknown
flags are `usage_error` exit 2. These compact target sizes apply:
`capabilities`, `doctor`, `help <topic>`, `check`, `plan`, `run` summary and
`result` summary at most 2048 bytes. Full evidence lives in files and is
reachable with `--full` or by reading the run directory.

| Verb | Purpose | Default stdout |
|---|---|---|
| `version` | product, contract, schemas and toolchain identity | compact object |
| `capabilities` | registry of targets, formats, verbs, selectors, checks, gates, exit codes and defaults; `--section`, `--all` | compact <= 2048 bytes |
| `doctor` | host OS, architecture, logical CPUs, gmsh discovery and version, balanced defaults, readiness, hint when not ready | compact <= 2048 bytes; exit 0 when diagnosis completes |
| `inspect <target>` / `geometry inspect <target>` | CAD through gmsh OpenCASCADE or MSH 4.1 through Blood parser | compact geometry object |
| `check <spec>` | schema, domain, geometry unit, group resolution and confirmation validation; does not create output | compact object |
| `plan <spec> [--out DIR] [--overwrite] [--force] [--timeout-s N]` | validate, inspect geometry, resolve groups, estimate, approval mode, `plan_hash`, confirmations | compact <= 2048 bytes |
| `run <spec> [--approve <plan_hash>] [--out DIR] [--overwrite] [--force] [--timeout-s N]` / `mesh generate ...` | validate, plan, approve by policy, run gmsh, verify, publish; reuse verified same-plan output | compact run summary <= 2048 bytes |
| `result <run_dir> [--full]` | read result.json, compact summary or complete result | compact summary or full JSON |
| `report <run_dir>` | render deterministic report.md and report.html from result facts | compact written artifact list |
| `vv [--list] [--run] [--out DIR]` | list pack or run built-in benchmarks; manifest returned and optionally written | compact object |
| `batch <manifest.json> [--out DIR]` | run listed specs sequentially under per-job policy; failing jobs continue; writes batch.jsonl | compact final object with per-job verdicts |
| `help [<topic>]` | machine-readable verb summary and flags | compact <= 2048 bytes |
| `mcp` | JSON-RPC 2.0 stdio server; tools generated from registry | JSON-RPC on stdio |

Aliases:

- `geometry inspect` and `inspect` are identical.
- `mesh generate` and `run` are identical.
- The canonical output and help text advertise both pairs. Verb aliases never
  change plan hashes or outputs.

Conventions:

- Default output directory is
  `<spec_dir>/runs/<id>-<first 12 chars of plan_hash>`. `--out` selects an
  explicit directory.
- `--force` is accepted as an alias for `--overwrite`. Both mean overwrite
  the target output directory after approval. The flag is part of the plan
  hash.
- `--timeout-s` overrides `resources.timeout_s` for that plan and run.
- `--section` on capabilities returns one named section. `--all` returns the
  full registry; these forms are not held to the 2048 byte default target.
- `check` accepts a mesh spec only. There are no acceptance criteria in
  meshing; a run directory summary is read with `result`.

## 8. Approval policy and plan hash

`plan` classifies a valid spec into one of three approval modes:

| Mode | Condition | `run` behavior |
|---|---|---|
| (no plan) | Validation fails. | `check`, `plan` and `run` exit 2 with the structured error; no plan hash is issued. |
| `blocked` | One or more blocking confirmations remain: `units_inferred`, `units_mismatch`, or `ambiguous_selector`. | `run` exits 4 with `confirmation_required`, lists `confirmations_needed`, and publishes nothing. `--approve` cannot bypass it. |
| `confirm` | No blocking confirmations, but explicit consent is needed: `--overwrite` or `--force`, `timeout_s > 600`, estimated domain elements > 2,000,000, or target output directory exists without a reusable verified same-plan result (reason `output_exists`). | Without matching `--approve <plan_hash>`: exit 4 `approval_required` with hash and reasons. With matching hash: runs and records `mode: "explicit"`. |
| `auto` | Validation passes, no blocking confirmations, within balanced defaults, target output absent or reusable verified same-plan result, no overwrite. | Runs headlessly and records `mode: "auto"`. If `--approve` is supplied, it must match the plan hash or the run is refused with exit 4 `approval_mismatch`. |

References to "Crucible semantics": auto mode runs without `--approve`; the
alternative strict gate that requires `--approve` on every mesh generation
is not used.

Reuse:

- If the target output directory contains a `result.json` with the same
  `plan_hash` and `verdict: "verified"`, and neither overwrite nor force was
  requested, `run` returns the compact run summary with `reused: true`
  without invoking the gmsh mesher. Reuse requires the current spec and
  geometry hashes and gmsh version to reproduce the same `plan_hash`.
- If the output directory exists for a different plan, is incomplete, or
  holds a failed result, `run` refuses with `output_exists` exit 4 unless
  `--overwrite` (or `--force`) was requested during planning and approved.
- `plan` marks `output_exists` as a confirm reason when the target exists
  and is not a reusable verified same-plan result.

Balanced defaults:

- `profile`: `balanced`.
- `timeout_s`: 600.
- `threads`: 1 (fixed; not configurable in the first slice).
- Maximum estimated domain elements without confirmation: 2,000,000.
- Approval reasons are stable strings: `unresolved_confirmations`,
  `overwrite_requested`, `force_requested`,
  `resources_above_balanced_default`, `output_exists`,
  `estimated_elements_above_balanced_default`.

`plan_hash` is the lowercase hex SHA-256 of a canonical compact UTF-8 JSON
object containing:

- schema `anvil.plan-hash.v2`;
- canonical resolved spec in declared units: id, geometry path string,
  geometry SHA-256, units, `scale_to_si`, target, dimension, element_order,
  output_format, resolved sizing (kind, element_size or target_elements and
  tolerance, min_size, max_size), groups with resolved selectors, quality
  gates, units acknowledgement, resources;
- geometry SHA-256;
- gmsh version string and gmsh policy string: ASCII MSH 4.1, OpenCASCADE
  factory, algorithm 2D 6, algorithm 3D 1, one thread, non-recombined
  elements, second order complete;
- target output path (resolved absolute path);
- overwrite flag;
- timeout seconds;
- approval policy id `anvil-approval-v2` and build implementation version.

Timings, host load, process ids and wall clock are excluded. Any change to
spec, geometry bytes, gmsh version, flags, output path or implementation
version changes the hash.

## 9. Exit codes and errors

Unified workspace exit taxonomy:

| Exit | Code class | Meaning |
|---|---|---|
| 0 | `ok` | Completed and verified, or read-only command succeeded |
| 1 | `error` | Internal or unexpected error (product defect) |
| 2 | `invalid_input` | Usage, schema, validation, unsupported feature, missing dependency, geometry or I/O error |
| 3 | `diverged` | Reserved; no numerical solver path in this slice |
| 4 | `refused` | Confirmation, approval, mismatch, output exists, policy refusal |
| 5 | `cancelled` | gmsh timeout or signal interruption |
| 8 | `verification_failed` | Mandatory mesh check failed, or `vv` benchmark failed |

Structured error object, present on stdout for every non-zero exit:

```json
{
  "error": {
    "code": "validation_error",
    "message": "groups[0].selector resolves to no entities",
    "field": "groups[0].selector",
    "hint": "use entity_ids or a selector that matches a CAD face",
    "exit_code": 2,
    "next": [
      { "cmd": "anvil inspect bracket.step", "why": "list CAD entity ids and bounding boxes" }
    ]
  }
}
```

Error codes by class:

- Exit 1: `internal_error`.
- Exit 2: `usage_error`, `schema_error`, `validation_error`, `not_supported`,
  `io_error`, `bad_mesh`, `bad_units`, `dependency_missing`,
  `geometry_error`.
- Exit 4: `confirmation_required`, `approval_required`,
  `approval_mismatch`, `output_exists`, `policy_refused`.
- Exit 5: `timeout`, `cancelled`.
- Exit 8: `verification_failed`.

`dependency_missing` includes a hint naming gmsh installation or `GMSH_BIN`,
and `next` with `anvil doctor`. `doctor` exits 0 when the diagnosis completes
even if `ready` is false; it reports `gmsh_found: false`, `ready: false`,
`gmsh_path: null`, `gmsh_version: null` and a `hint`.

## 10. Run directory and artifacts

Published atomically from a hidden sibling staging directory named
`.anvil_stage_<id>_<pid>` beside the target output directory. On verified
success the stage directory is renamed to the target. On approved overwrite,
the existing published directory is moved aside and removed only after the
new directory is published; a failed run never mutates an existing published
directory without overwrite approval.

Verified run layout:

```text
<run_dir>/
  result.json          anvil.result.v2, deterministic
  signoff.json         anvil.signoff.v2, deterministic
  plan.json            anvil.plan.v2, deterministic
  approval.json        anvil.approval.v2, deterministic
  recipe.geo           final gmsh recipe, deterministic
  mesh.msh             ASCII MSH 4.1, deterministic
  starter_case.json    crucible.case.v2 starter, only for 3D order 2; omitted otherwise
  report.md            deterministic report
  report.html          self-contained deterministic report
  logs/
    gmsh.log           gmsh stdout and stderr per attempt
    timing.json        wall times, attempt counts, host, gmsh path; excluded from hashes
```

Failed verification run layout (`verdict: "failed"`, exit 8):
`result.json`, `plan.json`, `approval.json`, `recipe.geo` when a recipe was
written, `logs/gmsh.log`, `logs/timing.json`. No `mesh.msh`, no
`starter_case.json`, no `signoff.json`, no reports.

`result.json` schema `anvil.result.v2` contains:

- `schema`, `run_id` (`<id>-<first 12 chars of plan_hash>`), `id`.
- `verdict`: `verified` or `failed`.
- `approval`: `{mode, plan_hash}`.
- `plan_hash`, `spec_sha256`, `geometry_sha256`, `mesh_sha256` (empty string
  on failed runs without a mesh), `recipe_sha256`.
- `target`, `dimension`, `element_order`, `output_format`.
- `units` (mesh coordinate units: `m` or `mm`), `units_basis`,
  `scale_to_si`, `geometry_units_inferred`, `geometry_units_basis`.
- `sizing`: requested kind and values, resolved recipe characteristic sizes,
  attempts, achieved domain elements, target tolerance when applicable.
- `gmsh`: version and policy string.
- `num_nodes`, `domain_elements`, `boundary_elements`, `num_elements`
  (domain plus boundary, excluding point elements), `element_types` map.
- `physical_groups`: array of `{name, dim, elements}` in spec order,
  including zero-element groups on failed runs.
- `metrics`: numeric map containing `domain_elements`, `boundary_elements`,
  `num_nodes`, `min_scaled_jacobian`, `max_aspect_ratio`, `mesh_volume`
  (coordinate units cubed, from domain elements), `bbox_volume`,
  `solid_volume`, `free_volume`.
- `checks`: ordered check records as in Section 6.1.
- `failed_checks`: array of failed check ids, empty on verified runs.
- `quality_gates`: effective gate values or nulls.
- `artifacts`: array of `{path, media_type, size, sha256}` for published
  content artifacts excluding `result.json`, `approval.json` and
  `logs/timing.json`.
- `explanation`: deterministic sections `intent`, `method`, `verification`,
  `not_checked`, `prohibited_conclusions`, `next_steps`, `caveats`.
- `limitations`: ids and summary strings from `docs/anvil-limitations.md`.
- `caveats`: array of stable strings.
- `evidence_hash`: SHA-256 over deterministic result facts: verdict, plan
  hash, spec, geometry, mesh and recipe hashes, check statuses and values,
  metrics in fixed order.
- `starter_case`: null or path string `"starter_case.json"`.

`signoff.json` schema `anvil.signoff.v2` contains: product and contract
versions, schema versions, `run_id`, `id`, `verdict`, `approval_mode`,
`plan_hash`, `spec_sha256`, `geometry_sha256`, `mesh_sha256`,
`recipe_sha256`, units basis, mesh units, target, dimension, element order,
output format, sizing summary, gmsh version and policy, physical groups,
element counts, metrics, `checks_total`, `checks_passed`, `failed_checks`,
caveats, limitations, determinism statement
`{threads_used: 1, deterministic_mesh_hash: true}`, artifact hashes
(including `result.json`, reports, mesh, recipe and starter case), and
`evidence_hash`. It exists only for verified runs.

`plan.json` records the resolved plan: schema `anvil.plan.v2`, id, target,
dimension, element_order, output_format, geometry and spec hashes, gmsh
version, sizing summary, estimated elements, effective gates, resources,
output path, overwrite flag, approval mode and reasons, confirmations,
assumptions, `plan_hash`, and build implementation version.

`approval.json` records schema `anvil.approval.v2`, approval mode
(`auto` or `explicit`), `plan_hash`, whether `--approve` was supplied, list
of resolved confirmation ids with acknowledgement reasons, approval policy id
and build implementation version.

Determinism definition: same spec bytes, geometry bytes, gmsh version,
build identity, platform, flags and output path produce identical
`plan_hash`, `mesh_sha256`, `recipe_sha256`, `evidence_hash`, `result.json`,
`signoff.json`, `starter_case.json`, `report.md` and `report.html`. Timings
and host data are confined to `logs/timing.json` and never enter hashed
content. Cross-platform bit identity is not claimed.

## 11. Starter case generation

When a verified run has `target == crucible`, `dimension == 3`,
`element_order == 2`, and domain elements are Tet10, the run writes
`starter_case.json` with schema `crucible.case.v2`:

- `schema`: `crucible.case.v2`.
- `name`: spec `id`.
- `mesh`: `{ "path": "mesh.msh", "format": "msh41" }`.
- `units.system`: `si` when mesh units are `m`; `mm_t_s` when mesh units are
  `mm`.
- `analysis`: `{ "type": "static_linear", "formulation": "solid_3d" }`.
- `materials`: one placeholder aluminum entry, id `material`, `nu` 0.33,
  `E` 6.89e10 Pa and `rho` 2700.0 kg/m3 for `si`, or `E` 68900.0 MPa and
  `rho` 2.7e-9 t/mm3 for `mm_t_s`.
- `assignments`: one entry per domain group in spec order, each bound to
  `material`.
- `constraints`: one fixed constraint on the first boundary group in spec
  order, `dofs: ["all"]`, `value: 0.0`.
- `loads`: when a second boundary group exists, one `pressure` load on that
  second group with `value: 1.0` in the declared stress unit. When only one
  boundary group exists, `loads` is empty and
  `analysis.allow_zero_load: true` is set so a `static_linear` case remains
  valid.
- No acceptance criteria are invented. The file is explicitly a starter
  template; material, loads, constraints and boundary roles MUST be reviewed
  before solving.

The starter case MUST pass `crucible check` against the generated
`mesh.msh`. For `element_order == 1` (Tet4) or dimension 2 (Tri3/Tri6), no
starter case is written because the current Crucible v2 slice supports T10
and H8 solids and Q4/Q8 planes, not Tet4 or triangles. `starter_case` is
null and the result explanation records this gap.

## 12. V&V, report, batch and MCP

V&V pack `vv-anvil-v2`:

- `vv_anvil_inspect_step_bracket`: inspects the bracket STEP fixture; expects
  7 surfaces, bbox 0.08 by 0.04 by 0.02 within tolerance, inferred unit
  `mm`, positive solid volume less than bbox volume, and both blocking
  confirmations. A gmsh-required benchmark.
- `vv_anvil_generate_t10_bracket`: plans and generates a T10 verified mesh
  from the bracket fixture; expects verified verdict, nonempty groups,
  Tet10 domain elements, minimum scaled Jacobian above the example gate, and
  repeatable mesh hash across two output directories. A gmsh-required
  benchmark.
- `vv_anvil_empty_group_fails_closed`: plans a spec with a plane selector
  that matches no face; expects plan success and run exit 8, verdict
  `failed`, failed check `empty_physical_group:<name>`, and no mesh. A
  gmsh-required benchmark.

`vv --list` returns pack metadata. `vv --run` runs benchmarks through the
same inspect/plan/run code paths and returns pass or fail counts; any failed
benchmark exits 8 with `verification_failed`. `--out DIR` writes
`vv_manifest.json` with benchmark ids, expected and measured values,
tolerances, pass status, sources and artifact hashes.

`report <run_dir>` renders deterministic `report.md` and self-contained
`report.html` from `result.json` and `plan.json` facts. It writes both files
and returns a compact object with written paths and artifact hashes. Reports
contain no timestamps and no plots in this slice.

Batch manifest schema `anvil.batch.v2`:

```json
{
  "schema": "anvil.batch.v2",
  "specs": ["specs/a.json", "specs/b.json"],
  "out_dir": "runs/batch-01",
  "resources": { "timeout_s": 600 }
}
```

Rules: specs resolve relative to the manifest file; each job runs
sequentially under the normal approval policy into `<out_dir>/job_<i>`; a
failing or refused job does not stop later jobs; `batch.jsonl` records one
JSON event per job with `job`, `spec`, `exit_code`, `run_dir`, `verdict` and
`reused`; the stdout object has schema `anvil.batch.v2`, `jobs`, `passed`
and `failed`. Auto approval applies per job; confirm and blocked jobs are
reported refused with their reasons and do not block the rest.

MCP: `anvil mcp` serves JSON-RPC 2.0 over stdio. Tools are generated from
the registry: `version`, `capabilities`, `doctor`, `inspect`, `check`,
`plan`, `run`, `result`, `report`, `vv`, `batch`. Each call returns one
compact JSON payload in `content[0].text`, with `isError` true for non-zero
exit codes. `run` accepts `spec`, `out`, `approve`, `overwrite`, `force` and
`timeout_s` and applies the identical approval policy as the CLI. Closing
stdin or killing the server ends the loop; no partially published run
directory is left visible.

## 13. Exclusions and planned milestones

Declared `planned`, rejected with `not_supported` in the first slice:

- `bloodcfd` target and fluid meshing: MSH 2.2 and SU2 output, boundary
  layers, wall group handling, solver marker export. Second milestone.
- STL, MSH 2.2 and SU2 inspection.
- Non-tetrahedral 3D meshes, quad or mixed 2D meshes, boundary layers and
  mesh sizing fields beyond uniform characteristic length bounds.
- Multiple material or domain regions with distinct data beyond named
  physical groups; partition validation exists, but solver material mapping
  is a later integration feature.
- `sweep`, `gci`, `convert`, `case new`.
- Drift detection on `result` and `report`, run directory inspection through
  `inspect`, and incremental reuse after gmsh version change.
- Plot generation for meshes.

Not in scope for this member: solving FEA or CFD; editing Crucible or shared
packages; linking Gmsh or OpenCASCADE; any runtime download of gmsh.

## 14. Limitations register

The limitations register lives in `docs/anvil-limitations.md` and is
referenced by content path in every result and sign-off pack. Initial
entries:

- A-L001: tetrahedral 3D and triangular 2D elements only; no hexahedra,
  prisms, quads, shells or mixed meshes.
- A-L002: `crucible` target only; no `bloodcfd` fluid mesh, MSH 2.2, SU2 or
  boundary layers in this slice.
- A-L003: external gmsh 4.x is required; no internal geometry kernel and no
  meshing when gmsh is absent.
- A-L004: volume, area, centroid and normal values come from a fixed
  resolution tessellation and are estimates, not exact CAD mass properties.
- A-L005: coordinate units are meters or millimeters only; other CAD units
  require acknowledgement and manual conversion.
- A-L006: no automatic mesh adaptation, refinement, healing, boolean
  operations or embedded coarse meshes.
- A-L007: starter case is a placeholder template; material, loads,
  constraints and boundary roles require engineering review.
- A-L008: no drift detection in `result` and `report`; rerun to refresh
  hash comparison.
- A-L009: deterministic hashes are claimed for the same gmsh version, build,
  platform, flags and paths, not across platforms or gmsh versions.
- A-L010: Blood 0.0.22 is a pre-alpha toolchain; upgrades are deliberate and
  verified by the full Anvil suite.

## 15. Decisions for sign-off

Sign-off confirms:

1. Crucible approval semantics (`auto` runs headlessly; `confirm` needs the
   exact plan hash; `blocked` cannot be approved) with the first-slice
   confirmation and confirm reasons in Section 8.
2. Blocking confirmations for inferred or mismatched units, and blocking
   confirmation for ambiguous implicit selectors resolving to multiple
   entities; empty selectors resolve and fail closed at verification.
3. Inspect volume semantics: bbox volume, solid volume from tessellation,
   free volume as bbox minus solid, plus per-volume entity details.
4. Element scope: 3D Tet4/Tet10 and 2D Tri3/Tri6; starter case only for 3D
   T10.
5. Target sizing: `element_size` or `target_elements` with bounded
   deterministic adjustment and fail-closed count tolerance.
6. Quality gates: mandatory checks plus optional min/max element counts,
   minimum scaled Jacobian and maximum corner edge aspect ratio.
7. Missing gmsh behavior: `doctor` exits 0 with readiness and hint; commands
   needing gmsh exit 2 `dependency_missing`; gmsh process failure or missing
   mesh output exits 8 with a published failed result.
8. Workspace names: schema `anvil.mesh-spec.v2`, target `crucible`
   (supported) and `bloodcfd` (planned); output format `msh41` only; inspect
   supports STEP, BREP, IGES and MSH 4.1.
9. Both reference and Crucible verb spellings accepted: `geometry inspect`
   and `inspect`, `mesh generate` and `run`.
10. First-slice exclusions and limitations register as Sections 13 and 14.
