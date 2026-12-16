"""Fetch an unchanged, hash-pinned published JKDF2Web build.

Downloads only HTML, JavaScript and WebAssembly engine code. No retail data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import urllib.error
import urllib.request

BUILD_COMMIT = "24dc3876f32eff57c8ca98ef657698d1a30170c7"
ENGINE_SOURCE_COMMIT = "a7c0211ca408eabd97a7c82fbdcae9450c3a0b9c"
BASE = f"https://raw.githubusercontent.com/tristamus/jkdf2mp-bb-server/{BUILD_COMMIT}/cloudflare-38/public/"
FILES = {
    "index.html": (226513, "e470d21e3a351d3630b2b414ad4cd0410cbd51fde7ead772a6298e7a7a17acdc"),
    "openjkdf2.js": (532943, "4ae0de474cc2ae817c6162fe21a6ac4b73c573d311884253cf002aedc6a46bb0"),
    "openjkdf2.wasm": (3681717, "5f40d53acb6c92d11fb87342a9d06b5457f533603329bc59349298f6edfe28b6"),
}


def _normalize_base_url(base_url: str | None) -> str:
    if not base_url:
        return BASE
    cleaned = base_url.strip()
    if not (cleaned.startswith("https://") or cleaned.startswith("http://")):
        raise ValueError("base_url must start with http:// or https://")
    return cleaned if cleaned.endswith("/") else cleaned + "/"


def fetch(destination: Path, *, base_url: str | None = None, optional: bool = False) -> dict:
    destination.mkdir(parents=True, exist_ok=True)
    source_base = _normalize_base_url(base_url)
    results = []
    for name, (size, digest) in FILES.items():
        path = destination / name
        data = path.read_bytes() if path.is_file() else b""
        if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
            request = urllib.request.Request(source_base + name, headers={"User-Agent": "JK-Cross-Server/0.5"})
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    data = response.read(size + 1)
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                if optional:
                    print(
                        f"Optional legacy cloudflare-38 browser client unavailable at {source_base + name} ({exc}); "
                        f"skipping {destination}. Native server, bots and host spectator remain unaffected.",
                        file=sys.stderr,
                    )
                    return {
                        "repository": "https://github.com/tristamus/jkdf2mp-bb-server",
                        "source_base": source_base,
                        "build": "cloudflare-38",
                        "commit": BUILD_COMMIT,
                        "available": False,
                        "optional": True,
                        "reason": str(exc),
                        "files": [],
                        "engine_source_commit": ENGINE_SOURCE_COMMIT,
                        "retail_assets_included": False,
                    }
                raise RuntimeError(
                    f"Unable to fetch pinned legacy browser client {name} from {source_base + name}: {exc}. "
                    "Supply a mirror with --base-url, place verified files in the destination directory, "
                    "or pass --optional when running without the legacy browser gateway."
                ) from exc
            if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
                raise RuntimeError(f"Published build verification failed for {name}")
            temporary = destination / (name + ".download")
            try:
                temporary.write_bytes(data)
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)
        results.append({"name": name, "size": size, "sha256": digest, "modified": False})
    record = {"repository": "https://github.com/tristamus/jkdf2mp-bb-server",
              "source_base": source_base,
              "build": "cloudflare-38", "commit": BUILD_COMMIT, "available": True,
              "files": results,
              "engine_source_commit": ENGINE_SOURCE_COMMIT,
              "retail_assets_included": False}
    (destination / "client-provenance.json").write_text(json.dumps(record, indent=2) + "\n")
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--destination", type=Path, default=Path("runtime/browser-client"))
    parser.add_argument("--base-url", default=None,
                        help="Optional HTTP(S) mirror base URL hosting the exact hash-pinned cloudflare-38 files")
    parser.add_argument("--optional", action="store_true",
                        help="Leave the destination unpopulated if the upstream source is unreachable (checksum mismatches still fail)")
    args = parser.parse_args()
    print(json.dumps(fetch(args.destination, base_url=args.base_url, optional=args.optional), indent=2))


if __name__ == "__main__":
    main()
