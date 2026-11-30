"""Build a verified local Steam v1.009 executable from the final CSVs and textures."""

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import struct
import subprocess

from PIL import Image
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

from stage_text import stage
from workflow_resource_occurrences import column


ORIGINAL_HASH = "2f5e7e3ec06e1e3eca3623e75df65de342dc39e21b886b59ba5d455bc752c9f6"
CHAT_TRIGGERS = (
    "Thanks. What do you think?",
    "Let's get started then. Boot it up, and send me the LFS ID from the field kit's files.",
    "make it quick sarah, they caught the trace",
    "How's it looking, Axel? Did you get the ID from the config?",
    "I got root access. New pass is",
)


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def replace_once(text, original, replacement):
    if text.count(original) != 1:
        raise ValueError(f"Expected exactly one {original!r}")
    return text.replace(original, replacement, 1)


def write_logic(project, recovered, staged):
    scripts = staged / "scripts"
    menu = staged / "scenes/menu.tscn"
    text = menu.read_text("utf-8")
    text = text.replace("ui_opacity_inactive = 0.65\n", "ui_opacity_inactive = 0.82\n")
    text = replace_once(text, "ui_opacity_inactive = 0.35\n", "ui_opacity_inactive = 0.55\n")
    menu.write_text(text, "utf-8", newline="\n")

    save_manager = recovered / "scripts/SaveStateManager.gd"
    text = save_manager.read_text("utf-8")
    for setting in ("ui_opacity_inactive", "ui.modulate.a"):
        text = replace_once(text, f"bc_continue.{setting} = 0.35\n", f"bc_continue.{setting} = 0.55\n")
        text = replace_once(text, f"bc_continue.{setting} = 0.65\n", f"bc_continue.{setting} = 0.82\n")
    (scripts / save_manager.name).write_text(text, "utf-8", newline="\n")

    chat = scripts / "Chat.gd"
    text = chat.read_text("utf-8")
    originals = column(project / "s-p-l-i-t_text.csv")
    translations = column(project / "s-p-l-i-t_text_translated.csv")
    for trigger in CHAT_TRIGGERS:
        [(source, target)] = [(s, t) for s, t in zip(originals, translations) if trigger in s]
        original_condition = ('message == ' + json.dumps(trigger) if trigger.startswith("Let's")
                              else json.dumps(trigger) + ' in message')
        clean_target = target.replace("£", " ").replace(";;;", ":")
        if any(marker in clean_target for marker in ("(insert_id_here)", "(insert_ref_number)")):
            raise ValueError(f"Story trigger unexpectedly depends on a runtime value: {source}")
        translated_condition = 'message == ' + json.dumps(clean_target, ensure_ascii=False)
        text = replace_once(text, original_condition, f"({original_condition} or {translated_condition})")
    chat.write_text(text, "utf-8", newline="\n")

    splitter = recovered / "scripts/LabelSplitter.gd"
    text = splitter.read_text("utf-8")
    text = replace_once(text, 'var full_text = ""', 'var full_text = ""\nvar translated_hint: Label3D')
    text = replace_once(text, "\tSetup()\n", """\tSetup()
\tif parent.has_meta("zh_cn"):
\t\ttranslated_hint = Label3D.new()
\t\ttranslated_hint.text = str(parent.get_meta("zh_cn"))
\t\ttranslated_hint.font = GV.localization_font
\t\ttranslated_hint.font_size = maxi(12, int(parent.font_size * 0.72))
\t\ttranslated_hint.pixel_size = parent.pixel_size
\t\ttranslated_hint.modulate = parent.modulate
\t\ttranslated_hint.outline_size = parent.outline_size
\t\ttranslated_hint.outline_modulate = parent.outline_modulate
\t\ttranslated_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
\t\ttranslated_hint.position.y = -parent.font_size * parent.pixel_size
\t\ttranslated_hint.hide()
\t\tparent.call_deferred("add_child", translated_hint)
""")
    text = replace_once(text, "func Enable():\n", """func Enable():
\tif is_instance_valid(translated_hint):
\t\ttranslated_hint.show()
""")
    for method in ("Disable", "OnFinish"):
        prefix = f"func {method}():\n"
        text = replace_once(text, prefix, prefix + "\tif is_instance_valid(translated_hint):\n\t\ttranslated_hint.hide()\n")
    (scripts / splitter.name).write_text(text, "utf-8", newline="\n")

    global_script = recovered / "scripts/GlobalVariables.gd"
    fonts = sorted(
        "res://" + p.relative_to(recovered).as_posix()
        for p in (recovered / "fonts").iterdir()
        if p.suffix.casefold() in {".ttf", ".otf"}
    )
    text = global_script.read_text("utf-8")
    code = """
var localization_font: FontFile
var localization_original_fonts: Array[Font] = []

func _enter_tree() -> void:
\tlocalization_font = FontFile.new()
\tif localization_font.load_dynamic_font("res://localization/zh-sc.ttf") != OK:
\t\tpush_error("Cannot load the Simplified Chinese font")
\t\treturn
\tlocalization_font.oversampling = 2.0
\tfor path in FONT_RESOURCE_PATHS:
\t\tvar original_font := load(path) as Font
\t\tif original_font != null:
\t\t\tvar fallback_fonts := original_font.fallbacks.duplicate()
\t\t\tfallback_fonts.push_front(localization_font)
\t\t\toriginal_font.fallbacks = fallback_fonts
\t\t\tlocalization_original_fonts.append(original_font)

""".replace("FONT_RESOURCE_PATHS", json.dumps(fonts))
    text = replace_once(text, "func _ready()", code + "func _ready()")
    (scripts / global_script.name).write_text(text, "utf-8", newline="\n")


