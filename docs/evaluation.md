# Evaluation

## Test suite (backend/tests — 47 tests)

- **Geometry/CRS**: bbox validation & intersection edge cases, Web-Mercator round-trips,
  haversine against a known Delhi–Mumbai distance, spherical area against the 1°
  equatorial cell, pixel↔lonlat corner mapping.
- **Indices**: NDVI sign/bounds and zero-division safety, NDWI water response, built-up
  indicator range and vegetation rejection.
- **Change detection**: scripted-story detection (2019→2025 must yield vegetation loss),
  identical-scene null result, shape-mismatch and unknown-method errors, all five
  methods executing.
- **Providers**: SYNTHETIC labelling, out-of-region empties, date filtering, raster
  shape/range/determinism, sub-window reads, unknown-scene errors, preview rendering,
  registry resolution.
- **Anomaly/prediction**: baseline statistics, level labels, no-causal-claim note,
  PREDICTED labelling, insufficient-data error.
- **API contract**: health, scenes, provenance, invalid bbox (422), empty region
  honesty, previews, coordinate/gazetteer search, change analysis + artifact, same-scene
  and invalid-date rejection, no-imagery 404, full investigation structure (trace all
  done with real durations, evidence-kind whitelist), component-wise confidence, report
  honesty labels ("SYNTHETIC DEMONSTRATION DATA", "DATA SOURCE", "MODEL USED",
  "LIMITATIONS", "PREDICTED (NOT OBSERVATION)"), all four export formats, grounded
  assistant answers + honest refusal, anomaly endpoint, experiments, annotation CRUD +
  invalid-geometry rejection.

## Method-comparison experiments

The Research Lab runs all baselines on one scene pair and reports real runtimes,
changed area/fraction, region counts and magnitudes side by side. No method is treated
as ground truth; the demo data's scripted story acts as a qualitative reference only.

## What has NOT been evaluated

- No quantitative accuracy/precision/recall figures are reported anywhere, because no
  labelled ground truth exists in this prototype. Publishing such numbers without ground
  truth would violate the project's honesty rules.
- The heuristic vision adapter has no benchmark; its outputs are statistics, not learned
  detections, and are labelled accordingly.
