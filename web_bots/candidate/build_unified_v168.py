"""Rebuild the opt-in JKWeb WASM unified-v168 candidate bot with Emscripten 6.0.12."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BOT_OBJ = "CMakeFiles/sith_engine.dir/src/AI/jkBot.c.o"
PERSONA_OBJ = "CMakeFiles/sith_engine.dir/src/AI/jkBotPersona.c.o"
GUI_MP_OBJ = "CMakeFiles/sith_engine.dir/src/Gui/jkGUIMultiplayer.c.o"
MAIN_OBJ = "CMakeFiles/sith_engine.dir/src/Main/Main.c.o"
JKMAIN_OBJ = "CMakeFiles/sith_engine.dir/src/Main/jkMain.c.o"
C3_DOOR_PATCH = HERE / "c3-door-access.patch"
UNIFIED_PATCH = HERE / "unified-v168.patch"
UNIFIED_PATCH_SHA = "23747126642e09700ed376074fb83ac28dfecfe408b7bcbc1b3ce0600978f459"


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build(source: Path, generated_headers: Path, out: Path, archive: Path | None = None) -> dict:
    archive = (archive or REPO / "web_bots/engine-relink.tar.gz").resolve()
    manifest = json.loads((REPO / "web_bots/BUILD.json").read_bytes())
    archive_sha = digest(archive)
    if archive_sha != manifest["files"]["web_bots/engine-relink.tar.gz"]["sha256"]:
        raise ValueError("Relink archive does not match web_bots/BUILD.json")
    unified_sha = digest(UNIFIED_PATCH)
    if unified_sha != UNIFIED_PATCH_SHA:
        raise ValueError(f"unified-v168.patch SHA mismatch: {unified_sha} != {UNIFIED_PATCH_SHA}")
    version = subprocess.check_output(["emcc", "--version"], text=True).splitlines()[0]
    if "6.0.12" not in version:
        raise ValueError("Expected Emscripten 6.0.12")
    if out.exists() or any((p / ".git").exists() for p in (out, *out.parents)):
        raise ValueError("Choose an unused external output directory outside any git repo")

    with TemporaryDirectory(prefix="jkweb-unified-v168-") as tmp:
        work = Path(tmp)
        staged = work / "source"
        relink = work / "relink"
        relink.mkdir()
        shutil.copytree(source / "src", staged / "src")
        for patch_file in (C3_DOOR_PATCH, UNIFIED_PATCH):
            subprocess.run(
                ["patch", "--quiet", "--batch", "--fuzz=0", "-p1", "-i", str(patch_file)],
                cwd=staged,
                check=True,
            )
        with tarfile.open(archive) as tar:
            tar.extractall(relink, filter="data")
        cfg = json.loads((relink / "link.json").read_bytes())
        link = cfg["link"]
        if (
            link[0] != "em++"
            or link.count(BOT_OBJ) != 1
            or link.count(PERSONA_OBJ) != 1
            or link.count(GUI_MP_OBJ) != 1
            or link.count(MAIN_OBJ) != 1
            or link.count(JKMAIN_OBJ) != 1
        ):
            raise ValueError("Unexpected relink command in engine-relink.tar.gz")
        compile_flags = [
            f for f in cfg["compile_args"]
            if not f.startswith(("-Ilibsmacker", "-ffile-prefix-map="))
        ]
        src_root = staged / "src"
        common_flags = [
            *compile_flags,
            f"-ffile-prefix-map={staged}=jkweb",
            f"-I{src_root}",
            f"-I{generated_headers}",
            f"-I{src_root / 'external/SDL2/include'}",
            f"-I{src_root / 'external/nativefiledialog-extended'}",
            f"-I{src_root / 'external'}",
            "-Wno-unused-function",
        ]
        rebuilt_units = (
            ("AI/jkBot.c", BOT_OBJ),
            ("AI/jkBotPersona.c", PERSONA_OBJ),
            ("Gui/jkGUIMultiplayer.c", GUI_MP_OBJ),
            ("Main/Main.c", MAIN_OBJ),
            ("Main/jkMain.c", JKMAIN_OBJ),
        )
        for rel_src, rel_obj in rebuilt_units:
            subprocess.run(
                [
                    "emcc",
                    *common_flags,
                    "-c",
                    str(src_root / rel_src),
                    "-o",
                    str(relink / rel_obj),
                ],
                cwd=relink,
                check=True,
                timeout=180,
            )
        subprocess.run(link, cwd=relink, check=True, timeout=480)
        wasm, js = relink / "openjkdf2.wasm", relink / "openjkdf2.js"
        out.mkdir(parents=True)
        for artifact in (wasm, js):
            shutil.copyfile(artifact, out / artifact.name)
        receipt = {
            "candidate": "jkweb-unified-v168",
            "emscripten": version,
            "base_archive_sha256": archive_sha,
            "c3_door_patch_sha256": digest(C3_DOOR_PATCH),
            "unified_patch_sha256": unified_sha,
            "bot_object_sha256": digest(relink / BOT_OBJ),
            "persona_object_sha256": digest(relink / PERSONA_OBJ),
            "gui_multiplayer_object_sha256": digest(relink / GUI_MP_OBJ),
            "main_object_sha256": digest(relink / MAIN_OBJ),
            "jkmain_object_sha256": digest(relink / JKMAIN_OBJ),
            "files": {
                "openjkdf2.wasm": {"sha256": digest(out / "openjkdf2.wasm"), "bytes": (out / "openjkdf2.wasm").stat().st_size},
                "openjkdf2.js": {"sha256": digest(out / "openjkdf2.js"), "bytes": (out / "openjkdf2.js").stat().st_size},
            },
        }
        (out / "unified-v168-wasm.json").write_text(json.dumps(receipt, indent=2) + "\n")
        print(json.dumps(receipt, indent=2), flush=True)
        return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="Packaged JKWeb OpenJKDF2 source checkout")
    parser.add_argument("--generated", required=True, type=Path, help="CMake generated headers directory")
    parser.add_argument("--output", required=True, type=Path, help="Unused external output directory")
    parser.add_argument("--archive", type=Path, help="Optional engine-relink.tar.gz override")
    args = parser.parse_args()
    build(args.source.resolve(), args.generated.resolve(), args.output.resolve(), args.archive)
