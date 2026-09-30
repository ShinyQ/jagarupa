# Error codes (016)

Added to `services/api/app/core/errors.py` and `messages/{id,en}.json` (`errors.*`), 001 error envelope. Bahasa default.

| Code | HTTP | When | Bahasa message key example |
|---|---|---|---|
| `EVAL_FORBIDDEN` | 403 | Caller lacks the platform operations scope (tenant owner, demo session) | "Halaman ini khusus tim operasional." |
| `EVAL_RUN_ACTIVE` | 409 | An eval run is already queued or running | "Eval lain sedang berjalan ({evalRunId})." |
| `EVAL_RUN_NOT_FOUND` | 404 | Unknown eval run id | "Eval tidak ditemukan." |
| `EVAL_RUN_NOT_ACTIVE` | 409 | Cancel on a finished run | "Eval sudah selesai." |
| `EVAL_DATASET_UNKNOWN` | 422 | Unknown golden set version | "Versi golden set tidak dikenal." |
| `EVAL_DATASET_NOT_RUNNABLE` | 422 | Eval tenant not seeded or products not ready for this version | "Data eval belum siap. Jalankan seeding dulu." |
| `EVAL_BUDGET_EXCEEDED` | n/a (run event) | A cap stopped the run; run ends `partial` | "Batas anggaran eval tercapai." |
| `EVAL_SUMMARY_INVALID` | n/a (run state) | Summary failed schema validation; not published | "Ringkasan eval tidak valid, tidak dipublikasikan." |
| `EVAL_LABEL_DUPLICATE` | 409 | Same labeler labels the same result twice | "Kamu sudah memberi label ini." |
| `STUDY_SOURCE_INVALID` | 422 | Source eval run incomplete, not full suite, or missing default-engine outputs for study briefs | "Eval sumber belum lengkap." |
| `STUDY_NOT_DRAFT` | 409 | Stimuli change after the study opened | "Studi sudah dibuka." |
| `STUDY_INCOMPLETE` | 422 | Open requested while a brief lacks the JagaRupa or raw stimulus | "Stimulus belum lengkap." |
| `STIMULUS_TOO_LARGE` | 413 | Upload above 10 MB | "File terlalu besar (maks. 10 MB)." |
| `STUDY_LINK_INVALID` | 404 | Unknown, expired or revoked token, or study not open (single response) | "Tautan ini sudah tidak berlaku. Terima kasih!" |
| `RATING_DUPLICATE` | 409 | Pair already rated by this rater | "Pasangan ini sudah dinilai." |
| `RATE_LIMITED` | 429 | More than 60 study requests per minute per token | "Pelan-pelan ya, coba lagi sebentar." |
| `CALIBRATION_CONSENT_MISSING` | 422 | Image without consent attestation or people without consent tag | "Foto wajib punya persetujuan." |
| `CALIBRATION_LABEL_DUPLICATE` | 409 | Same labeler labels an image twice | "Kamu sudah memberi label foto ini." |
| `CALIBRATION_INCOMPLETE` | 422 | Export with unlabeled or disputed hard-gate images | "Masih ada foto yang belum disepakati labelnya." |
| `RUN_NOT_FOUND` | 404 | Trace requested for an unknown run | "Run tidak ditemukan." |
| `TRACE_EXPIRED` | 410 | Trace older than telemetry retention (30 days) | "Trace sudah kedaluwarsa (lebih dari 30 hari). Catatan audit tetap lengkap." |
