#!/usr/bin/env python3
"""Build the Linux x86-64 JKZone bot client and its relink kit from an OpenJedaii checkout.

Use Ubuntu 24.04 with the packages from OpenJedaii's docs/DESKTOP_SOURCE_RELEASE.md,
ninja-build, and a Python environment that has cogapp and Pillow. Then:

  git clone https://github.com/CodaLilitari/OpenJedaii engine
  git -C engine checkout BASE           # the base below
  git -C engine submodule update --init --recursive
  python3 -B native/build_jkzone.py --engine engine --work /tmp/jkzone --output /tmp/jkzone-out

The script applies the bot patch, builds the client, packs the objects and
libsmacker's sources, and links the client from that kit. It writes nothing to
this repository. To move the bots to a newer OpenJedaii, merge the patch into the
new base, export it again and update BASE, TREE and PATCH.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
BASE = "afab1e7ca0cd42d5511d9a0b12f1bb8c88c29f25"
TREE = "30b8478524b4c334c583a09175e91e6bf151629c"
PATCH = "native/candidate/bot-openjedaii-v180.patch"
LIBRARIES = "bin/bots-linux-x86_64"
KIT = "jkzone-relink-linux-x86_64.tar.gz"
CLIENT = "jk-bot-jkzone"
CONTROLLER = "CMakeFiles/sith_engine.dir/src/AI/jkBot.c.o"
# System libraries the client loads, and the names to link when they come from another directory.
SYSTEM = {
    "openal": "libopenal.so.1", "GL": "libGL.so.1", "gtk-3": "libgtk-3.so.0", "gdk-3": "libgdk-3.so.0",
    "pangocairo-1.0": "libpangocairo-1.0.so.0", "cairo-gobject": "libcairo-gobject.so.2",
    "gdk_pixbuf-2.0": "libgdk_pixbuf-2.0.so.0", "atk-1.0": "libatk-1.0.so.0", "pango-1.0": "libpango-1.0.so.0",
    "cairo": "libcairo.so.2", "harfbuzz": "libharfbuzz.so.0", "gio-2.0": "libgio-2.0.so.0",
    "gobject-2.0": "libgobject-2.0.so.0", "glib-2.0": "libglib-2.0.so.0", "z": "libz.so.1", "dl": "libdl.so.2",
    "curl": "libcurl.so.4", "crypto": "libcrypto.so.3",
}
RELINK = '''#!/usr/bin/env python3
"""Rebuild modified libsmacker or reuse the original objects, then relink."""
import argparse, json, os, subprocess
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
p=argparse.ArgumentParser()
p.add_argument('--original-objects',action='store_true')
p.add_argument('--noble',type=Path,help='Optional Ubuntu 24.04 library directory')
args=p.parse_args()
if not args.original_objects:
    for name in ['smacker','smk_bitstream','smk_hufftree']:
        subprocess.run(['cc','-O2','-fshort-wchar','-c',f'libsmacker/{name}.c','-o',
            f'CMakeFiles/sith_engine.dir/src/external/libsmacker/{name}.c.o'],check=True)
cmd=json.loads(Path('link.json').read_text())
libs=json.loads(Path('system-libraries.json').read_text())
if args.noble:
    cmd=[str(args.noble/libs[x[2:]]) if x.startswith('-l') else x for x in cmd]
    cmd+=['-Wl,-rpath-link,'+str(args.noble)]
    cmd+=[str(args.noble/f) for f in ('libm.so.6','libstdc++.so.6','libc.so.6','ld-linux-x86-64.so.2')]
subprocess.run(cmd,check=True)
subprocess.run(['strip','jk-bot-jkzone'],check=True)
'''


def run(*command, **options):
    return subprocess.run([str(part) for part in command], check=True, **options)


def text(*command, **options):
    return run(*command, stdout=subprocess.PIPE, text=True, **options).stdout.strip()


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(engine: Path) -> None:
    """Leave the engine checkout at BASE with exactly the bot patch applied."""
    if text("git", "-C", engine, "rev-parse", "HEAD") != BASE:
        raise SystemExit(f"Check out {BASE} in {engine} first.")
    if not text("git", "-C", engine, "status", "--porcelain", "--ignore-submodules=all", "--untracked-files=no"):
        run("git", "-C", engine, "apply", "--index", "--whitespace=nowarn", ROOT / PATCH)
    dirty = text("git", "-C", engine, "diff", "--name-only", "--ignore-submodules=all")
    if dirty or text("git", "-C", engine, "write-tree") != TREE:
        raise SystemExit(f"{engine} is not {BASE} plus {PATCH}.")


def compile_client(engine: Path, build: Path) -> None:
    # Clang's own variable reaches the bundled libraries too, which set their own flags.
    # The objects then name source files the same way wherever they are built.
    names = f"# +-ffile-prefix-map={engine}/= +-ffile-prefix-map={build}/=build/"
    env = dict(os.environ, CC="clang", CXX="clang++", CCC_OVERRIDE_OPTIONS=names,
               OPENJKDF2_RELEASE_COMMIT=BASE, OPENJKDF2_RELEASE_COMMIT_SHORT=BASE[:8],
               TARGET_BUILD_TESTS="0", DEBUG_QOL_CHEATS="0", EXPERIMENTAL_FIXED_POINT="0",
               OPENJKDF2_FORCE_ASAN="0", OPENJKDF2_NO_ASAN="1")
    run("cmake", "-S", engine, "-B", build, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
        "-DOPENJKDF2_AGENT_HOOKS=OFF", env=env)
    run("cmake", "--build", build, "--target", "openjkdf2", env=env)


def link_command(build: Path) -> list[str]:
    """The client's link step with paths relative to the kit."""
    line = text("ninja", "-C", build, "-t", "commands", "openjkdf2").splitlines()[-1]
    step = next(part for part in line.split(" && ") if " -o openjkdf2 " in part)
    out = []
    for word in step.split():
        name = Path(word).name
        if word.startswith(("-L", "-Wl,-rpath")):
            continue
        if word.startswith("/") and name in ("libopenal.so", "libcrypto.so"):
            word = "-l" + name[3:-3]
        elif word.startswith("/") and name == "libGLEW.a":
            word = "system-static/libGLEW.a"
        elif word.startswith("/") and name == "clang++":
            word = name
        elif word.startswith("/"):
            raise SystemExit("Unexpected library in the link step: " + word)
        out.append(CLIENT if word == "openjkdf2" else word)
    missing = {word[2:] for word in out if word.startswith("-l")} - SYSTEM.keys()
    if missing:
        raise SystemExit("New system libraries in the link step: " + ", ".join(sorted(missing)))
    return out + ["-Wl,-rpath,$ORIGIN"]


