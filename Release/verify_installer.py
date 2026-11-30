"""Replay the player launchers against temporary copies of both supported inputs."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

project = Path(__file__).resolve().parents[1]


def sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


with tempfile.TemporaryDirectory(prefix="回放 路径 ", dir=project / "Analysis") as workspace:
    root = Path(workspace)
    shutil.copytree(project / "Dispatch/Files", root, dirs_exist_ok=True)
    folder = root / "split_Windows"
    folder.mkdir()
    executable = folder / "split.exe"
    backup = folder / "split.exe.original-v1.009.bak"
    shutil.copy2(project / "Game/split_Windows/split.exe.original-v1.009.bak", executable)
    cfg = json.loads((root / "PatchTools/config.json").read_text("utf-8"))
    results = []

    def invoke(label, launcher, output_hash, exit_code=0):
        command = subprocess.run(["cmd.exe", "/d", "/c", str(root / launcher)], cwd=root,
                                 stdin=subprocess.DEVNULL, capture_output=True, timeout=65)
        if command.returncode != exit_code or sha256(executable) != output_hash:
            raise RuntimeError(f"{label}: {command.returncode} {command.stdout.decode('utf-8', 'replace')}")
        results.append({"case": label, "exit_code": exit_code, "target_sha256": output_hash})

    install = "安装汉化.cmd"
    uninstall = "卸载汉化.cmd"
    invoke("clean_install", install, cfg["patched"])
    assert sha256(backup) == cfg["original"]
    timestamp = executable.stat().st_mtime_ns
    invoke("repeated_install", install, cfg["patched"])
    assert executable.stat().st_mtime_ns == timestamp
    invoke("uninstall", uninstall, cfg["original"])
    invoke("repeated_uninstall", uninstall, cfg["original"])
    shutil.copy2(project / "Analysis/local-build-v1.009-03/split.exe", executable)
    invoke("upgrade_known_previous", install, cfg["patched"])
    assert sha256(backup) == cfg["original"]
    invoke("uninstall_after_upgrade", uninstall, cfg["original"])
    with (root / "汉化文件/split.hdiff").open("ab") as delta:
        delta.write(b"corruption")
    invoke("reject_corrupt_delta", install, cfg["original"], 1)
    assert sha256(backup) == cfg["original"]
    (project / "Verification/release-installer.json").write_text(json.dumps(results, indent=2) + "\n", "utf-8")
    print(f"Verified {len(results)} installer cases.")
