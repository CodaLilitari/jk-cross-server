"""JKWeb -path mod overlays, pack fingerprinting, and JKMD lobby-tail helpers.

Mirrors JKWeb's ``mods.js`` (pack/unpack/SHA-256/JKMD tail) and ``index.html``
(multi-mod ``setFiles`` numbering plus ``ui/jkstrings.uni`` / ``models.dat`` /
``sabers.dat`` merging) so ``web_bots`` can host or join modded JK1/MotS rooms
with byte-identical fingerprints and tails.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
import struct
from typing import Iterable, Sequence

TAIL_MAGIC = b"JKMD"
TAIL_VERSION = 2
TAIL_MOD = 1
TAIL_PACK = 2
PACK_FP_BYTES = 16
MAX_NAME = 63
MAX_PATH = 127
MAX_DEPTH = 8
MAX_MOD_FILES = 50000
MAX_PACK_BYTES = 2047 * 1024 * 1024
GOB_ENTRY = 136
CHUNK_BYTES = 1024 * 1024

STRINGS_PATH = "ui/jkstrings.uni"
LIST_FILES = (
    ("misc/models.dat", "numModels", 2, 1),
    ("misc/sabers.dat", "numSabers", 3, 3),
)

_NON_PACKABLE_EXT = re.compile(
    r"\.(?:exe|dll|ico|ini|txt|url|pdf|htm|html|zip|rar|7z|bak|tmp)$", re.I
)
_PRINTABLE_ASCII = re.compile(r"^[\x20-\x7e]+$")
_INVALID_WIN_CHARS = re.compile(r'[\\:*?"<>|]')
_HEX_RE = re.compile(r"^[0-9a-fA-F]+$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_PACK_FP_RE = re.compile(r"^[0-9a-f]{32}$")
_VFS_MOD_PATH_RE = re.compile(r"^jkmods/(?!.*\.\.)[A-Za-z0-9_][A-Za-z0-9_.-]{0,62}$")
_SBX_MARKER_COGS = frozenset({"cog/evasion.cog", "cog/saberstance.cog"})


def packable(rel: str) -> bool:
    """True when ``mods.js`` includes relative path ``rel`` in a mod pack."""
    parts = rel.split("/")
    for part in parts:
        if not part or part[0] == "." or part.lower() == "__macosx":
            return False
    base = parts[-1].lower()
    if base in ("thumbs.db", "desktop.ini"):
        return False
    return _NON_PACKABLE_EXT.search(base) is None


def valid_rel(rel: str) -> bool:
    """True when ``rel`` is a shareable pack-relative path (``mods.js`` ``validRel``)."""
    if (not isinstance(rel, str) or not rel or len(rel) > MAX_PATH
            or not _PRINTABLE_ASCII.match(rel)):
        return False
    parts = rel.split("/")
    if len(parts) > MAX_DEPTH + 1:
        return False
    for part in parts:
        if (not part or part in (".", "..")
                or _INVALID_WIN_CHARS.search(part)
                or part[-1] in (" ", ".")):
            return False
    return True


def clean_mod_name(name: str | None) -> str:
    """Lobby-safe mod display name (``mods.js`` ``cleanName``)."""
    text = re.sub(r"[^\x20-\x7e]", "?", str(name or "")).strip()
    return (text or "mod")[:MAX_NAME]


def set_mod_name(names: Sequence[str]) -> str:
    """Combined name for one or more mods (``index.html`` ``setName``)."""
    cleaned = [clean_mod_name(n) for n in names if str(n or "").strip()]
    if not cleaned:
        return "mod"
    if len(cleaned) == 1:
        return cleaned[0]
    for n in range(len(cleaned), 1, -1):
        suffix = f" + {len(cleaned) - n} more" if n < len(cleaned) else ""
        candidate = " + ".join(cleaned[:n]) + suffix
        if len(candidate) <= MAX_NAME:
            return candidate
    return f"{cleaned[0][:50]} + {len(cleaned) - 1} more"


def encode_tail(fp: str | None, name: str | None, pack_fp: str | None = None) -> str:
    """Hex-encoded JKWeb ``JKMD`` v2 lobby tail (``mods.js`` ``encodeTail``)."""
    if fp is not None:
        fp = fp.lower()
        if not _SHA256_RE.match(fp):
            raise ValueError("Mod fingerprint must be 64 lowercase hex characters.")
    if pack_fp is not None:
        pack_fp = pack_fp.lower()
        if not _PACK_FP_RE.match(pack_fp):
            raise ValueError("Pack fingerprint must be 32 lowercase hex characters.")
    if fp is None and pack_fp is None:
        return ""
    mod_name = clean_mod_name(name) if fp else ""
    flags = (TAIL_MOD if fp else 0) | (TAIL_PACK if pack_fp else 0)
    out = bytearray(TAIL_MAGIC)
    out.extend((TAIL_VERSION, flags, len(mod_name)))
    if fp:
        out.extend(bytes.fromhex(fp))
    if pack_fp:
        out.extend(bytes.fromhex(pack_fp))
    out.extend(mod_name.encode("ascii"))
    return out.hex()


def parse_tail(hex_str: str | None) -> dict | None:
    """Parse a JKWeb ``JKMD`` v2 lobby tail (``mods.js`` ``parseTail``).

    Returns ``None`` for an empty tail, ``{"bad": True}`` for a malformed or
    unsupported tail, or ``{"fp": str|None, "name": str|None, "pack": str|None}``.
    """
    text = str(hex_str or "")
    if not text:
        return None
    if len(text) % 2 or not _HEX_RE.match(text) or len(text) < 2 * 7:
        return {"bad": True}
    raw = bytes.fromhex(text)
    flags = raw[5]
    name_len = raw[6]
    size = 7 + (32 if (flags & TAIL_MOD) else 0) + (PACK_FP_BYTES if (flags & TAIL_PACK) else 0) + name_len
    if (raw[:4] != TAIL_MAGIC or raw[4] != TAIL_VERSION or not flags
            or (flags & ~(TAIL_MOD | TAIL_PACK)) or name_len > MAX_NAME
            or (not (flags & TAIL_MOD)) != (not name_len) or len(raw) != size):
        return {"bad": True}
    at = 7
    fp = None
    pack = None
    if flags & TAIL_MOD:
        fp = raw[at:at + 32].hex()
        at += 32
    if flags & TAIL_PACK:
        pack = raw[at:at + PACK_FP_BYTES].hex()
        at += PACK_FP_BYTES
    name = raw[at:at + name_len].decode("latin1") if fp else None
    return {"fp": fp, "name": clean_mod_name(name) if fp else None, "pack": pack}


def parse_gob_table(path: Path) -> list[tuple[str, int, int]]:
    """Read a GOB v20 directory table as ``[(name, offset, size), ...]``."""
    with Path(path).open("rb") as stream:
        stream.seek(0, 2)
        file_size = stream.tell()
        if file_size < 16:
            raise ValueError(f"GOB archive is too small: {path}")
        stream.seek(0)
        head = stream.read(12)
        magic, version, table_offs = struct.unpack("<4sII", head)
        if magic != b"GOB " or version != 20:
            raise ValueError(f"Not a valid GOB v20 archive: {path}")
        if table_offs + 4 > file_size:
            raise ValueError(f"Corrupt GOB table offset in {path}")
        stream.seek(table_offs)
        (count,) = struct.unpack("<I", stream.read(4))
        if count > MAX_MOD_FILES or table_offs + 4 + count * GOB_ENTRY > file_size:
            raise ValueError(f"Corrupt GOB entry count in {path}")
        table = stream.read(count * GOB_ENTRY)
    entries = []
    for i in range(count):
        base = i * GOB_ENTRY
        offset, size = struct.unpack_from("<Ii", table, base)
        if size < 0 or offset + size > file_size:
            raise ValueError(f"Corrupt GOB entry bounds in {path}")
        name = table[base + 8:base + GOB_ENTRY].split(b"\0", 1)[0].decode("latin1")
        entries.append((name, offset, size))
    return entries


def validate_mod_pack(path: Path) -> tuple[list[tuple[str, int, int]], str]:
    """Validate a JKWeb mod pack GOB (``mods.js`` ``unpack`` rules) and return ``(entries, canonical_sha256)``."""
    p = Path(path)
    if not p.is_file():
        raise ValueError(f"Mod pack file does not exist: {p}")
    entries = parse_gob_table(p)
    if not entries:
        raise ValueError(f"Mod pack contains no files: {p}")
    seen: set[str] = set()
    for name, _, _ in entries:
        lower = name.lower()
        if not valid_rel(name) or not packable(name) or lower in seen:
            raise ValueError(f"Mod pack contains an invalid, non-packable, or duplicate path: {name!r}")
        seen.add(lower)
    for name, _, _ in entries:
        parts = name.lower().split("/")
        for k in range(1, len(parts)):
            if "/".join(parts[:k]) in seen:
                raise ValueError(f"Mod pack has a file/folder path collision: {name!r}")
    file_size = p.stat().st_size
    sorted_entries = sorted(entries, key=lambda e: e[0])
    # Fast path when the GOB already matches mods.js canonical pack() layout.
    canonical = (entries == sorted_entries)
    at = 12
    if canonical:
        for _, offset, size in entries:
            if offset != at:
                canonical = False
                break
            at += size
        if canonical and file_size != at + 4 + len(entries) * GOB_ENTRY:
            canonical = False
    hasher = hashlib.sha256()
    if canonical:
        with p.open("rb") as stream:
            for chunk in iter(lambda: stream.read(CHUNK_BYTES), b""):
                hasher.update(chunk)
    else:
        data_bytes = sum(size for _, _, size in sorted_entries)
        hasher.update(struct.pack("<4sII", b"GOB ", 20, 12 + data_bytes))
        table = bytearray(struct.pack("<I", len(sorted_entries)))
        out_at = 12
        with p.open("rb") as stream:
            for name, offset, size in sorted_entries:
                stream.seek(offset)
                remaining = size
                while remaining > 0:
                    chunk = stream.read(min(CHUNK_BYTES, remaining))
                    if not chunk:
                        raise ValueError(f"Unexpected EOF while reading {p}")
                    hasher.update(chunk)
                    remaining -= len(chunk)
                name_bytes = name.encode("ascii")
                table.extend(struct.pack("<II", out_at, size))
                table.extend(name_bytes + b"\0" * (128 - len(name_bytes)))
                out_at += size
        hasher.update(table)
    return entries, hasher.hexdigest()


def parse_mod_gobs(values: Sequence[str | Path] | None) -> list[Path] | None:
    """Normalize ``--mod-gobs`` CLI arguments (supports space-separated, repeated, or comma-separated)."""
    if not values:
        return None
    out: list[Path] = []
    for raw in values:
        text = str(raw).strip()
        if not text:
            continue
        candidate = Path(text)
        if "," in text and not candidate.exists():
            parts = [part.strip() for part in text.split(",") if part.strip()]
            if parts:
                out.extend(Path(part) for part in parts)
                continue
        out.append(candidate)
    return out or None


def pack_sources_bytes(sources: Sequence[tuple[str, Path | bytes]]) -> tuple[bytes, str]:
    """Pack ``[(rel, Path|bytes), ...]`` into a canonical JKWeb GOB pack and return ``(bytes, sha256)``."""
    ordered = sorted(sources, key=lambda item: item[0])
    if len(ordered) > MAX_MOD_FILES:
        raise ValueError("Mod has too many files to pack.")
    payloads: list[tuple[str, bytes]] = []
    data_bytes = 0
    for rel, src in ordered:
        if not valid_rel(rel):
            raise ValueError(f"Invalid mod relative path: {rel!r}")
        raw = src if isinstance(src, (bytes, bytearray)) else Path(src).read_bytes()
        data_bytes += len(raw)
        if data_bytes > MAX_PACK_BYTES:
            raise ValueError("Mod exceeds maximum pack size.")
        payloads.append((rel, bytes(raw)))
    table_offs = 12 + data_bytes
    out = bytearray(struct.pack("<4sII", b"GOB ", 20, table_offs))
    table = bytearray(struct.pack("<I", len(payloads)))
    at = 12
    for rel, raw in payloads:
        out.extend(raw)
        name_bytes = rel.encode("ascii")
        table.extend(struct.pack("<II", at, len(raw)))
        table.extend(name_bytes + b"\0" * (128 - len(name_bytes)))
        at += len(raw)
    out.extend(table)
    packed = bytes(out)
    return packed, hashlib.sha256(packed).hexdigest()


def fingerprint_sources(sources: Sequence[tuple[str, Path | bytes]]) -> str:
    """Streaming SHA-256 of the canonical JKWeb GOB pack for ``[(rel, Path|bytes), ...]``."""
    ordered = sorted(sources, key=lambda item: item[0])
    if len(ordered) > MAX_MOD_FILES:
        raise ValueError("Mod has too many files to fingerprint.")
    sized: list[tuple[str, Path | bytes, int]] = []
    data_bytes = 0
    for rel, src in ordered:
        if not valid_rel(rel):
            raise ValueError(f"Invalid mod relative path: {rel!r}")
        size = len(src) if isinstance(src, (bytes, bytearray)) else Path(src).stat().st_size
        data_bytes += size
        if data_bytes > MAX_PACK_BYTES:
            raise ValueError("Mod exceeds maximum pack size.")
        sized.append((rel, src, size))
    hasher = hashlib.sha256()
    hasher.update(struct.pack("<4sII", b"GOB ", 20, 12 + data_bytes))
    table = bytearray(struct.pack("<I", len(sized)))
    at = 12
    for rel, src, size in sized:
        if isinstance(src, (bytes, bytearray)):
            if len(src) != size:
                raise ValueError(f"Mod source changed while hashing: {rel}")
            hasher.update(src)
        else:
            seen_bytes = 0
            with Path(src).open("rb") as stream:
                for chunk in iter(lambda: stream.read(CHUNK_BYTES), b""):
                    hasher.update(chunk)
                    seen_bytes += len(chunk)
            if seen_bytes != size:
                raise ValueError(f"Mod file changed while hashing: {src}")
        name_bytes = rel.encode("ascii")
        table.extend(struct.pack("<II", at, size))
        table.extend(name_bytes + b"\0" * (128 - len(name_bytes)))
        at += size
    hasher.update(table)
    return hasher.hexdigest()


def _gob_member_bytes(gob_path: Path, target_rel: str) -> bytes | None:
    target = target_rel.lower()
    for name, offset, size in parse_gob_table(gob_path):
        norm = name.replace("\\", "/").lstrip("/").lower()
        if norm == target:
            with gob_path.open("rb") as stream:
                stream.seek(offset)
                return stream.read(size)
    return None


def _read_strings(raw: bytes) -> tuple[list[str], dict[str, str], dict[str, str]] | None:
    text = raw.decode("latin1")
    lines = []
    for line in text.split("\n"):
        trimmed = re.sub(r"^\s+", "", line)
        if trimmed and trimmed[0] != "#":
            lines.append(line)
    if not lines:
        return None
    head = re.match(r"^MSGS\s*([+-]?\d+)", lines[0])
    if not head:
        return None
    limit = int(head.group(1))
    keys: list[str] = []
    line_map: dict[str, str] = {}
    text_map: dict[str, str] = {}
    for idx in range(1, min(limit + 1, len(lines))):
        line = lines[idx][:-1] if lines[idx].endswith("\r") else lines[idx]
        if re.match(r"^end", line, re.I):
            break
        match = re.search(r'"([^"]*)"[^"]*(?:"([^"]*)")?', line)
        if not match or match.group(1) in line_map:
            continue
        key = match.group(1)
        keys.append(key)
        line_map[key] = line
        text_map[key] = match.group(2) or ""
    return keys, line_map, text_map


def merge_strings(copies: Sequence[bytes], base_bytes: bytes | None = None) -> bytes | None:
    """Merge multiple ``ui/jkstrings.uni`` files exactly like JKWeb's ``mergedStrings``."""
    parsed = []
    raw_valid = []
    for raw in copies:
        table = _read_strings(raw)
        if table is not None:
            parsed.append(table)
            raw_valid.append(raw)
    if len(parsed) < 2 or all(r == raw_valid[0] for r in raw_valid):
        return None
    base = _read_strings(base_bytes) if base_bytes is not None else None
    tables = ([base] if base is not None else []) + parsed
    keys: list[str] = []
    seen: set[str] = set()
    for table_keys, _, _ in tables:
        for key in table_keys:
            if key not in seen:
                seen.add(key)
                keys.append(key)
    out_lines: list[str] = []
    base_lines = base[1] if base is not None else {}
    base_texts = base[2] if base is not None else {}
    for key in keys:
        was = base_texts.get(key) if base is not None else None
        chosen = None
        for _, t_lines, t_texts in parsed:
            if key in t_texts and t_texts[key] != was:
                chosen = t_lines[key]
                break
        out_lines.append(chosen if chosen is not None else base_lines[key])
    body = (
        "# The ticked mods' copies put together by the page, for its set of them.\r\n"
        f"MSGS {len(out_lines)}\r\n\r\n"
        + "\r\n".join(out_lines)
        + "\r\n\r\nEND\r\n"
    )
    return body.encode("latin1")


