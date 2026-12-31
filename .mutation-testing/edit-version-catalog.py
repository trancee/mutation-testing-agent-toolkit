#!/usr/bin/env python3
"""Render bootstrap edits to a Gradle version catalog read from stdin.

Edits are textual: existing lines, comments and order are kept, and new entries
are appended to the end of their section. Exit status 2 reports a catalog the
installer cannot reconcile; the message names the entry to fix by hand.

Commands:
  ensure-plugin ALIAS ID VERSION_KEY VERSION
      print the catalog with a plugin entry for ID at VERSION. An existing ID
      entry is reused when it resolves to VERSION; otherwise ALIAS is added with
      version.ref = VERSION_KEY, adding VERSION_KEY to [versions] if missing.
  ensure-library ALIAS GROUP:NAME VERSION_KEY VERSION
      the same for a library entry.
  accessor plugin ID | accessor library GROUP:NAME
      print the type-safe accessor (libs.plugins.x or libs.x) of the entry.
"""

from dataclasses import dataclass
import re
import sys

SECTION = re.compile(r"^\s*\[\s*([A-Za-z0-9_.-]+)\s*\]\s*(?:#.*)?$")
KEY = re.compile(r'^\s*(?:"([^"]+)"|([A-Za-z0-9_-]+))\s*=\s*(.*)$')
FIELD = re.compile(r'(?<![\w.])(id|module|group|name|version\.ref|version)\s*=\s*"([^"]*)"')
ALIAS = re.compile(r"^[a-z][A-Za-z0-9]*(?:[-_][A-Za-z0-9]+)*$")


class Unsupported(Exception):
    pass


@dataclass
class Entry:
    alias: str
    value: str
    end_line: int


@dataclass
class Section:
    header_line: int
    entries: list[Entry]


def brace_depth(text: str) -> int:
    depth = 0
    in_string = False
    index = 0
    while index < len(text):
        character = text[index]
        if in_string:
            if character == "\\":
                index += 1
            elif character == '"':
                in_string = False
        elif character == '"':
            in_string = True
        elif character == "#":
            break
        elif character == "{":
            depth += 1
        elif character == "}":
            depth -= 1
        index += 1
    return depth


def parse(lines: list[str]) -> dict[str, Section]:
    sections: dict[str, Section] = {}
    current: Section | None = None
    index = 0
    while index < len(lines):
        line = lines[index]
        header = SECTION.match(line)
        if header:
            current = sections.setdefault(header.group(1), Section(index, []))
            index += 1
            continue
        match = KEY.match(line)
        if current is None or not match:
            index += 1
            continue
        value = match.group(3)
        depth = brace_depth(value)
        while depth > 0 and index + 1 < len(lines):
            index += 1
            value += "\n" + lines[index]
            depth += brace_depth(lines[index])
        current.entries.append(Entry(match.group(1) or match.group(2), value, index))
        index += 1
    return sections


def fields(value: str) -> dict[str, str]:
    stripped = value.strip()
    if stripped.startswith('"'):
        string = re.match(r'"([^"]*)"', stripped)
        return {"notation": string.group(1)} if string else {}
    return {name: content for name, content in FIELD.findall(value)}


def version_value(sections: dict[str, Section], key: str) -> str | None:
    for entry in sections.get("versions", Section(0, [])).entries:
        if entry.alias == key:
            value = fields(entry.value)
            return value.get("notation")
    return None


def find(sections: dict[str, Section], kind: str, coordinate: str) -> tuple[Entry, str | None] | None:
    section = "plugins" if kind == "plugin" else "libraries"
    for entry in sections.get(section, Section(0, [])).entries:
        value = fields(entry.value)
        version = None
        if "notation" in value:
            parts = value["notation"].split(":")
            if kind == "plugin":
                identity, version = parts[0], (parts[1] if len(parts) > 1 else None)
            else:
                identity, version = ":".join(parts[:2]), (parts[2] if len(parts) > 2 else None)
        else:
            if kind == "plugin":
                identity = value.get("id")
            else:
                identity = value.get("module") or (
                    f'{value["group"]}:{value["name"]}' if "group" in value and "name" in value else None)
            if "version.ref" in value:
                version = version_value(sections, value["version.ref"])
            else:
                version = value.get("version")
        if identity == coordinate:
            return entry, version
    return None


def insert_entry(lines: list[str], sections: dict[str, Section], section: str, line: str) -> list[str]:
    if section in sections:
        existing = sections[section]
        position = (existing.entries[-1].end_line if existing.entries else existing.header_line) + 1
        return lines[:position] + [line] + lines[position:]
    prefix = list(lines)
    if prefix and prefix[-1].strip():
        prefix.append("")
    return prefix + [f"[{section}]", line]


def ensure(text: str, kind: str, alias: str, coordinate: str, version_key: str, version: str) -> str:
    if not ALIAS.match(alias) or not ALIAS.match(version_key):
        raise Unsupported(f"invalid catalog alias '{alias}' or version key '{version_key}'")
    trailing_newline = text.endswith("\n") or not text
    lines = text.splitlines()
    sections = parse(lines)
    section = "plugins" if kind == "plugin" else "libraries"
    found = find(sections, kind, coordinate)
    if found:
        entry, existing_version = found
        if existing_version != version:
            shown = existing_version or "no resolvable version"
            raise Unsupported(
                f"catalog {kind} '{entry.alias}' for {coordinate} has {shown}; set it to {version} or use manual setup")
        return text
    if any(entry.alias == alias for entry in sections.get(section, Section(0, [])).entries):
        raise Unsupported(f"catalog {kind} alias '{alias}' already names another {kind}; use manual setup")
    known_version = version_value(sections, version_key)
    if any(entry.alias == version_key for entry in sections.get("versions", Section(0, [])).entries):
        if known_version != version:
            raise Unsupported(
                f"catalog version '{version_key}' is {known_version or 'not a plain string'}; expected {version}")
    else:
        lines = insert_entry(lines, sections, "versions", f'{version_key} = "{version}"')
        sections = parse(lines)
    key = "id" if kind == "plugin" else "module"
    lines = insert_entry(lines, sections, section, f'{alias} = {{ {key} = "{coordinate}", version.ref = "{version_key}" }}')
    return "\n".join(lines) + ("\n" if trailing_newline else "")


def accessor(text: str, kind: str, coordinate: str) -> str:
    found = find(parse(text.splitlines()), kind, coordinate)
    if not found:
        raise Unsupported(f"no catalog {kind} entry for {coordinate}")
    path = re.sub(r"[-_.]", ".", found[0].alias)
    return f"libs.plugins.{path}" if kind == "plugin" else f"libs.{path}"


def main(argv: list[str]) -> int:
    text = sys.stdin.read()
    try:
        if len(argv) == 5 and argv[0] in {"ensure-plugin", "ensure-library"}:
            kind = argv[0].removeprefix("ensure-")
            sys.stdout.write(ensure(text, kind, *argv[1:]))
        elif len(argv) == 3 and argv[0] == "accessor" and argv[1] in {"plugin", "library"}:
            print(accessor(text, argv[1], argv[2]))
        else:
            print(__doc__, file=sys.stderr)
            return 64
    except Unsupported as error:
        print(f"Unsupported version catalog: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
