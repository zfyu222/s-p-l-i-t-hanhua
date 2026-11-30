"""Extract player-facing Godot strings while retaining their resource locations."""

import argparse
import collections
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Tools/localization"))
from workflow_resource_occurrences import export_occurrences


QUOTED = r'"(?:\\.|[^"\\])*"'
VISIBLE = re.compile(r"[A-Za-z]{2,}")
PROPERTIES = {
    "text", "tooltip_text", "placeholder_text", "initial_message", "error_message",
    "error_message_no_dir", "error_message_dir_is_file", "message_help",
    "probe_result", "probe_result_device_enabled", "connection_result", "prefix",
    "keygen_home", "keygen_controls", "keygen_docs", "nano_header", "content",
    "file_transfer_string", "file_transfer_done_string",
}
OUTPUT_VARIABLES = {
    "DeviceProbe.gd": {"msg", "error_message"},
    "DeviceProbe_Manager.gd": {"line"},
    "FileNavigator.gd": {"message"},
    "Keygen.gd": {"error_message", "begin"},
    "Keygen_Manager.gd": {
        "arg_intro", "gen_text_start", "gen_text_success", "gen_text_fail",
        "gen_text_wrong_address",
    },
    "NanoEditor.gd": {"warning_message"},
    "Notepad.gd": {"message"},
}


def decode(literal):
    return json.loads(literal.replace("\n", r"\n").replace("\t", r"\t").replace(r"\'", "'"))


def scene_strings(text):
    section = ""
    subtitle_tracks = set()
    pattern = re.compile(
        rf"^(?P<section>\[(?:node|resource|sub_resource)\b[^\n]*\])"
        rf"|^(?P<key>[\w/]+) = (?P<value>{QUOTED})"
        rf'|^tracks/(?P<track>\d+)/path = NodePath\("(?P<path>[^"\n]+)"\)'
        rf'^|^tracks/(?P<keys>\d+)/keys = \{{[^}}]*?"values": \[(?P<values>[^\]]*)\]',
        re.M | re.S,
    )
    for match in pattern.finditer(text):
        if match["section"]:
            section = match["section"]
            subtitle_tracks.clear()
        elif match["track"]:
            if match["path"].endswith((":text", ":placeholder_text")):
                subtitle_tracks.add(match["track"])
        elif match["keys"]:
            if match["keys"] in subtitle_tracks:
                for index, value in enumerate(re.finditer(QUOTED, match["values"])):
                    yield match.start("values") + value.start(), f'{section}/track-{match["keys"]}/{index}', decode(value.group())
        elif match["key"] in PROPERTIES:
            source = decode(match["value"])
            if 'name="bootup console"' in section:
                continue  # Login.gd uses the literal log output as a timing marker.
            if ("KCOM_Schematic_09&asc" in section or "RefSheet_AUI_2068&cve" in section):
                yield match.start("value"), f'{section}/{match["key"]}/heading', source.partition("\n")[0]
                continue
            yield match.start("value"), f'{section}/{match["key"]}', source


def script_strings(path, text):
    if path.name == "Chat_Content.gd":
        for match in re.finditer(rf"^var (?P<key>dia_\w+) = (?P<value>{QUOTED})", text, re.M):
            for index, line in enumerate(decode(match["value"]).split("\n")[1:], 1):
                speaker, separator, message = line.partition(": ")
                if not separator or speaker in {"___WAIT___", "___EVENT___", "___FILETRANSFER___"}:
                    continue
                yield match.start("value"), f'{match["key"]}/{index}/{speaker}', message
        return
    variables = OUTPUT_VARIABLES.get(path.name, set())
    for match in re.finditer(rf"{QUOTED}|#[^\n]*", text):
        if match.group().startswith("#"):
            continue
        line_start = text.rfind("\n", 0, match.start()) + 1
        prefix = text[line_start:match.start()]
        sink = re.search(
            r"(?:\bPrintMessage\(|\bShowSubtitle\([^,]*,|\.text\s*\+?=)[^\n]*$", prefix
        )
        assignment = re.match(r"\s*(?:var )?(\w+)\s*(?:\+=|=)(?!=)", prefix)
        if sink or (assignment and assignment[1] in variables):
            source = decode(match.group())
            if source in {"Player", "@_Sarah\n@_Player", "@_Player", "desktop-k7kr1n/admin"}:
                continue
            if path.name == "Chat.gd" and ".replace(" in prefix:
                continue
            yield match.start(), "display", source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recovered", type=Path)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    context_file = args.csv.with_suffix(".context.json")
    if context_file.exists():
        raise FileExistsError(context_file)

    rows = []
    context = {}
    counts = collections.Counter()
    for file in sorted(args.recovered.rglob("*")):
        relative = file.relative_to(args.recovered)
        if relative.parts[0] not in {"scenes", "instances", "scripts"}:
            continue
        if file.suffix not in {".tscn", ".gd"}:
            continue
        content = file.read_text("utf-8")
        strings = scene_strings(content) if file.suffix == ".tscn" else script_strings(file, content)
        for offset, field, source in strings:
            if not VISIBLE.search(source):
                continue
            line = content.count("\n", 0, offset) + 1
            column = offset - content.rfind("\n", 0, offset)
            resource = f"res://{relative.as_posix()}:{line}:{column}#{field}"
            rows.append({"resource": resource, "source": source})
            context[str(len(rows))] = {"resource": resource, "group": relative.stem}
            if file.name == "Chat_Content.gd":
                context[str(len(rows))]["speaker"] = field.rsplit("/", 1)[-1]
            counts[relative.as_posix()] += 1
    total = export_occurrences(rows, args.csv, args.csv.with_suffix(".mapping.json"))
    context_file.write_text(json.dumps(context, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(json.dumps({"count": total, "resources": counts}, indent=2))


if __name__ == "__main__":
    main()
