"""Download the rembg segmenter weights at image build time (research R9; replaces task T006).

The api image (owned by feature 002) must not download models at runtime. Add to
`services/api/Dockerfile` after the dependencies are installed:

    ENV U2NET_HOME=/opt/models
    RUN python -m scripts.fetch_segmenter_models

The script writes `<U2NET_HOME>/birefnet-general-lite.onnx` and
`<U2NET_HOME>/isnet-general-use.onnx` (the flat layout rembg 2.0.85 resolves first when
`U2NET_HOME` is set), verifies each file against a pinned sha256 and is idempotent: a file that
already matches is left untouched, a mismatching file is downloaded again, and a download that
does not match fails the build.

Pinned values: the URLs and md5 values come from rembg 2.0.85 (`rembg/sessions/
birefnet_general_lite.py`, `rembg/sessions/dis_general_use.py`); the sha256 values were computed
on 2026-09-30 from those release assets after the md5 matched rembg's pin. When rembg moves to
new weights, pass `--expected-sha256 <model>=<sha256>` (repeatable) to override a pin, or
`--print-sha256` to download and print the digest for review before pinning it here.

Usage: `uv run python -m scripts.fetch_segmenter_models [--dest DIR] [--model NAME ...]`.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
import tempfile
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

RELEASE = "https://github.com/danielgatis/rembg/releases/download/v0.0.0"
DEFAULT_HOME = "/opt/models"
CHUNK = 1 << 20


@dataclass(frozen=True)
class ModelPin:
    name: str
    url: str
    md5: str
    sha256: str
    size: int


PINS: dict[str, ModelPin] = {
    "birefnet-general-lite": ModelPin(
        name="birefnet-general-lite",
        url=f"{RELEASE}/BiRefNet-general-bb_swin_v1_tiny-epoch_232.onnx",
        md5="4fab47adc4ff364be1713e97b7e66334",
        sha256="5600024376f572a557870a5eb0afb1e5961636bef4e1e22132025467d0f03333",
        size=224005088,
    ),
    "isnet-general-use": ModelPin(
        name="isnet-general-use",
        url=f"{RELEASE}/isnet-general-use.onnx",
        md5="fc16ebd8b0c10d971d3513d564d01e29",
        sha256="60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a",
        size=178648008,
    ),
}


def digests(path: Path) -> tuple[str, str]:
    sha, md5 = hashlib.sha256(), hashlib.md5()  # noqa: S324 - md5 only cross-checks rembg's pin
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK):
            sha.update(chunk)
            md5.update(chunk)
    return sha.hexdigest(), md5.hexdigest()


DOWNLOAD_ATTEMPTS = 4


def _download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{dest.name}.", dir=dest.parent)
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as out, urllib.request.urlopen(url, timeout=120) as response:  # noqa: S310
            while chunk := response.read(CHUNK):
                out.write(chunk)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return tmp


def fetch(pin: ModelPin, home: Path, expected_sha256: str | None = None) -> Path:
    """Ensure `<home>/<name>.onnx` exists with the expected sha256; returns the path."""
    expected = (expected_sha256 or pin.sha256).lower()
    target = home / f"{pin.name}.onnx"
    if target.is_file() and digests(target)[0] == expected:
        print(f"{pin.name}: present, sha256 ok")
        return target
    print(f"{pin.name}: downloading {pin.url}")
    for attempt in range(1, DOWNLOAD_ATTEMPTS + 1):
        try:
            tmp = _download(pin.url, target)
            break
        except (TimeoutError, OSError) as exc:
            if attempt == DOWNLOAD_ATTEMPTS:
                raise
            print(f"{pin.name}: download attempt {attempt} failed ({type(exc).__name__}); retrying")
            time.sleep(5 * attempt)
    sha, md5 = digests(tmp)
    if sha != expected or (expected_sha256 is None and md5 != pin.md5):
        tmp.unlink(missing_ok=True)
        raise SystemExit(
            f"{pin.name}: checksum mismatch (sha256 {sha}, expected {expected}); not installed"
        )
    os.replace(tmp, target)
    print(f"{pin.name}: installed {target} ({target.stat().st_size} bytes, sha256 ok)")
    return target


def _overrides(values: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for value in values:
        name, _, digest = value.partition("=")
        if name not in PINS or len(digest) != 64:
            raise SystemExit(f"invalid --expected-sha256 {value!r} (use <model>=<64 hex>)")
        out[name] = digest
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dest", default=os.getenv("U2NET_HOME") or DEFAULT_HOME)
    parser.add_argument("--model", action="append", choices=sorted(PINS), dest="models")
    parser.add_argument("--expected-sha256", action="append", default=[], metavar="MODEL=SHA256")
    parser.add_argument(
        "--print-sha256", action="store_true", help="download and print digests, install nothing"
    )
    args = parser.parse_args(argv)
    home = Path(args.dest)
    models = args.models or list(PINS)
    if args.print_sha256:
        for name in models:
            tmp = _download(PINS[name].url, home / f"{name}.onnx")
            sha, md5 = digests(tmp)
            tmp.unlink(missing_ok=True)
            print(f"{name} sha256={sha} md5={md5} (rembg md5 {PINS[name].md5})")
        return 0
    overrides = _overrides(args.expected_sha256)
    for name in models:
        fetch(PINS[name], home, overrides.get(name))
    return 0


if __name__ == "__main__":
    sys.exit(main())
