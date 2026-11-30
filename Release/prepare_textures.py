"""Rebuild the reviewed Godot PNGs from a local GDRE recovery."""

import json
from pathlib import Path
import shutil
import subprocess
import sys

project = Path(__file__).resolve().parents[1]
tools = project.parents[1] / "Tools/image_text"
analysis = project / "Analysis"
work = analysis / "release-texture-input"
work.mkdir()
source_csv = "s-p-l-i-t_images_text.csv"
mapping_name = "s-p-l-i-t_images_text.mapping.json"
mapping = json.loads((project / mapping_name).read_text("utf-8"))
revisions = {
    entry["region_id"]: entry
    for entry in json.loads((project / "ImageText/region_revisions.json").read_text("utf-8"))
}
provenance = {}
for region in mapping["regions"]:
    for source in region["sources"]:
        provenance[source["path"]] = source["provenance"]
    revision = revisions.pop(region["region_id"], None)
    if revision:
        if region["box"] != revision["previous"]:
            raise ValueError(f"Review box changed: {region['region_id']}")
        region["box"] = revision["box"]
if revisions:
    raise ValueError("Unmapped review box revisions")
shutil.copyfile(project / source_csv, work / source_csv)
(work / mapping_name).write_text(json.dumps(mapping, ensure_ascii=False, indent=2), "utf-8")
provenance_path = work / "provenance.json"
provenance_path.write_text(json.dumps(provenance, ensure_ascii=False, indent=2), "utf-8")
inventory = work / "inventory"
subprocess.run([sys.executable, str(tools / "cli.py"), "inventory", "--input", str(analysis / "recovered"),
                "--out", str(inventory), "--provenance", str(provenance_path)], check=True)
subprocess.run([sys.executable, str(tools / "image_workflow.py"), "build", "--out", str(inventory),
                "--source", str(work / source_csv), "--translated", str(project / "s-p-l-i-t_images_text_translated.csv"),
                "--validation", str(project / "TranslateFiles/image-text/TranslateFiles/reports/final_validation.json"),
                "--font", str(project.parents[1] / "Tools/Fonts/NotoSC/NotoSansSC-variable.ttf"),
                "--destination", str(analysis / "image-patch-rebuilt"), "--mode", "texture", "--look", "matched",
                "--texture-styles", str(project / "ImageText/render_style.json")], check=True)
