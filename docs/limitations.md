# Limitations

Stated plainly, because scientific honesty is the product:

1. **Demo data is synthetic.** The Vardan Basin scenes are procedurally generated and
   labelled SYNTHETIC everywhere. They validate the pipeline, not real-world accuracy.
2. **No ground truth.** No accuracy metrics are claimed anywhere in the system.
3. **Change-type labels are heuristics.** Spectral-delta argmax, not a trained
   classifier; every region carries a note saying so.
4. **Built-up index approximates NDBI** without SWIR; documented as heuristic.
5. **Registration** is verified only by grid identity; real multi-sensor co-registration
   (feature matching, resampling) is roadmap work.
6. **STAC raster download is not implemented** — catalog search + metadata only. The
   provider returns honest empties/errors when offline.
7. **The assistant is template-NLG**, not a full VLM dialogue system. This is a
   deliberate trade: zero hallucination at the cost of linguistic flexibility. The
   adapter contract for plugging an LLM/VLM is documented in ai-system.md.
8. **Prediction is linear extrapolation** with residual bands; it cannot anticipate
   regime changes and is labelled as such on every surface.
9. **Anomalies are statistical outliers** relative to the region's own series — small
   sample sizes (6 pairs in demo) make z-scores indicative, not rigorous.
10. **Auth is optional API-key based** in the prototype (off in demo mode); production
    would need real user auth (OIDC), per-object authorization and audit logging.
11. **In-memory artifact cache** for heatmaps resets on restart; Docker deployment is
    wired for MinIO but artifact persistence there is roadmap work.
12. **3D globe (CesiumJS) and PDF export** are roadmap items, listed as such in the UI —
    not fake buttons.
