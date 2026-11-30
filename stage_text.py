"""Stage occurrence-bound Godot scene and script translations for repacking."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import sys

from extract_text import QUOTED, decode, scene_strings, script_strings

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Tools/localization"))
from workflow_resource_occurrences import project_resolutions


def literal_edits(path, original, relative, resolver):
    by_offset = defaultdict(list)
    is_script = path.suffix == ".gd"
    strings = script_strings(path, original) if is_script else scene_strings(original)
    for offset, field, source in strings:
        if not re.search(r"[A-Za-z]{2,}", source):
            continue
        line = original.count("\n", 0, offset) + 1
        column = offset - original.rfind("\n", 0, offset)
        resource = f"res://{relative.as_posix()}:{line}:{column}#{field}"
        target = resolver.resolve(resource, source)
        by_offset[offset].append((field, source, target))
    for offset, changes in by_offset.items():
        token = re.match(QUOTED, original[offset:])
        if token is None:
            raise ValueError(f"Expected a Godot string at {path}:{offset}")
        decoded = decode(token.group())
        if path.name == "Chat_Content.gd":
            lines = decoded.split("\n")
            for field, source, target in changes:
                _, index, speaker = field.split("/")
                index = int(index)
                prefix = f"{speaker}: "
                if lines[index] != prefix + source or "\n" in target or "\r" in target:
                    raise ValueError(f"Invalid chat line {field}")
                lines[index] = prefix + target
            replacement = "\n".join(lines)
        else:
            [(field, source, target)] = changes
            if field.endswith("/heading"):
                heading, separator, body = decoded.partition("\n")
                if source != heading or "\n" in target or "\r" in target:
                    raise ValueError(f"Invalid document heading at {path}:{offset}")
                replacement = target + separator + body
            else:
                if source != decoded:
                    raise ValueError(f"Unexpected literal at {path}:{offset}")
                if 'parent="thought parent/' in field and 'type="Label3D"' in field:
                    # LabelSplitter obtains the keyboard sequence from this property.
                    original_literal = token.group()
                    replacement = original_literal + "\nmetadata/zh_cn = " + json.dumps(target, ensure_ascii=False)
                    yield offset, offset + token.end(), replacement
                    continue
                replacement = target
        if replacement != decoded:
            yield offset, offset + token.end(), json.dumps(replacement, ensure_ascii=False)


def stage(project, recovered, translated, output):
    if output.exists():
        raise FileExistsError(output)
    source = project / "s-p-l-i-t_text.csv"
    resolver = project_resolutions(project, source, translated)
    staged = {}
    for path in sorted(recovered.rglob("*")):
        relative = path.relative_to(recovered)
        if relative.parts[0] not in {"scenes", "instances", "scripts"}:
            continue
        if path.suffix not in {".tscn", ".gd"}:
            continue
        original = path.read_text("utf-8")
        text = original
        for start, end, replacement in sorted(literal_edits(path, original, relative, resolver), reverse=True):
            text = text[:start] + replacement + text[end:]
        if text != original:
            staged[relative] = text
    resolver.finish()
    output.mkdir(parents=True)
    for relative, text in staged.items():
        path = output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, "utf-8", newline="\n")
    return list(str(relative) for relative in staged)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recovered", type=Path)
    parser.add_argument("translated", type=Path)
    parser.add_argument("output", type=Path)
    arguments = parser.parse_args()
    print(json.dumps(stage(Path(__file__).resolve().parent, arguments.recovered,
                           arguments.translated, arguments.output), indent=2))
