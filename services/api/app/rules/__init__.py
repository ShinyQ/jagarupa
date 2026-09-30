"""Rules packs and compliance engine (feature 008).

Packs are data (`services/api/rules_packs/`, published to Cosmos `rules_packs`); evaluators are the
only code. `RulesHookImpl` (hook_impl.py) implements the 006 `RulesHook` protocol plus the 008
additive methods and is registered at api startup. UMKM only: there is no tier layer.
"""
