# postprovision.d: extension steps for later features

The post-provision hook (`infra/hooks/jrhooks/postprovision.py`) runs the core steps, then every
module in this folder whose file name matches `NN-<name>.py`, in lexical order, then the summary.

Contract for an extension module:

- Expose `run(ctx) -> dict`. `ctx.get(KEY)` reads azd env values and provisioning outputs;
  `ctx.role_assignments_deployed` tells whether ARM role assignments exist.
- Return a dict valid against `infra/contracts/postprovision-step.schema.json`
  (`step` like `50_playbooks`, `owner` like `008-playbook`, `status` pass, warn, fail or skip,
  `summary`, `durationMs`). `jrhooks.postprovision.result()` builds one.
- Be idempotent (PUT with the full definition, or compare then write) and never print secrets.
- Use `jrhooks.azure.request()` / `arm()` for REST calls with retry.

First consumer: feature 008 adds the playbook upload and the `jr-playbook-agent` prompt agent on
top of `kb-umkm-playbook` and `jr-kb-playbook-mcp`.
