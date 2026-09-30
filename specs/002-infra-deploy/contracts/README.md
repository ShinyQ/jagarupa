# Contracts: 002 infra-deploy

Interfaces this feature exposes to other features, the pipeline and the Operator. All JSON Schemas are draft 2020-12, flat, with no `anyOf`, `oneOf` or `allOf`.

| File | Consumer | Enforced by |
|---|---|---|
| `environment.schema.json` | Operator, CD, preflight | `jrhooks.preprovision` validates azd env values against it |
| `resource-inventory.yaml` | convention check, teardown verify | `infra/tools/check_conventions.py` (CI) |
| `image-engines.json` | Bicep `imageEngines` param, api `IMAGE_*` settings (single allowlist `allowedUmkm`), 001 `config/image_engines.yaml` | CI test compares engine ids with 001's catalog |
| `role-matrix.md` | `modules/rbac/*` | reviewed; check script counts assignments per principal |
| `app-settings.md` | web, api, mcp code (001 and later) | CI check that every setting read by code is listed |
| `postprovision-step.schema.json` | later features adding `postprovision.d` steps | hook runner validates each step result |
| `workflows.md` | CI, CD, required checks | `actionlint`, `workflow-guard` job |