def _read_list(raw: bytes, count_label: str, fields: int, same: int) -> list[tuple[int, str, str]] | None:
    text = raw.decode("latin1")
    lines = []
    for line in text.split("\n"):
        cleaned = line[:-1] if line.endswith("\r") else line
        if re.sub(r"#.*", "", cleaned).strip():
            lines.append(cleaned)
    if not lines or not re.match(rf"^\s*{re.escape(count_label)}:\s*\d+", lines[0], re.I):
        return None
    entries: list[tuple[int, str, str]] = []
    for line in lines[1:]:
        match = re.match(r"^\s*(\d+):\s*(.*)$", line)
        if not match:
            continue
        rest = match.group(2)
        words = re.sub(r"#.*", "", rest).strip().split()
        if len(words) < fields:
            continue
        entries.append((int(match.group(1)), " ".join(words[:same]).lower(), rest))
    entries.sort(key=lambda item: item[0])
    return entries


def merge_list(copies: Sequence[bytes], count_label: str, fields: int, same: int) -> bytes | None:
    """Merge ``misc/models.dat`` or ``misc/sabers.dat`` exactly like JKWeb's ``mergedList``."""
    parsed = []
    raw_valid = []
    for raw in copies:
        entries = _read_list(raw, count_label, fields, same)
        if entries is not None:
            parsed.append(entries)
            raw_valid.append(raw)
    if len(parsed) < 2 or all(r == raw_valid[0] for r in raw_valid):
        return None
    seen: set[str] = set()
    lines: list[str] = []
    for entries in parsed:
        for _, key, rest in entries:
            if key not in seen:
                seen.add(key)
                lines.append(f"{len(lines)}:\t{rest}")
    body = (
        "# The ticked mods' copies put together by the page, for its set of them.\r\n\r\n"
        f"{count_label}: {len(lines)}\r\n\r\n"
        + "\r\n".join(lines)
        + "\r\n"
    )
    return body.encode("latin1")


