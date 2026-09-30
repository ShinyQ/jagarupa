"""Image engine layer (feature 005). `ImageService` is the only public entry point for later
features (006, 009): they build a `RenderPlan` and call `render()`; nothing calls a provider
adapter directly."""
