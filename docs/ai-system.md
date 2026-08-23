# AI system

## Vision adapters (backend/app/vision/engine.py)

Models are never hardcoded as available. `get_vision_adapter()` resolves:

1. **HeuristicVisionAdapter** (default, always available) — describes the scene from
   spectral-index statistics: vegetated/water/built-up fractions with the exact
   thresholds stated, plus a linear-structure check (elongation ratio of built-up
   components). All scores state their basis ("fraction of scene pixels…",
   "elongation ratio… heuristic"). Deterministic; no neural network.
2. **CLIPAdapter** (`ORBITAL_VISION_ADAPTER=clip`, requires torch + transformers) —
   zero-shot scene scoring against remote-sensing prompts. Reported scores are the
   model's actual softmax similarities, labelled with the model name, and described as
   whole-scene similarities, not localized detections. If loading fails, the system
   falls back to the heuristic adapter and reports that adapter honestly.

Language convention enforced across the codebase: "Model detected a pattern consistent
with X" — never "X definitely occurred."

## Grounded assistant (backend/app/services/assistant.py)

Intent-routed template NLG over the investigation's computed metrics. Because answers
are synthesized only from stored numbers, detections and hypotheses, the assistant
cannot hallucinate geography. Each answer:

- prefixes each statement with its evidence class (DERIVED / DETECTED / AI DETECTED /
  INFERRED / PREDICTED),
- cites evidence IDs (E01…),
- responds "I cannot determine this reliably from the available imagery." when no
  computed metric covers the question.

An external LLM can be substituted behind the same contract (must receive only the
investigation JSON as context and must return citations); none is assumed available.

## Multi-agent design

Agents are real units of computation, not decorative (orchestrator.py):
VegetationAgent (NDVI), GeoAgent (NDWI, built-up, spatial stats), ChangeAgent
(detection), VisionAgent (adapter), TemporalAgent (series + OLS), EvidenceAgent
(claim→evidence links + confidence), ReportAgent (rendering), Orchestrator (scene
resolution, hypotheses). The execution trace records real wall-clock timestamps and
durations for each step; failures are recorded with status="failed".

## Confidence model (documented heuristic)

- `model_score`: mean of adapter detection scores, with the score basis quoted.
- `data_quality`: OBSERVED vs SYNTHETIC from provenance.
- `temporal_coverage`: HIGH ≥5 scenes, MEDIUM ≥3, else LOW.
- `evidence_strength`: HIGH ≥3 regions and >2% area changed; MEDIUM ≥1 region; else LOW.

Components are reported separately and the API note forbids collapsing them into a
single "accuracy" figure.