def _retail_member_bytes(data_dir: Path | None, game: str, target_rel: str) -> bytes | None:
    if data_dir is None:
        return None
    res_dir = None
    try:
        for child in Path(data_dir).iterdir():
            if child.is_dir() and child.name.casefold() == "resource":
                res_dir = child
                break
    except OSError:
        return None
    if res_dir is None:
        return None
    ext = ".goo" if game == "mots" else ".gob"
    gobs = sorted(
        (p for p in res_dir.iterdir() if p.is_file() and p.name.casefold().endswith(ext)),
        key=lambda p: p.name.lower(),
    )
    for gob in gobs:
        try:
            raw = _gob_member_bytes(gob, target_rel)
        except (OSError, ValueError):
            continue
        if raw is not None:
            return raw
    return None


def _scan_gob_metadata_from_paths(paths: Iterable[Path]) -> tuple[frozenset[str], bool]:
    """Return ``(gob_models, is_sbx)`` across the given GOB/GOO files."""
    models: set[str] = set()
    sbx_hits: set[str] = set()
    for path in paths:
        try:
            entries = parse_gob_table(path)
        except (OSError, ValueError):
            continue
        for name, _, _ in entries:
            norm_slash = name.replace("\\", "/").lstrip("/").casefold()
            if norm_slash in _SBX_MARKER_COGS:
                sbx_hits.add(norm_slash)
            if (norm_slash.startswith("3do/") and norm_slash.endswith(".3do")) or norm_slash.endswith(".snd"):
                models.add(norm_slash.split("/")[-1])
    return frozenset(models), _SBX_MARKER_COGS.issubset(sbx_hits)


