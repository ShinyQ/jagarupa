"""Generate the fictional demo starter library photos for `t-umkm-busari` (FR-055, research R17).

Reads `seed/library/t-umkm-busari/shotlist.yaml`, renders heroes first on gpt-image-2
(images.generate), then every shot with a `reference` through images.edit with the hero bytes
so packaging and labels stay identical. Each output goes through the app's Content Safety image
check (`ImageSafety.analyze`, the same helper the image layer uses), is converted to a stripped
JPEG (quality 88, long edge at most 1536 px) next to the shot list, and `manifest.json` is
rewritten. A contact sheet (HTML plus one JPEG grid) is written to `--review-dir` for review.

Keys or identity mode follows `JR_AUTH_MODE` exactly like the AOAI provider (the client is built
by `ProviderRegistry`). Secrets are never printed.

Usage:
  uv run python -m scripts.generate_demo_photos [--only id1,id2] [--skip-existing] [--dry-run]
      [--review-dir PATH] [--max-calls 45] [--repost] [--sheet-only]
"""

from __future__ import annotations

import argparse
import asyncio
import html
import io
import json
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from app.core.config import DEMO_TENANT_ID, SERVICE_ROOT, get_settings
from app.images.capabilities import Size
from app.images.pricing import Usage

SEED_DIR = SERVICE_ROOT / "seed" / "library" / DEMO_TENANT_ID
SHOTLIST = SEED_DIR / "shotlist.yaml"
FONT = SERVICE_ROOT / "assets" / "fonts" / "inter" / "Inter-600.ttf"
DEFAULT_REVIEW_DIR = Path.home() / ".cache" / "jagarupa" / "demo-photos"
JPEG_QUALITY = 88
LONG_EDGE = 1536
# gpt-image-1 high/medium output token ratio (doc 10); gpt-image-2 has no published high count.
HIGH_OVER_MEDIUM = 4.0
RETRYABLE = {"throttled", "unavailable", "timeout"}


# Shot list -------------------------------------------------------------------------------------


@dataclass
class Shot:
    id: str
    file: str
    kind: str
    category: str
    slot: str
    consent: str | None
    size: Size
    quality: str
    prompt: str
    references: list[str] = field(default_factory=list)
    post: dict[str, Any] = field(default_factory=dict)

    @property
    def is_edit(self) -> bool:
        return bool(self.references)


@dataclass
class ShotList:
    engine: str
    shots: list[Shot]

    def get(self, shot_id: str) -> Shot:
        for shot in self.shots:
            if shot.id == shot_id:
                return shot
        raise KeyError(shot_id)


def _size(label: str) -> Size:
    width, height = (int(v) for v in str(label).lower().split("x"))
    if width % 16 or height % 16:
        raise ValueError(f"size {label} is not a multiple of 16")
    return Size(width=width, height=height)


def load_shotlist(path: Path = SHOTLIST) -> ShotList:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    defaults = raw.get("defaults", {})
    products = {k: " ".join(str(v).split()) for k, v in raw.get("products", {}).items()}
    style = " ".join(str(raw.get("style", "")).split())
    constraints = " ".join(str(raw.get("constraints", "")).split())
    ref_note = " ".join(str(raw.get("reference_note", "")).split())
    shots: list[Shot] = []
    for item in raw["shots"]:
        refs = item.get("reference") or []
        refs = [refs] if isinstance(refs, str) else list(refs)
        body = " ".join(str(item["prompt"]).format_map(products).split())
        parts = [style, body]
        if refs:
            parts.append(ref_note)
        parts.append(constraints)
        shots.append(
            Shot(
                id=item["id"],
                file=item["file"],
                kind=item["kind"],
                category=item.get("category", "other"),
                slot=item.get("slot", defaults.get("slot", "photo")),
                consent=item.get("consent", defaults.get("consent")),
                size=_size(item.get("size", defaults.get("size", "1024x1024"))),
                quality=item.get("quality", defaults.get("quality", "high")),
                prompt=" ".join(p for p in parts if p),
                references=refs,
                post=item.get("post") or {},
            )
        )
    ids = {s.id for s in shots}
    for shot in shots:
        for ref in shot.references:
            if ref not in ids:
                raise ValueError(f"{shot.id}: unknown reference {ref}")
            if shot.id == ref:
                raise ValueError(f"{shot.id}: references itself")
    return ShotList(engine=raw.get("engine", "gpt-image-2"), shots=shots)


