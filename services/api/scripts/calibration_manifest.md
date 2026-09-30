# Guardian calibration manifest (feature 007, T064)

Input of `scripts/calibrate_guardian.py --set <manifest.json>`. Images live under the non-tenant
prefix `platform/calibration/<setId>/` of the `assets` container (consented, fictional images
only; no customer data) and are downloaded next to the manifest before the run.

```json
{
  "setId": "day1-2026-10",
  "consent": {"attestedBy": "operator@company", "date": "2026-10-01", "fictionalOnly": true},
  "items": [
    {
      "path": "real/warung-01.jpg",
      "class": "real",
      "engine": null,
      "fidelityPairId": null,
      "gateLabels": {"SLP-G01": false, "SLP-G03": false}
    },
    {
      "path": "generated/gpt2-07.png",
      "class": "generated",
      "engine": "gpt-image-2",
      "fidelityPairId": "pair-07",
      "gateLabels": {"SLP-G01": true, "PROD-02": false}
    }
  ]
}
```

| Field | Meaning |
|---|---|
| `path` | image relative to the manifest |
| `class` | `real` (seller phone photo) or `generated` (raw engine output) |
| `engine` | engine id for per-engine overrides (`engines.<id>.checks` in the calibration file) |
| `fidelityPairId` | pairs an original cutout with a composited result (about 20 pairs) |
| `gateLabels` | human label per hard gate: `true` means the gate should fail (about 30 labels) |
| `gateOutcomes`, `firstPassScore`, `finalScore` | filled by the vision run on `dev` (optional offline) |
| `metrics` | filled by the script (per check id and metric); may be supplied for offline tests |

Target set (research R14): about 30 real, 30 generated, 20 fidelity pairs, 30 hard-gate labels;
about 60 vision calls when judging. The output is reviewed by a human and committed as
`config/guardian_calibration.yaml` with `status: calibrated` and a new version; the next run
records that version on every verdict.