def _scan_gob_models_from_paths(paths: Iterable[Path]) -> frozenset[str]:
    return _scan_gob_metadata_from_paths(paths)[0]


def _scan_gob_metadata_from_pack(pack_path: Path, entries: Sequence[tuple[str, int, int]]) -> tuple[frozenset[str], bool]:
    """Scan nested GOBs and loose entries inside a JKWeb mod pack for roster models and SBX COGs."""
    models: set[str] = set()
    sbx_hits: set[str] = set()
    with pack_path.open("rb") as stream:
        for name, offset, size in entries:
            norm_slash = name.replace("\\", "/").lstrip("/").casefold()
            if norm_slash in _SBX_MARKER_COGS:
                sbx_hits.add(norm_slash)
            if (norm_slash.startswith("3do/") and norm_slash.endswith(".3do")) or norm_slash.endswith(".snd"):
                models.add(norm_slash.split("/")[-1])
                continue
            if "/" not in name and norm_slash.endswith((".gob", ".goo")) and size >= 16:
                stream.seek(offset)
                head = stream.read(12)
                if len(head) != 12:
                    continue
                magic, version, table_offs = struct.unpack("<4sII", head)
                if magic != b"GOB " or version != 20 or table_offs + 4 > size:
                    continue
                stream.seek(offset + table_offs)
                (count,) = struct.unpack("<I", stream.read(4))
                if count > MAX_MOD_FILES or table_offs + 4 + count * GOB_ENTRY > size:
                    continue
                table = stream.read(count * GOB_ENTRY)
                for i in range(count):
                    inner = table[i * GOB_ENTRY + 8:(i + 1) * GOB_ENTRY].split(b"\0", 1)[0].decode("latin1")
                    inorm = inner.replace("\\", "/").lstrip("/").casefold()
                    if inorm in _SBX_MARKER_COGS:
                        sbx_hits.add(inorm)
                    if (inorm.startswith("3do/") and inorm.endswith(".3do")) or inorm.endswith(".snd"):
                        models.add(inorm.split("/")[-1])
    return frozenset(models), _SBX_MARKER_COGS.issubset(sbx_hits)