# Cost --------------------------------------------------------------------------------------


class CostModel:
    """USD from the price table meters; provider usage when returned, else an estimate."""

    def __init__(self, pricing_path: Path, engine: str) -> None:
        raw = yaml.safe_load(pricing_path.read_text(encoding="utf-8"))
        eng = raw["engines"][engine]
        self.meters = eng["tokenMeters"]
        self.out_per_mp = dict(eng["outputTokensPerMP"])
        self.out_per_mp.setdefault("high", self.out_per_mp["medium"] * HIGH_OVER_MEDIUM)
        self.ref_per_mp = eng.get("inputTokensPerRefMP", 800)
        self.text_per_op = raw.get("textTokensPerOp", 150)
        self.safety = raw.get("contentSafetyPerImageUsd", 0.0)

    def estimate(self, shot: Shot, ref_mps: list[float]) -> Usage:
        mp = shot.size.megapixels
        return Usage(
            input_text_tokens=self.text_per_op,
            input_image_tokens=int(sum(ref_mps) * self.ref_per_mp),
            output_tokens=int(mp * self.out_per_mp.get(shot.quality, self.out_per_mp["high"])),
            source="estimated",
        )

    def usd(self, usage: Usage) -> float:
        m = self.meters
        return (
            (usage.input_text_tokens or 0) * m["textIn"]
            + (usage.input_image_tokens or 0) * m["imageIn"]
            + (usage.output_tokens or 0) * m["imageOut"]
        ) / 1_000_000


# Image helpers -----------------------------------------------------------------------------


