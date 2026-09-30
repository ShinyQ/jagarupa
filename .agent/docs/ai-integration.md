# AI Integration

Last updated: 2026-09-30

> **Removed in feature 001.** The inherited template streaming chat runtime, provider client factory, tool calling, multimodal attachments and thread file search were deleted by `specs/001-platform-foundation`. Feature 001 makes no model calls.
>
> Microsoft Agent Framework workflows arrive with feature 006 (`specs/006-campaign-engine`) and run as run kinds on the shared run lifecycle (202 admission, fair queue, credits, resumable SSE). Model deployments, reasoning-effort ceilings and image engines are defined in `docs/deployment/00-conventions.md`; the api already validates the effort ceilings at startup and loads the image engine catalog (see [backend.md](backend.md)).