def _scan_gob_models_from_pack(pack_path: Path, entries: Sequence[tuple[str, int, int]]) -> frozenset[str]:
    return _scan_gob_metadata_from_pack(pack_path, entries)[0]


@dataclass(frozen=True)
class ModMount:
    """A resolved ``-path`` mod ready to mount into every seat's MEMFS."""
    kind: str  # "model_gob", "mod_pack", "mod_dir", "mod_gobs"
    vfs_path: str  # e.g. "jkmods/companion" or "jkmods/set"
    name: str
    fingerprint: str
    tail: str
    files: tuple[tuple[str, Path | bytes], ...] = ()
    pack_file: Path | None = None
    gob_models: frozenset[str] = frozenset()
    entry_names: tuple[str, ...] = ()
    is_sbx: bool = False

    def public(self) -> dict:
        return {
            "kind": self.kind,
            "path": self.vfs_path,
            "name": self.name,
            "fingerprint": self.fingerprint,
            "tail": self.tail,
        }


def resolve_model_gob(path: Path, game: str = "jk1", mod_name: str | None = None) -> ModMount:
    """Legacy ``--model-gob`` mount at ``jkmods/companion/lilitari.{gob|goo}``."""
    p = Path(path)
    if not p.is_file() or p.suffix.lower() not in (".gob", ".goo"):
        raise ValueError("Supply a regular model GOB or GOO.")
    resolved = p.resolve()
    ext = "goo" if game == "mots" else "gob"
    rel = f"lilitari.{ext}"
    models, is_sbx = _scan_gob_metadata_from_paths((resolved,))
    fp = fingerprint_sources(((rel, resolved),))
    name = clean_mod_name(mod_name) if mod_name else "companion"
    return ModMount(
        kind="model_gob",
        vfs_path="jkmods/companion",
        name=name,
        fingerprint=fp,
        tail=encode_tail(fp, name),
        files=((rel, resolved),),
        gob_models=models,
        entry_names=(rel,),
        is_sbx=is_sbx,
    )