def to_jpeg(data: bytes, post: dict[str, Any]) -> bytes:
    """Stripped JPEG: fresh RGB pixels (no EXIF, ICC, XMP or C2PA chunks), long edge <= 1536."""
    src = Image.open(io.BytesIO(data))
    src.load()
    rgb = src.convert("RGB")
    rgb.thumbnail((LONG_EDGE, LONG_EDGE), Image.Resampling.LANCZOS)
    if post.get("gaussian_blur"):
        rgb = rgb.filter(ImageFilter.GaussianBlur(float(post["gaussian_blur"])))
    clean = Image.new("RGB", rgb.size)
    clean.paste(rgb)
    out = io.BytesIO()
    clean.save(out, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    return out.getvalue()


def png_bytes(data: bytes) -> bytes:
    img = Image.open(io.BytesIO(data))
    img.load()
    out = io.BytesIO()
    img.convert("RGB").save(out, format="PNG")
    return out.getvalue()


def image_notes(shot: Shot, jpeg: bytes, hero_jpeg: bytes | None) -> str:
    from app.library.pipeline.metrics import laplacian_variance, phash, phash_distance

    img = Image.open(io.BytesIO(jpeg))
    notes = [f"lapvar {laplacian_variance(img):.0f}"]
    if hero_jpeg is not None:
        dist = phash_distance(phash(img), phash(Image.open(io.BytesIO(hero_jpeg))))
        notes.append(f"phash dist {dist}")
    return ", ".join(notes)


# Generation --------------------------------------------------------------------------------


@dataclass
class Totals:
    calls: int = 0
    usd: float = 0.0
    safety_calls: int = 0
    failures: list[str] = field(default_factory=list)
    done: list[str] = field(default_factory=list)


class RateLimiter:
    def __init__(self, rpm: int) -> None:
        self.interval = 60.0 / max(1, rpm)
        self._next = 0.0
        self._lock = asyncio.Lock()

    async def wait(self) -> None:
        async with self._lock:
            now = time.monotonic()
            if self._next > now:
                await asyncio.sleep(self._next - now)
            self._next = max(now, self._next) + self.interval


class Generator:
    def __init__(self, args: argparse.Namespace, shotlist: ShotList) -> None:
        self.args = args
        self.shotlist = shotlist
        self.review = Path(args.review_dir)
        self.raw_dir = self.review / "raw"
        self.totals = Totals()
        self.notes: dict[str, str] = {}
        self.settings = get_settings()
        self.cost = CostModel(self.settings.image_pricing_path, shotlist.engine)
        self.adapter: Any = None
        self.safety: Any = None
        self.limiter: RateLimiter | None = None
        self.slots = asyncio.Semaphore(2)

    # Setup ---------------------------------------------------------------------------------

    def connect(self) -> None:
        from app.core.azure_auth import cognitive_credential, key_for_endpoint
        from app.guardrails.image_safety import ContentSafetyScreen
        from app.images.catalog import ImageCatalog
        from app.images.providers.registry import ProviderRegistry
        from app.images.safety import ImageSafety

        settings = self.settings
        catalog = ImageCatalog.load(settings)
        engine = catalog.normalize(self.shotlist.engine)
        if engine is None or not catalog.endpoints.get(engine):
            raise SystemExit(f"{self.shotlist.engine}: no endpoint in IMAGE_ENDPOINTS")
        client = None
        if settings.azure_content_safety_endpoint:
            client = ContentSafetyScreen(
                settings.azure_content_safety_endpoint, cognitive_credential(settings, "ai")
            )
        else:
            print("note: AZURE_CONTENT_SAFETY_ENDPOINT not set; Content Safety check skipped")
        self.safety = ImageSafety(client, settings.content_safety_blocklist_names)
        registry = ProviderRegistry(
            catalog,
            self.safety,
            timeout=float(self.args.timeout),
            api_key_for=lambda endpoint: key_for_endpoint(settings, endpoint),
        )
        # The raw adapter: labels are wanted here, so the registry no-text suffix is not applied.
        self.adapter = registry.build(engine).inner
        self.limiter = RateLimiter(catalog.rate(engine))
        print(
            f"engine {engine} deployment {catalog.deployment(engine)} "
            f"rpm {catalog.rate(engine)} auth {'keys' if settings.keys_mode else 'identity'}"
        )

    async def close(self) -> None:
        client = getattr(self.adapter, "_client", None)
        if client is not None:
            await client.close()
        if self.safety is not None and self.safety.client is not None:
            await self.safety.client.close()

    # Paths ---------------------------------------------------------------------------------

    def raw_path(self, shot: Shot) -> Path:
        return self.raw_dir / f"{shot.id}.png"

    def out_path(self, shot: Shot) -> Path:
        return SEED_DIR / shot.file

    def reference_bytes(self, ref_id: str) -> bytes:
        ref = self.shotlist.get(ref_id)
        raw = self.raw_path(ref)
        if raw.exists():
            return raw.read_bytes()
        out = self.out_path(ref)
        if out.exists():
            return png_bytes(out.read_bytes())
        raise FileNotFoundError(f"reference {ref_id} has not been generated yet")

    # Calls ---------------------------------------------------------------------------------

    async def _call(self, shot: Shot, refs: list[bytes]) -> tuple[bytes, Usage | None]:
        from app.images.providers.base import ProviderError, ProviderRequest

        req = ProviderRequest(
            prompt=shot.prompt, size=shot.size, quality=shot.quality, references=refs
        )
        for attempt in range(4):
            if self.totals.calls >= self.args.max_calls:
                raise RuntimeError(f"call budget {self.args.max_calls} reached")
            assert self.limiter is not None
            await self.limiter.wait()
            self.totals.calls += 1
            started = time.monotonic()
            try:
                stream = self.adapter.edit(req) if refs else self.adapter.generate(req)
                async for event in stream:
                    if event.kind == "final":
                        took = time.monotonic() - started
                        print(f"  {shot.id}: {'edit' if refs else 'generate'} ok in {took:.0f}s")
                        return event.data, event.usage
                raise ProviderError("unavailable")
            except ProviderError as exc:
                if exc.kind not in RETRYABLE or attempt == 3:
                    raise
                delay = max(exc.retry_after or 0.0, 15.0 * (2**attempt))
                print(f"  {shot.id}: {exc.kind} (status {exc.status}); retry in {delay:.0f}s")
                await asyncio.sleep(delay)
        raise AssertionError("unreachable")

    async def check_safety(self, shot: Shot, data: bytes) -> str:
        from app.images.safety import SafetyUnavailable

        if self.safety is None or self.safety.client is None:
            return "skipped"
        try:
            decision = await self.safety.analyze(data)
        except SafetyUnavailable as exc:
            print(f"  {shot.id}: Content Safety unavailable ({exc}); kept, flagged")
            return "unavailable"
        finally:
            self.totals.safety_calls = self.safety.calls
        return decision.action

    async def render(self, shot: Shot) -> None:
        async with self.slots:
            refs = [self.reference_bytes(r) for r in shot.references]
            try:
                data, usage = await self._call(shot, refs)
            except Exception as exc:  # noqa: BLE001 - report and continue with the next shot
                self.totals.failures.append(f"{shot.id}: {type(exc).__name__} {exc}")
                print(f"  {shot.id}: FAILED {type(exc).__name__} {exc}")
                return
            if usage is None or usage.output_tokens is None:
                usage = self.cost.estimate(shot, [shot.size.megapixels] * len(refs))
            cost = self.cost.usd(usage)
            self.totals.usd += cost
            verdict = await self.check_safety(shot, data)
            if verdict == "discarded":
                self.totals.failures.append(f"{shot.id}: discarded by Content Safety")
                print(f"  {shot.id}: discarded by Content Safety; not saved")
                return
            self.raw_dir.mkdir(parents=True, exist_ok=True)
            self.raw_path(shot).write_bytes(data)
            jpeg = to_jpeg(data, shot.post)
            self.out_path(shot).write_bytes(jpeg)
            hero = None
            if shot.kind == "near_duplicate" and shot.references:
                hero = self.out_path(self.shotlist.get(shot.references[0])).read_bytes()
            note = f"safety {verdict}, {image_notes(shot, jpeg, hero)}"
            self.notes[shot.id] = note
            self.totals.done.append(shot.id)
            self._log(shot, usage, cost, verdict, note)
            print(f"  {shot.id}: saved {shot.file} ({len(jpeg) // 1024} KB, ${cost:.3f}, {note})")

    def _log(self, shot: Shot, usage: Usage, cost: float, verdict: str, note: str) -> None:
        self.review.mkdir(parents=True, exist_ok=True)
        entry = {
            "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "id": shot.id,
            "op": "edit" if shot.references else "generate",
            "size": shot.size.label(),
            "quality": shot.quality,
            "usage": usage.as_doc(),
            "usd": round(cost, 4),
            "safety": verdict,
            "note": note,
        }
        with (self.review / "calls.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")

    # Plan ----------------------------------------------------------------------------------

    def selected(self) -> list[Shot]:
        only = {s.strip() for s in (self.args.only or "").split(",") if s.strip()}
        unknown = only - {s.id for s in self.shotlist.shots}
        if unknown:
            raise SystemExit(f"unknown shot ids: {', '.join(sorted(unknown))}")
        shots = [s for s in self.shotlist.shots if not only or s.id in only]
        if self.args.skip_existing:
            shots = [s for s in shots if not self.out_path(s).exists()]
        return shots

    def repost(self) -> int:
        """Re-apply the local JPEG and `post` steps from cached raw PNGs; no model calls."""
        for shot in self.selected():
            raw = self.raw_path(shot)
            if not raw.exists():
                print(f"  {shot.id}: no raw PNG in {self.raw_dir}; skipped")
                continue
            jpeg = to_jpeg(raw.read_bytes(), shot.post)
            self.out_path(shot).write_bytes(jpeg)
            hero = None
            if shot.kind == "near_duplicate" and shot.references:
                hero = self.out_path(self.shotlist.get(shot.references[0])).read_bytes()
            print(f"  {shot.id}: reposted ({image_notes(shot, jpeg, hero)})")
        write_manifest(self.shotlist)
        write_contact_sheet(self.shotlist, self.review, self._all_notes())
        return 0

    async def run(self) -> int:
        shots = self.selected()
        first = [s for s in shots if not s.is_edit]
        second = [s for s in shots if s.is_edit]
        if self.args.dry_run:
            total = 0.0
            for shot in first + second:
                est = self.cost.estimate(shot, [shot.size.megapixels] * len(shot.references))
                total += self.cost.usd(est)
                op = f"edit refs={','.join(shot.references)}" if shot.is_edit else "generate"
                print(f"[{shot.id}] {op} {shot.size.label()} {shot.quality} -> {shot.file}")
                print(f"  {shot.prompt}\n")
            print(f"dry run: {len(shots)} calls, estimated ${total:.2f} (no calls made)")
            return 0
        if not shots:
            print("nothing to generate")
        else:
            self.connect()
            print(f"phase 1: {len(first)} generate calls; phase 2: {len(second)} edit calls")
            try:
                await asyncio.gather(*(self.render(s) for s in first))
                await asyncio.gather(*(self.render(s) for s in second))
            finally:
                await self.close()
        write_manifest(self.shotlist)
        write_contact_sheet(self.shotlist, self.review, self._all_notes())
        self.report()
        return 1 if self.totals.failures else 0

    def _all_notes(self) -> dict[str, str]:
        notes: dict[str, str] = {}
        log = self.review / "calls.jsonl"
        if log.exists():
            for line in log.read_text(encoding="utf-8").splitlines():
                entry = json.loads(line)
                notes[entry["id"]] = entry.get("note", "")
        notes.update(self.notes)
        return notes

    def report(self) -> None:
        t = self.totals
        safety_usd = t.safety_calls * self.cost.safety
        print(
            f"\nthis run: {t.calls} image calls, {t.safety_calls} Content Safety calls, "
            f"about ${t.usd + safety_usd:.2f} (image ${t.usd:.2f})"
        )
        log = self.review / "calls.jsonl"
        if log.exists():
            entries = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()]
            usd = sum(e["usd"] for e in entries)
            print(f"all runs (calls.jsonl): {len(entries)} saved images, about ${usd:.2f}")
        for failure in t.failures:
            print(f"failed: {failure}")
        print(f"contact sheet: {self.review / 'contact-sheet.html'}")


