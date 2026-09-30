# Library validation set (calibration)

Input for `uv run python -m scripts.calibrate_library` (task T042). The script measures the code
metrics of every labeled photo offline (no Azure) and prints suggested thresholds for
`services/api/config/library.yaml` as a YAML snippet. Copy the values you accept into the config
and bump its `version`.

## Layout

- Photos (`.jpg`, `.jpeg`, `.png`, `.webp`, `.heic`, `.heif`) in this directory. Use only
  fictional or consented photos; do not commit real customer images.
- `labels.json`, shaped like `labels.example.json`. The example lists file names only; the
  images themselves are not in the repository.

## Label fields (per image)

| Field | Meaning | Used for |
|---|---|---|
| `file` | file name in this directory | all |
| `slot` | `photo` or `logo` | reference only |
| `band` | expected quality band `good`, `fair` or `poor` | `quality.bands`, blur limits |
| `tips` | expected retake tip ids (for example `RT-BLUR`) | `blurVarianceMin` from `RT-BLUR` photos |
| `sku` | product key; photos of the same product share it | `clusters.nameSimMin` |
| `productName` | name as the seller would write it | `clusters.nameSimMin` |
| `duplicateOf` | file name of the photo this one duplicates, or null | `duplicates.phashMax`, `phashOnlyMax` |
| `cutoutOk` | whether the product cutout should pass the checks | `--segment` agreement check |
| `framing` | optional framing score 0 to 100 (defaults to `quality.framingDefault`) | score |

## Running

```bash
cd services/api
cp seed/library/validation/labels.example.json seed/library/validation/labels.json  # then edit
uv run python -m scripts.calibrate_library
uv run python -m scripts.calibrate_library --segment   # also checks cutout rules (local rembg)
```

Image-vector thresholds (`imageCosMin`, `imageCosJoin`, `imageCosAlone`) need Azure Vision
vectors and are printed unchanged.