def resolve_mod_pack(path: Path, *, mod_name: str | None = None, vfs_path: str = "jkmods/set") -> ModMount:
    """Mount a JKWeb packed mod GOB (unpacked into ``/{game}/{vfs_path}/`` in MEMFS)."""
    if not _VFS_MOD_PATH_RE.match(vfs_path):
        raise ValueError(f"Invalid mod VFS path: {vfs_path!r}")
    p = Path(path).resolve()
    entries, fp = validate_mod_pack(p)
    # Infer a clean fallback name from top-level GOBs (e.g. 001-SBX Dual Sabers.gob + 002-SBX-JK v31.gob)
    if mod_name:
        name = clean_mod_name(mod_name)
    else:
        gobs = [
            re.sub(r"^\d{3}-", "", Path(rel).stem)
            for rel, _, _ in sorted(entries, key=lambda e: e[0])
            if "/" not in rel and rel.lower().endswith((".gob", ".goo"))
        ]
        name = set_mod_name(gobs) if gobs else clean_mod_name(p.stem)
    models, is_sbx = _scan_gob_metadata_from_pack(p, entries)
    return ModMount(
        kind="mod_pack",
        vfs_path=vfs_path,
        name=name,
        fingerprint=fp,
        tail=encode_tail(fp, name),
        pack_file=p,
        gob_models=models,
        entry_names=tuple(sorted(e[0] for e in entries)),
        is_sbx=is_sbx,
    )