# Manifest and contact sheet ----------------------------------------------------------------


def _manifest_entry(shot: Shot, prior: dict) -> dict:
    """Seed overrides (`category`, `productName`) survive a rewrite; category defaults to the
    shot list hint for photos."""
    entry: dict[str, Any] = {"file": shot.file, "slot": shot.slot, "consent": shot.consent}
    if shot.slot == "photo":
        entry["category"] = prior.get("category", shot.category)
        if "productName" in prior:
            entry["productName"] = prior["productName"]
    return entry


def write_manifest(shotlist: ShotList, folder: Path = SEED_DIR) -> list[dict]:
    path = folder / "manifest.json"
    doc = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    prior = {e.get("file"): e for e in doc.get("files", [])}
    keep = [
        e
        for e in doc.get("files", [])
        if e.get("slot") == "logo" and (folder / e["file"]).is_file()
    ]
    files = keep + [
        _manifest_entry(s, prior.get(s.file, {}))
        for s in shotlist.shots
        if (folder / s.file).is_file()
    ]
    out = {
        "$comment": doc.get("$comment", "Demo starter library (FR-055)."),
        "tenantId": doc.get("tenantId", DEMO_TENANT_ID),
        "files": files,
    }
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return files


def write_contact_sheet(
    shotlist: ShotList, review: Path, notes: dict[str, str], folder: Path = SEED_DIR
) -> Path | None:
    review.mkdir(parents=True, exist_ok=True)
    items: list[tuple[str, str, Path, str]] = []
    logo = folder / "logo.png"
    if logo.exists():
        items.append(("logo", "logo", logo, "Pillow, Baloo 2"))
    for s in shotlist.shots:
        path = folder / s.file
        if path.exists():
            refs = f" refs {','.join(s.references)}" if s.references else ""
            items.append((s.id, f"{s.kind} / {s.category}{refs}", path, notes.get(s.id, "")))
    if not items:
        return None

    cols, cell, label_h, pad = 4, 400, 56, 12
    rows = (len(items) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (cell + pad) + pad, rows * (cell + label_h + pad) + pad))
    sheet.paste((246, 242, 236), (0, 0, *sheet.size))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype(str(FONT), 16)
        small = ImageFont.truetype(str(FONT), 12)
    except OSError:
        font = small = ImageFont.load_default()
    for i, (sid, kind, path, note) in enumerate(items):
        x = pad + (i % cols) * (cell + pad)
        y = pad + (i // cols) * (cell + label_h + pad)
        src = Image.open(path).convert("RGBA")
        thumb = Image.new("RGB", src.size, (255, 255, 255))
        thumb.paste(src, mask=src.getchannel("A"))
        thumb.thumbnail((cell, cell), Image.Resampling.LANCZOS)
        sheet.paste((255, 255, 255), (x, y, x + cell, y + cell))
        sheet.paste(thumb, (x + (cell - thumb.width) // 2, y + (cell - thumb.height) // 2))
        draw.text((x, y + cell + 4), sid, fill=(40, 30, 25), font=font)
        draw.text((x, y + cell + 24), kind[:60], fill=(90, 80, 70), font=small)
        draw.text((x, y + cell + 39), note[:60], fill=(90, 80, 70), font=small)
    sheet_path = review / "contact-sheet.jpg"
    sheet.save(sheet_path, format="JPEG", quality=85)

    cards = []
    for sid, kind, path, note in items:
        shot = next((s for s in shotlist.shots if s.id == sid), None)
        prompt = html.escape(shot.prompt) if shot else ""
        size = Image.open(path).size
        cards.append(
            f'<figure><img src="{path.resolve().as_uri()}" alt="{html.escape(sid)}">'
            f"<figcaption><b>{html.escape(sid)}</b> {html.escape(path.name)} "
            f"{size[0]}x{size[1]} {path.stat().st_size // 1024} KB<br>{html.escape(kind)}"
            f"<br>{html.escape(note)}<details><summary>prompt</summary>{prompt}</details>"
            "</figcaption></figure>"
        )
    page = (
        "<!doctype html><meta charset=utf-8><title>Bu Sari demo library</title><style>"
        "body{font:14px system-ui;background:#f6f2ec;margin:24px}"
        "main{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px}"
        "figure{margin:0;background:#fff;border:1px solid #ddd;padding:8px}"
        "img{width:100%;height:300px;object-fit:contain;background:#eee}"
        "figcaption{font-size:12px;color:#444;margin-top:6px}</style>"
        f"<h1>Keripik Bu Sari demo library ({len(items)} files)</h1>"
        f"<p>Contact sheet image: {html.escape(str(sheet_path))}</p><main>"
        + "".join(cards)
        + "</main>\n"
    )
    (review / "contact-sheet.html").write_text(page, encoding="utf-8")
    return sheet_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", help="comma separated shot ids to (re)generate")
    parser.add_argument("--skip-existing", action="store_true", help="skip shots already on disk")
    parser.add_argument("--dry-run", action="store_true", help="print prompts, make no calls")
    parser.add_argument("--review-dir", default=str(DEFAULT_REVIEW_DIR))
    parser.add_argument("--max-calls", type=int, default=45, help="hard cap on image calls")
    parser.add_argument("--timeout", type=float, default=300.0, help="seconds per image call")
    parser.add_argument(
        "--repost", action="store_true", help="redo JPEG and post steps from raw PNGs, no calls"
    )
    parser.add_argument(
        "--sheet-only", action="store_true", help="rewrite manifest and contact sheet only"
    )
    args = parser.parse_args()
    sys.stdout.reconfigure(line_buffering=True)  # type: ignore[attr-defined]
    shotlist = load_shotlist()
    if args.sheet_only:
        write_manifest(shotlist)
        gen = Generator(args, shotlist)
        path = write_contact_sheet(shotlist, gen.review, gen._all_notes())
        print(f"contact sheet: {path}")
        return 0
    if args.repost:
        return Generator(args, shotlist).repost()
    return asyncio.run(Generator(args, shotlist).run())


if __name__ == "__main__":
    sys.exit(main())