def stage_textures(recovered, image_patch, output, files):
    manifest = json.loads((image_patch / "IMAGE_PATCH_MANIFEST.json").read_text("utf-8"))
    if manifest["status"] != "ready_for_engine_adapter" or manifest["mode"] != "texture":
        raise ValueError("Expected validated Godot texture candidates")
    for entry in manifest["files"]:
        png = image_patch / entry["path"]
        if sha(png) != entry["sha256"]:
            raise ValueError(f"Changed texture candidate: {png}")
        with Image.open(png) as decoded:
            image = decoded.convert("RGBA")
        for source in entry["sources"]:
            imported_paths = source["provenance"]["imported_paths"]
            if not imported_paths or image.size != (source["width"], source["height"]):
                raise ValueError(f"Invalid Godot texture provenance: {source['path']}")
            for destination in imported_paths:
                if not re.fullmatch(r"res://\.godot/imported/[^/]+\.ctex", destination):
                    raise ValueError(f"Invalid imported path: {destination}")
                relative = destination.removeprefix("res://")
                ctex = recovered / relative
                with ctex.open("rb") as original:
                    header = original.read(36)
                    original_image = original.read(16)
                if header[:8] != b"GST2\x01\x00\x00\x00":
                    raise ValueError(f"Unexpected original compressed texture: {ctex}")
                _, width, height, mip_count, _ = struct.unpack("<IHHII", original_image)
                if (width, height) != image.size:
                    raise ValueError(f"Imported texture dimensions changed: {ctex}")
                path = output / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as file:
                    file.write(header)
                    file.write(struct.pack("<IHHII", 1, width, height, mip_count, 5))
                    mip = image
                    for index in range(mip_count + 1):
                        if index:
                            mip = mip.resize((max(1, mip.width // 2), max(1, mip.height // 2)), Image.Resampling.BOX)
                        data = BytesIO()
                        mip.save(data, "PNG")
                        # The Godot 4.4 texture decoder expects its own prefix per mip.
                        file.write(struct.pack("<I", data.tell() + 4))
                        file.write(b"PNG ")
                        file.write(data.getbuffer())
                files[destination] = path


def build(project, source, tool, font, image_patch, output):
    if sha(source) != ORIGINAL_HASH:
        raise ValueError("Steam executable differs from supported v1.009 original")
    if output.exists():
        raise FileExistsError(output)
    recovered = project / "Analysis/recovered"
    staged = output / "staged"
    translated = project / "s-p-l-i-t_text_translated.csv"
    validation = json.loads((project / "TranslateFiles/reports/final_validation.json").read_text("utf-8"))
    if validation["status"] != "passed" or validation["translation_sha256"] != sha(translated):
        raise ValueError("Formal translated CSV does not match its validation")
    stage(project, recovered, translated, staged)
    write_logic(project, recovered, staged)

    chinese_font = output / "zh-sc.ttf"
    # Pin the actual glyph outlines so small fallback text uses the intended weight.
    with TTFont(font, recalcTimestamp=False) as variable_font:
        with instantiateVariableFont(variable_font, {"wght": 650}, static=True) as readable_font:
            readable_font.save(chinese_font)
    replacements = {"res://localization/zh-sc.ttf": chinese_font}
    scenes = sorted(staged.rglob("*.tscn"))
    for path in scenes:
        relative = path.relative_to(staged)
        localized = (relative.parent / (relative.stem + ".zh-cn.tscn")).as_posix()
        remap = path.with_suffix(".tscn.remap")
        remap.write_text(f'[remap]\npath="res://{localized}"\n', "utf-8", newline="\n")
        replacements[f"res://{localized}"] = path
        replacements[f"res://{relative.as_posix()}.remap"] = remap
    scripts = sorted((staged / "scripts").glob("*.gd"))
    with (output / "gdre-build.log").open("w", encoding="utf-8") as log:
        subprocess.run([str(tool), "--headless", "--bytecode=77af6ca", f"--output={staged / 'scripts'}",
                        *[f"--compile={p}" for p in scripts]],
                       cwd=output, stdout=log, stderr=subprocess.STDOUT, check=True)
        for script in scripts:
            compiled = script.with_suffix(".gdc")
            if compiled.read_bytes()[:4] != b"GDSC":
                raise ValueError(f"Invalid compiled script: {compiled}")
            replacements[f"res://scripts/{compiled.name}"] = compiled
        stage_textures(recovered, image_patch, output / "textures", replacements)
        result = output / "split.exe"
        subprocess.run([str(tool), "--headless", f"--pck-patch={source}", f"--embed={source}",
                        f"--output={result}", *[f"--patch-file={p}={key}" for key, p in replacements.items()]],
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    with result.open("rb") as exe:
        if exe.read(2) != b"MZ":
            raise ValueError("Godot output is not a Windows executable")
        exe.seek(-4, 2)
        if exe.read(4) != b"GDPC":
            raise ValueError("Embedded Godot pack footer missing")
    summary = {"original_sha256": ORIGINAL_HASH, "patched_sha256": sha(result),
               "scene_count": len(scenes), "script_count": len(scripts),
               "resources": sorted(replacements)}
    (output / "build_manifest.json").write_text(json.dumps(summary, indent=2) + "\n", "utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("source", "tool", "font", "image_patch", "output"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    print(json.dumps(build(Path(__file__).resolve().parent, **{k: v.resolve() for k, v in vars(args).items()}),
                     ensure_ascii=False, indent=2))