def list_mod_dir_files(directory: Path) -> list[tuple[str, Path]]:
    """Walk ``directory`` using exact ``mods.js`` ``listFiles`` / ``packable`` / ``validRel`` rules."""
    root = Path(directory).resolve()
    if not root.is_dir():
        raise ValueError(f"Mod directory does not exist: {directory}")
    out: list[tuple[str, Path]] = []

    def walk(cur: Path, rel: str, depth: int) -> None:
        for child in sorted(cur.iterdir(), key=lambda p: p.name):
            name = child.name
            if name in (".", ".."):
                continue
            r = f"{rel}/{name}" if rel else name
            if child.is_dir():
                if depth < MAX_DEPTH and packable(r):
                    walk(child, r, depth + 1)
            elif child.is_file() and packable(r):
                if valid_rel(r):
                    out.append((r, child))

    walk(root, "", 0)
    out.sort(key=lambda item: item[0])
    return out


def resolve_mod_dir(directory: Path, *, mod_name: str | None = None, vfs_path: str = "jkmods/set") -> ModMount:
    """Mount an unpacked ``-path`` mod folder with exact JKWeb fingerprint & sorted load order."""
    if not _VFS_MOD_PATH_RE.match(vfs_path):
        raise ValueError(f"Invalid mod VFS path: {vfs_path!r}")
    root = Path(directory).resolve()
    files = list_mod_dir_files(root)
    if not files:
        raise ValueError(f"Mod directory contains no packable files: {directory}")
    fp = fingerprint_sources(files)
    if mod_name:
        name = clean_mod_name(mod_name)
    else:
        gobs = [
            re.sub(r"^\d{3}-", "", Path(rel).stem)
            for rel, _ in files
            if "/" not in rel and rel.lower().endswith((".gob", ".goo"))
        ]
        name = set_mod_name(gobs) if gobs else clean_mod_name(root.name)
    gob_paths = [p for rel, p in files if "/" not in rel and rel.lower().endswith((".gob", ".goo"))]
    gob_models, gob_is_sbx = _scan_gob_metadata_from_paths(gob_paths)
    loose_models = {
        rel.split("/")[-1].casefold()
        for rel, _ in files
        if (rel.casefold().startswith("3do/") and rel.casefold().endswith(".3do"))
        or rel.casefold().endswith(".snd")
    }
    loose_sbx = {rel.casefold() for rel, _ in files if rel.casefold() in _SBX_MARKER_COGS}
    return ModMount(
        kind="mod_dir",
        vfs_path=vfs_path,
        name=name,
        fingerprint=fp,
        tail=encode_tail(fp, name),
        files=tuple(files),
        gob_models=gob_models | frozenset(loose_models),
        entry_names=tuple(rel for rel, _ in files),
        is_sbx=gob_is_sbx or _SBX_MARKER_COGS.issubset(loose_sbx),
    )


