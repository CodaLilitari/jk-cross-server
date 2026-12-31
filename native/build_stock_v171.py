#!/usr/bin/env python3
"""Build the stock v171 Linux GNS client using the published v170 relink inputs.

Create an unprefixed upstream.tar with git archive of b724b7f5. Use the v170
Arena tree as --arena, an extracted Ubuntu 24.04 amd64 library directory as
--noble and an external, new output directory. Provide either the consolidated
v171 stock --patch or the frozen JKZone --ai-dir containing jkBot.c. Only
jkBot.c and its included policy files change in this incremental build.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tarfile

UPSTREAM = "b724b7f5bc8c01c4b587b959cb1b47b044f70cbd"
TAR_SHA = "c26ce97d15227ae517096e03af773c0ee2eae144f69b6b2ef7404125737173be"
V170_PATCH = "017f359a4eb5bb5d67e3cb75cbd98dbeb7e74e0dd2fda6a696bfae9e36c8262f"
V170_ARCHIVE = "68769cd9561e74880bdf86afe0dc397c9a3e3b228ef37067b67fc2657400ebaa"
V170_JKZONE = "b408c7f79fefa3e766380018e8d8c363d80dc79ebf662fba08ac465f352f933d"
V170_RECEIPT = "7676142341d6ec81f6c11224eaf8baa67bd82ea80b3a49a3ecd83f303b3b8e43"
BUNDLE = "competitive-relink-linux-x86_64.tar.gz"
PATCH = "native/candidate/bot-competitive-v171.patch"
BOT = "CMakeFiles/sith_engine.dir/src/AI/jkBot.c.o"
NETWORK = "GameNetworkingSockets/lib/libGameNetworkingSockets.so"
TRANSFER = {"jkBot.c", "jkBotHearing.inc", "jkBotNavigate.inc", "jkBotNavigation.inc", "jkBotSbxLoco.inc"}
POLICY = {"jkBot.c", "jkBotCombat.inc", "jkBotForce.inc", "jkBotSbx.inc", "jkBotSbx.h"}
PRIVATE = re.compile(rb"/(?:root|home|Users|mnt|dev/shm|tmp)/|[A-Za-z]:\\Users\\")
LIBRARIES = {
    "openal": "libopenal.so.1", "GL": "libGL.so.1", "gtk-3": "libgtk-3.so.0",
    "gdk-3": "libgdk-3.so.0", "pangocairo-1.0": "libpangocairo-1.0.so.0",
    "cairo-gobject": "libcairo-gobject.so.2", "gdk_pixbuf-2.0": "libgdk_pixbuf-2.0.so.0",
    "atk-1.0": "libatk-1.0.so.0", "pango-1.0": "libpango-1.0.so.0",
    "cairo": "libcairo.so.2", "harfbuzz": "libharfbuzz.so.0",
    "gio-2.0": "libgio-2.0.so.0", "gobject-2.0": "libgobject-2.0.so.0",
    "glib-2.0": "libglib-2.0.so.0", "z": "libz.so.1", "dl": "libdl.so.2",
    "curl": "libcurl.so.4", "crypto": "libcrypto.so.3",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(path, expected):
    require(sha(path) == expected, f"Unexpected content in {path.name}")


def read(path):
    return json.loads(path.read_bytes())


def run(argv, cwd, timeout=120):
    result = subprocess.run(argv, cwd=cwd, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"{argv[0]} failed\n{result.stdout}")
    return result.stdout


def parts(raw):
    return re.split(rb"(?m)(?=^diff --git )", raw)


def ai_name(section):
    match = re.match(rb"diff --git a/src/AI/([\w.]+) b/src/AI/\1\nnew file mode 100644\n", section)
    return match.group(1).decode() if match else None


def ai_files(raw):
    result = {}
    for section in parts(raw):
        name = ai_name(section)
        if not name:
            continue
        lines = section.split(b"\n", 6)[6].splitlines(keepends=True)
        require(all(line.startswith(b"+") for line in lines), f"Non-addition in {name}")
        result[name] = b"".join(line[1:] for line in lines)
    return result


def addition(name, data):
    require(data.endswith(b"\n") and b"\r" not in data, f"Expected LF text for {name}")
    blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()[:7]
    path = "src/AI/" + name
    count = data.count(b"\n")
    header = (f"diff --git a/{path} b/{path}\nnew file mode 100644\n"
              f"index 0000000..{blob}\n--- /dev/null\n+++ b/{path}\n"
              f"@@ -0,0 +1,{count} @@\n")
    return header.encode() + b"".join(b"+" + line for line in data.splitlines(keepends=True))


def assemble_patch(native, donor, patch):
    old = native / "candidate/bot-competitive-v170.patch"
    zone = native / "candidate/bot-jkzone-mots-fixes-v170.patch"
    verify(old, V170_PATCH)
    verify(zone, V170_JKZONE)
    stock, baseline = ai_files(old.read_bytes()), ai_files(zone.read_bytes())
    require(stock.keys() == baseline.keys(), "Unexpected JKZone file set")
    require({n for n in stock if stock[n] != baseline[n]} == TRANSFER, "Unexpected JKZone baseline delta")
    new = ai_files(patch.read_bytes()) if patch else {n: (donor / n).read_bytes() for n in stock}
    require(stock.keys() == new.keys(), "Unexpected v171 file set")
    changes = {n for n in stock if baseline[n] != new[n]}
    require(changes <= POLICY, f"Unreviewed AI delta {changes - POLICY}")
    result = b"".join(addition(n, new[n]) if (n := ai_name(section)) and stock[n] != new[n]
                       else section for section in parts(old.read_bytes()))
    if patch:
        require(result == patch.read_bytes(), "Patch changes stock code outside the reviewed AI changes")
    require(not PRIVATE.search(result), "Private path in generated patch")
    return result, new, sorted(changes)


def compile_bot(src, obj, gen, flags):
    source = src / "src/AI/jkBot.c"
    log = run(["cc", *flags, f"-fmacro-prefix-map={source}=/src/AI/jkBot.c",
               "-I" + str(src / "src"), "-I" + str(gen), "-MMD", "-MF", gen / "bot.d",
               "-c", source, "-o", obj], src)
    require(not log.strip(), f"Unexpected compiler diagnostics\n{log}")
    require(not PRIVATE.search(obj.read_bytes()), "Private path in controller object")


def check_main(src, gen, flags, policy):
    # Main.c uses color helpers from jkBotSbx.h. Require identical object code
    # before and after the policy change before retaining the original Main.o.
    source = src / "src/Main/Main.c"
    args = ["cc", *flags, "-DLINUX_TMP", f"-fmacro-prefix-map={source}=/src/Main/Main.c",
            "-I" + str(src / "src"), "-I" + str(gen),
            "-I" + str(src / "src/external/nativefiledialog-extended"),
            "-I/usr/include/SDL3", "-I/usr/include/AL", "-c", source]
    for name, data in (("old", (src / "src/AI/jkBotSbx.h").read_bytes()), ("new", policy)):
        include = gen / name
        (include / "AI").mkdir(parents=True)
        (include / "AI/jkBotSbx.h").write_bytes(data)
        run([args[0], "-I" + str(include), *args[1:], "-o", include / "main.o"], src)
    require(sha(gen / "old/main.o") == sha(gen / "new/main.o"), "Main.c code changed. Rebuild Main.c too.")


def link(objects, noble):
    recipe = [p for p in read(objects / "link.json") if not p.startswith("-L")]
    argv = [str(noble / LIBRARIES[p[2:]]) if p.startswith("-l") else p for p in recipe]
    argv += [f"-Wl,-rpath-link,{noble}", noble / "libm.so.6", noble / "libstdc++.so.6",
             noble / "libc.so.6", noble / "ld-linux-x86-64.so.2"]
    run(argv, objects)
    return objects / "jk-bot-competitive-relinked"


def bundle(original, objects, dest):
    # Drop obsolete absolute search paths. Preserve every supplied object,
    # library, license, libsmacker source and relink entry point.
    recipe = [p for p in read(objects / "link.json") if not p.startswith("-L")]
    (objects / "link.json").write_text(json.dumps(recipe, indent=2) + "\n")
    (objects / "original-link.txt").write_text(shlex.join(recipe) + "\n")
    with tarfile.open(original) as old, dest.open("wb") as stream:
        with gzip.GzipFile(filename="", fileobj=stream, mode="wb", mtime=0) as gz:
            with tarfile.open(fileobj=gz, mode="w|", format=tarfile.GNU_FORMAT) as out:
                for member in old:
                    require(member.isfile(), "Unexpected relink member")
                    path = objects / member.name
                    data = path.read_bytes()
                    if path.suffix in {".json", ".txt", ".py"}:
                        require(not PRIVATE.search(data), f"Private path in {member.name}")
                    member.size = len(data)
                    member.mtime = member.uid = member.gid = 0
                    member.uname = member.gname = ""
                    out.addfile(member, io.BytesIO(data))


def build(args):
    native = args.arena.resolve() / "native"
    old_receipt = native / "v170-stock-build.json"
    upstream = args.upstream_tar.resolve()
    original = native / BUNDLE
    libs = args.noble.resolve()
    verify(upstream, TAR_SHA)
    verify(old_receipt, V170_RECEIPT)
    verify(original, V170_ARCHIVE)
    v170 = read(old_receipt)
    verify(libs / "libm.so.6", v170["target_libm_sha256"])
    verify(native / "red-candidate-build.json",
           "30bdb47063db0e51522cd60b0cd530c21880b7f42b500e2e4f689d25f0b04ac8")
    flags = read(native / "red-candidate-build.json")["flags"]
    work = args.output.resolve()
    require(not any((p / ".git").exists() for p in (work, *work.parents)),
            "Use an external build directory")
    work.mkdir(parents=True, exist_ok=False)
    stage = work / "stage"
    dest = stage / "native"
    binary_dir = stage / "bin/bots-linux-x86_64"
    src, check_src, objects, gen = [work / s for s in ("src170", "src171", "objects", "gen")]
    for path in (dest / "candidate", binary_dir, src, check_src, objects, gen, work / "tmp"):
        path.mkdir(parents=True)
    os.environ.update(TMPDIR=str(work / "tmp"), PYTHONDONTWRITEBYTECODE="1", LC_ALL="C")
    raw_patch, new_ai, delta = assemble_patch(native, args.ai_dir, args.patch)
    (stage / PATCH).write_bytes(raw_patch)
    with tarfile.open(original) as tar:
        tar.extractall(objects, filter="data")
    with tarfile.open(upstream) as tar:
        tar.extractall(src, filter="data")
        tar.extractall(check_src, filter="data")
    for root, patch in ((src, native / "candidate/bot-competitive-v170.patch"), (check_src, stage / PATCH)):
        log = run(["patch", "--batch", "--fuzz=0", "-p1", "-i", patch], root)
        require("offset" not in log and "fuzz" not in log, "Inexact patch application")
    for name, data in new_ai.items():
        require((check_src / "src/AI" / name).read_bytes() == data, f"Patch mismatch in {name}")
    verify(objects / NETWORK, v170["gns_sha256"])
    verify(objects / BOT, v170["rebuilt_objects"]["AI/jkBot"])
    # The AI unit accesses no embedded resources. Require exact reproduction
    # of v170's controller with this header before accepting the new build.
    run([args.cog_python, "-B", "-m", "cogapp", "-d", "-D", f"symbols_fpath={src}/symbols.syms",
         "-D", f"project_root={src}", "-D", "embedded_resources=", "-o", gen / "globals.h",
         src / "src/globals.h.cog"], work)
    compile_bot(src, objects / BOT, gen, flags)
    verify(objects / BOT, v170["rebuilt_objects"]["AI/jkBot"])
    verify(link(objects, libs), v170["binary_sha256"])
    print("Verified byte-identical stock v170 AI object and executable", flush=True)
    check_main(src, gen, flags, new_ai["jkBotSbx.h"])
    compile_bot(check_src, objects / BOT, gen, flags)
    binary = link(objects, libs)
    binary.chmod(0o755)
    shutil.copy2(binary, binary_dir / "jk-bot-competitive")
    verify(binary_dir / "jk-bot-competitive", sha(binary))
    bundle(original, objects, dest / BUNDLE)
    with tarfile.open(dest / BUNDLE) as tar:
        tar.extractall(work / "relinked", filter="data")
    verify(link(work / "relinked", libs), sha(binary))
    dynamic = run(["readelf", "-d", binary], work)
    versions = run(["readelf", "-V", binary], work)
    require("Library runpath: [$ORIGIN]" in dynamic, "Bad RUNPATH")
    abi = {}
    for tag in ("GLIBC", "GLIBCXX", "CXXABI"):
        names = re.findall(r"Name: " + tag + r"_([0-9.]+)", versions)
        maxver = max(names, key=lambda s: tuple(map(int, s.split("."))))
        key = "required_" + tag.lower()
        require(maxver == v170[key], f"Runtime requirement changed for {tag}")
        abi[key] = maxver
    require(str(work).encode() not in binary.read_bytes(), "New build path in binary")
    shutil.copyfile(Path(__file__), dest / "build_stock_v171.py")
    receipt = {
        "candidate": "v171",
        "repository": v170["repository"],
        "base_commit": UPSTREAM,
        "patch": PATCH,
        "patch_sha256": sha(stage / PATCH),
        "clock": "original engine clock",
        "binary_sha256": sha(binary),
        "binary_bytes": binary.stat().st_size,
        "gns_sha256": sha(objects / NETWORK),
        "relink_tar_sha256": sha(dest / BUNDLE),
        "target_libm_sha256": v170["target_libm_sha256"],
        **abi,
        "runpath": "$ORIGIN",
        "ai_compiler_warnings": 0,
        "rebuilt_objects": {"AI/jkBot": sha(objects / BOT)},
        "incremental_rebuild": {
            "builder": "native/build_stock_v171.py",
            "builder_sha256": sha(Path(__file__)),
            "compiler": run(["cc", "--version"], work).splitlines()[0],
            "linker": run(["ld", "--version"], work).splitlines()[0],
            "upstream_archive_sha256": TAR_SHA,
            "parent": "v170-stock-build.json",
            "parent_relink_sha256": V170_ARCHIVE,
            "parent_patch_sha256": V170_PATCH,
            "jkzone_v170_patch_sha256": V170_JKZONE,
            "jkzone_v170_ai_files": sorted(TRANSFER),
            "jkzone_v170_ai_changes": [
                "CTF defense, carrier prioritization, interception and urgent flag runs",
                "Multi-round bot state reset, elevated flag navigation and standing lift support"
            ],
            "v171_ai_delta_from_jkzone_v170": delta,
            "ai_sha256": {n: sha(check_src / "src/AI" / n) for n in sorted(TRANSFER | set(delta))},
            "reused": "All other application objects, static libraries and GNS from stock v170.",
            "checks": [
                "Exact v170 AI object and executable reproduced before the v171 rebuild.",
                "Consolidated v171 patch applied to pinned stock source with zero fuzz or offsets.",
                "Shared header generated identical Main.c object code in a controlled before-and-after compile.",
                "Extracted v171 relink archive reproduced the executable with the same Noble linker inputs."
            ]
        }
    }
    raw = (json.dumps(receipt, indent=2) + "\n").encode()
    require(not PRIVATE.search(raw), "Private path in receipt")
    (dest / "v171-stock-build.json").write_bytes(raw)
    print("Verified v171 stock binary", sha(binary), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("arena", "upstream-tar", "noble", "output"):
        parser.add_argument("--" + field, type=Path, required=True)
    parser.add_argument("--cog-python", default=sys.executable)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--ai-dir", type=Path)
    mode.add_argument("--patch", type=Path)
    build(parser.parse_args())


if __name__ == "__main__":
    main()