def make_kit(engine: Path, build: Path, kit: Path) -> None:
    command = link_command(build)
    kit.mkdir(parents=True)
    for name in dict.fromkeys(command):
        if name.endswith((".o", ".a", ".so")):
            source = build / name
            if name.startswith("system-static/"):
                source = Path("/usr/lib/x86_64-linux-gnu") / Path(name).name
            elif name.endswith("libGameNetworkingSockets.so"):
                source = ROOT / LIBRARIES / "libGameNetworkingSockets.so"
            (kit / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, kit / name)
    smacker = kit / "libsmacker"
    shutil.copytree(engine / "src/external/libsmacker", smacker)
    for name in ("types_enums.h", "engine_config.h"):
        shutil.copyfile(engine / "src" / name, smacker / name)
    shutil.copyfile(engine / "LICENSE.md", smacker / "ENGINE_LICENSE.md")
    (kit / "link.json").write_text(json.dumps(command, indent=1) + "\n", encoding="utf8")
    (kit / "system-libraries.json").write_text(json.dumps(SYSTEM, indent=1) + "\n", encoding="utf8")
    (kit / "relink.py").write_text(RELINK, encoding="utf8")


def pack(kit: Path, target: Path) -> int:
    """A tarball whose bytes depend only on the files in it."""
    names = sorted(path.relative_to(kit).as_posix() for path in kit.rglob("*") if path.is_file())
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w", format=tarfile.GNU_FORMAT) as bundle:
        for name in names:
            item = tarfile.TarInfo(name)
            item.size, item.mode = (kit / name).stat().st_size, 0o644
            with (kit / name).open("rb") as stream:
                bundle.addfile(item, stream)
    with target.open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=9, mtime=0) as out:
        out.write(data.getvalue())
    return len(names)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--engine", type=Path, required=True, help="OpenJedaii checkout at BASE with its submodules")
    parser.add_argument("--work", type=Path, required=True, help="empty directory for the build")
    parser.add_argument("--output", type=Path, required=True, help="empty directory for the client, kit and build record")
    parser.add_argument("--noble", type=Path, default=Path("/usr/lib/x86_64-linux-gnu"),
                        help="Ubuntu 24.04 amd64 library directory to link against")
    args = parser.parse_args()
    engine, work, output = args.engine.resolve(), args.work.resolve(), args.output.resolve()
    for folder in (work, output):
        folder.mkdir(parents=True, exist_ok=True)
        if any(folder.iterdir()):
            parser.error(f"{folder} is not empty")
    prepare(engine)
    build, kit = work / "build", work / "kit"
    compile_client(engine, build)
    make_kit(engine, build, kit)
    members = pack(kit, output / KIT)
    run("python3", "-B", "relink.py", "--original-objects", "--noble", args.noble, cwd=kit)
    shutil.copyfile(kit / CLIENT, output / CLIENT)
    (output / CLIENT).chmod(0o755)
    record = {
        "base_commit": BASE, "patched_tree": TREE, "patch": PATCH, "patch_sha256": digest(ROOT / PATCH),
        "compiler": text("clang", "--version").splitlines()[0], "linker": text("ld", "--version").splitlines()[0],
        "client_sha256": digest(output / CLIENT), "client_bytes": (output / CLIENT).stat().st_size,
        "kit_sha256": digest(output / KIT), "kit_members": members,
        "controller_object": CONTROLLER, "controller_object_sha256": digest(kit / CONTROLLER),
    }
    (output / "build.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf8")
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