def resolve_mod_gobs(
    gobs: Sequence[Path],
    *,
    data_dir: Path | None = None,
    game: str = "jk1",
    mod_name: str | None = None,
    vfs_path: str = "jkmods/set",
) -> ModMount:
    """Combine one or more mod GOB/GOO files in priority order using JKWeb's ``setFiles`` rules.

    When 2+ distinct GOBs are supplied, each is prefixed ``001-``, ``002-``, ...
    so higher-priority archives load first in ``jkRes_LoadNew``, and shared
    ``ui/jkstrings.uni``, ``misc/models.dat``, and ``misc/sabers.dat`` files are
    merged identically to JKWeb's ``index.html``.
    """
    if not _VFS_MOD_PATH_RE.match(vfs_path):
        raise ValueError(f"Invalid mod VFS path: {vfs_path!r}")
    if not gobs:
        raise ValueError("Supply at least one mod GOB or GOO.")
    ext = ".goo" if game == "mots" else ".gob"
    unique: list[Path] = []
    seen_hashes: set[str] = set()
    for item in gobs:
        p = Path(item).resolve()
        if not p.is_file() or p.suffix.lower() != ext:
            raise ValueError(f"Expected a regular {ext} mod archive: {item}")
        # Validate GOB structure early.
        parse_gob_table(p)
        hasher = hashlib.sha256()
        with p.open("rb") as stream:
            for chunk in iter(lambda: stream.read(CHUNK_BYTES), b""):
                hasher.update(chunk)
        digest = hasher.hexdigest()
        if digest in seen_hashes:
            continue
        seen_hashes.add(digest)
        unique.append(p)
    if not unique:
        raise ValueError("Supply at least one readable mod archive.")

    entries: list[tuple[str, Path | bytes]] = []
    if len(unique) == 1:
        entries.append((unique[0].name, unique[0]))
        default_name = clean_mod_name(unique[0].stem)
    else:
        for idx, p in enumerate(unique, start=1):
            entries.append((f"{idx:03d}-{p.name}", p))
        # Merge ui/jkstrings.uni, misc/models.dat, misc/sabers.dat as JKWeb does.
        str_copies = [raw for p in unique if (raw := _gob_member_bytes(p, STRINGS_PATH)) is not None]
        if len(str_copies) >= 2:
            base_str = _retail_member_bytes(data_dir, game, STRINGS_PATH)
            merged = merge_strings(str_copies, base_str)
            if merged is not None:
                entries.append((STRINGS_PATH, merged))
        for rel_path, count_label, fields, same in LIST_FILES:
            list_copies = [raw for p in unique if (raw := _gob_member_bytes(p, rel_path)) is not None]
            if len(list_copies) >= 2:
                merged = merge_list(list_copies, count_label, fields, same)
                if merged is not None:
                    entries.append((rel_path, merged))
        default_name = set_mod_name([p.stem for p in unique])

    entries.sort(key=lambda item: item[0])
    fp = fingerprint_sources(entries)
    name = clean_mod_name(mod_name) if mod_name else default_name
    models, is_sbx = _scan_gob_metadata_from_paths(unique)
    return ModMount(
        kind="mod_gobs",
        vfs_path=vfs_path,
        name=name,
        fingerprint=fp,
        tail=encode_tail(fp, name),
        files=tuple(entries),
        gob_models=models,
        entry_names=tuple(rel for rel, _ in entries),
        is_sbx=is_sbx,
    )


def resolve_mod_mount(
    *,
    model_gob: Path | None = None,
    mod_pack: Path | None = None,
    mod_dir: Path | None = None,
    mod_gobs: Sequence[Path] | None = None,
    mod_name: str | None = None,
    data_dir: Path | None = None,
    game: str = "jk1",
) -> ModMount | None:
    """Resolve at most one mod source into a ``ModMount`` (or ``None`` for stock play)."""
    supplied = sum(bool(x) for x in (model_gob, mod_pack, mod_dir, mod_gobs))
    if supplied > 1:
        raise ValueError("Choose only one of --model-gob, --mod-pack, --mod-dir, or --mod-gobs.")
    if model_gob:
        return resolve_model_gob(model_gob, game=game, mod_name=mod_name)
    if mod_pack:
        return resolve_mod_pack(mod_pack, mod_name=mod_name)
    if mod_dir:
        return resolve_mod_dir(mod_dir, mod_name=mod_name)
    if mod_gobs:
        return resolve_mod_gobs(mod_gobs, data_dir=data_dir, game=game, mod_name=mod_name)
    if mod_name:
        raise ValueError("--mod-name requires --model-gob, --mod-pack, --mod-dir, or --mod-gobs.")
    return None
