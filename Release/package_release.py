"""Package the v1.009 differential release using the common guide and quality gate."""

import argparse
import json
from pathlib import Path
import shutil
import sys
import zipfile

PROJECT = Path(__file__).resolve().parents[1]
PREP = PROJECT / "Analysis/first-release"
DISPATCH = PROJECT / "Dispatch"
WORKSPACE = PROJECT.parents[1]
BUILD = PROJECT / "Analysis/local-build-v1.009-font650"
TARGET = "split_Windows/split.exe"
PLATFORM = "Windows Steam"
GAME_VERSION = "v1.009（Stable）"
sys.path.insert(0, str(WORKSPACE / ".agents/skills/game-release-patch/scripts"))
from create_release_patch import check_custom_quality, make_guide, next_version, previous_changelog, sha256


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--stage-only", action="store_true")
    args = parser.parse_args()
    links = json.loads((DISPATCH / "release_links.json").read_text("utf-8-sig"))
    build = json.loads((BUILD / "build_manifest.json").read_text("utf-8"))
    before = json.loads((PROJECT / "Verification/build_manifest.json").read_text("utf-8"))
    decoder = WORKSPACE / "Tools/HDiffPatch/windows64/hpatchz.exe"
    sources = {
        "汉化文件/split.hdiff": PREP / "split.hdiff",
        "PatchTools/hpatchz.exe": decoder,
        **{f"PatchTools/{path.name}": path for path in sorted(Path(__file__).parent.glob("*.txt"))},
    }
    version = next_version(DISPATCH, "s.p.l.i.t")
    if version != "1.0":
        parser.error("Update the release version, build and change log before packaging another version.")
    name = f"s.p.l.i.t_子非鱼汉化{version}.zip"
    if args.dry_run:
        print(json.dumps({"archive": name, "target": TARGET, "sources": list(sources)}, ensure_ascii=False))
        return
    check_custom_quality(PROJECT, [(BUILD / "split.exe", TARGET)], GAME_VERSION, PLATFORM)
    stage = DISPATCH / "Files"
    for relative, path in sources.items():
        destination = stage / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
    (stage / "PatchTools/patch.ps1").write_text(
        Path(__file__).with_name("patch.ps1").read_text("utf-8-sig"), "utf-8-sig")
    config = {"original": build["original_sha256"], "patched": build["patched_sha256"],
              "previous": [before["patched_sha256"]], "delta": sha256(sources["汉化文件/split.hdiff"]),
              "decoder": sha256(decoder)}
    (stage / "PatchTools/config.json").write_text(json.dumps(config, indent=2) + "\n", "utf-8")
    for action, label in (("install", "安装汉化"), ("uninstall", "卸载汉化")):
        (stage / f"{label}.cmd").write_text(
            '@echo off\nchcp 65001 >nul\npowershell.exe -NoProfile -ExecutionPolicy Bypass '
            f'-File "%~dp0PatchTools\\patch.ps1" -Action {action}\n'
            'set "PATCH_RESULT=%ERRORLEVEL%"\npause\nexit /b %PATCH_RESULT%\n', "ascii", newline="\r\n")
    if args.stage_only:
        return
    guide = argparse.Namespace(
        title="[子非鱼Ai汉化]《s.p.l.i.t》/《s.p.l.i.t》",
        steam_url="https://store.steampowered.com/app/3684610/",
        introduction="一部第一人称短篇心理恐怖游戏。你将在 IRC 里与同伴交换情报，操作终端、浏览文件并输入指令，解开一座秘密电子设施里的谜题。",
        install="把补丁解压到 Steam 的 s.p.l.i.t 游戏根目录，双击「安装汉化.cmd」，完成后从 Steam 启动游戏。",
        upgrade="覆盖解压新版补丁后，再双击「安装汉化.cmd」。",
        uninstall="双击「卸载汉化.cmd」。",
        game_version=GAME_VERSION, platform=PLATFORM,
        coverage="菜单、字幕、IRC 对话、终端提示，以及启动警告、登录界面等贴图文字。终端命令保留原有输入方式。",
        release_date="2026-11-30", changes="首次发布", **{key: links[key] for key in (
            "download_url", "mirror_url", "share_name", "feedback_url", "feedback_name", "feedback_service")},
    )
    (stage / "补丁说明.txt").write_text(make_guide(guide, version, previous_changelog(DISPATCH, "s.p.l.i.t", version)), "utf-8-sig")
    delta = "汉化文件/split.hdiff"
    paths = sorted(set(sources) | {"PatchTools/patch.ps1", "PatchTools/config.json", "安装汉化.cmd", "卸载汉化.cmd"})
    manifest = {
        "archive": name, "created": guide.release_date, "install_mode": "binary_delta",
        "files": [{"path": TARGET, "archive_path": delta, "sha256": config["delta"],
                   "size": (stage / delta).stat().st_size, "installed_sha256": config["patched"]}],
        "auxiliary": [{"path": path, "sha256": sha256(stage / path), "size": (stage / path).stat().st_size}
                      for path in paths if path != delta],
    }
    (stage / "PATCH_MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", "utf-8")
    checksums = "\n".join(f"{sha256(stage / path)}  {path}" for path in [*paths, "补丁说明.txt", "PATCH_MANIFEST.json"])
    (stage / "SHA256SUMS.txt").write_text(checksums + "\n", "utf-8")
    with zipfile.ZipFile(DISPATCH / name, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in [*paths, "补丁说明.txt", "PATCH_MANIFEST.json", "SHA256SUMS.txt"]:
            archive.write(stage / path, path)
    print(DISPATCH / name)


if __name__ == "__main__":
    main()
