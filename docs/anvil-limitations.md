# Anvil Known Limitations Register

Status: initial register for the first verified slice. Date: 2026-12-24.

Every Anvil result and sign-off pack references this register by path and
content hash. An entry is removed only when the corresponding capability,
benchmark and verification evidence ship.

| Id | Limitation | Scope impact | Planned resolution |
|---|---|---|---|
| A-L001 | Tetrahedral 3D (Tet4, Tet10) and triangular 2D (Tri3, Tri6) elements only | Hexahedral, prism, quad, shell and mixed meshes are out of scope | Recombination and higher-order element round with tests |
| A-L002 | `crucible` target only; no `bloodcfd` fluid meshes, MSH 2.2, SU2 or boundary layers | Wall-resolved CFD meshing is out of scope | Second milestone CFD fluid path |
| A-L003 | External gmsh 4.x is required | No meshing or CAD inspection when gmsh is missing | Documented dependency; no internal kernel planned |
| A-L004 | Areas, centroids, normals and volumes come from fixed resolution gmsh tessellation | Reported volumes are estimates, not exact CAD mass properties | Higher resolution or direct OpenCASCADE mass query if gmsh exposes it |
| A-L005 | Coordinate units are meters or millimeters only; other CAD units require acknowledgement and manual conversion | Inch or micron CAD files need conversion or explicit acknowledgement | Unit extension round with scale mapping |
| A-L006 | No automatic mesh adaptation, refinement, healing, boolean operations or embedded coarse meshes | Defective CAD and local refinement need external preparation | Later meshing feature rounds |
| A-L007 | Starter case is a placeholder template with placeholder material and load | Material, loads, constraints and boundary roles require engineering review | Typed case integration with richer mappings |
| A-L008 | No drift detection on `result` and `report` | Stale runs are detected by rerunning `plan` and comparing hashes | Drift flag round |
| A-L009 | Deterministic hashes hold for the same gmsh version, build, platform, flags and paths | Cross-platform or cross-version bit identity is not claimed | Version pinning and recorded provenance |
| A-L010 | Blood 0.0.22 is a pre-alpha toolchain | Upgrades may require code changes | Pinned toolchain and deliberate upgrades |
| A-L011 | Quadratic Jacobian sampling uses element vertices and centroid | Rare folds between sample points may be missed | Denser sampling or gmsh quality metrics round |
| A-L012 | `element_order` 1 generates Tet4 and has no Crucible starter case | Crucible v2 supports T10 and H8 solids only | Tet4 support in Crucible or starter conversion round |
| A-L013 | 2D meshes generate Tri3 or Tri6 and have no Crucible starter case | Crucible Q4/Q8 plane formulations are not wired to triangles | Quad recombination or triangle formulation round |
| A-L014 | MSH 4.1 inspection is read-only and MSH 2.2, SU2 and STL inspection are unsupported | Existing CFD mesh inspection needs another tool | CFD milestone and STL/SU2 readers |
| A-L015 | Batch runs jobs sequentially and meshing is single-threaded | Large batches do not use multiple cores | Deterministic parallel batch round with gmsh version checks |
