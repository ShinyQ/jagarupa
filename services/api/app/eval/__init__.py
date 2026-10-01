"""Evaluation slice (feature 016): golden set, eval tenant, runner, judge, metrics and gates.

Eval runs execute only in the server-configured eval tenant (`EVAL_TENANT_ID`, system actor
`svc-eval`); platform documents live in `tenants` partition `_platform` and per-brief results in
`runs` partition `t-jr-eval`. Operator routes are guarded by `ops_guard.require_platform_ops`.
"""
