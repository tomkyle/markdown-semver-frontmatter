#!/usr/bin/env python3
"""Check or bump an existing SemVer in Markdown YAML frontmatter, without adding one.

Only an existing top-level 'version' value may change. Python standard library only.
"""

import argparse
import codecs
import json
import re
import sys
from pathlib import Path

VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z")
KEY = re.compile(r"^version[ \t]*:")
VALUE = re.compile(
    r"^(?P<prefix>version[ \t]*:[ \t]*)(?P<quote>['\"]?)"
    r"(?P<value>(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*))"
    r"(?P=quote)(?P<suffix>[ \t]*(?:\#.*)?)$"
)


class VersionError(Exception):
    pass


def report(**kwargs):
    print(json.dumps(kwargs, ensure_ascii=False, sort_keys=True))


def inspect(path):
    try:
        data = path.read_bytes()
        text = data.decode("utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise VersionError(f"Datei nicht als UTF-8 lesbar: {exc}") from exc
    bom = data.startswith(codecs.BOM_UTF8)
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\r\n") != "---":
        return lines, bom, None, "no_frontmatter"
    end = next((i for i in range(1, len(lines)) if lines[i].rstrip("\r\n") == "---"), None)
    if end is None:
        raise VersionError("YAML-Frontmatter ist nicht mit '---' abgeschlossen")
    matches = [i for i in range(1, end) if KEY.match(lines[i].rstrip("\r\n"))]
    if len(matches) > 1:
        raise VersionError("Mehrere 'version'-Schlüssel im YAML-Frontmatter")
    if not matches:
        return lines, bom, None, "no_version"
    return lines, bom, matches[0], None


def parse_version(line):
    match = VALUE.fullmatch(line.rstrip("\r\n"))
    if not match or not VERSION.fullmatch(match.group("value")):
        raise VersionError("Ungültiger Versionswert; erwartet MAJOR.MINOR.PATCH")
    return match


def bump(version, level):
    major, minor, patch = map(int, version.split("."))
    if level == "major":
        return f"{major + 1}.0.0"
    if level == "minor":
        return f"{major}.{minor + 1}.0"
    if level == "patch":
        return f"{major}.{minor}.{patch + 1}"
    raise VersionError(f"Unbekanntes Level: {level}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("check", "bump"):
        p = sub.add_parser(command)
        p.add_argument("file", type=Path)
        if command == "bump":
            p.add_argument("--level", choices=("patch", "minor", "major"), required=True)
            p.add_argument("--expect", help="Brich ab, wenn die vorliegende Version abweicht")
            p.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    path = args.file
    if path.suffix.lower() not in (".md", ".markdown"):
        report(file=str(path), command=args.command, result="skipped", reason="not_markdown",
               old_version=None, new_version=None, version_changed=False)
        return 0
    try:
        lines, bom, index, skipped_reason = inspect(path)
        if skipped_reason:
            report(file=str(path), command=args.command, result="skipped", reason=skipped_reason,
                   old_version=None, new_version=None, version_changed=False)
            return 0
        match = parse_version(lines[index])
        old = match.group("value")
        if args.command == "check":
            report(file=str(path), command="check", result="ok", old_version=old,
                   new_version=old, version_changed=False)
            return 0
        if args.expect is not None and args.expect != old:
            raise VersionError(f"Versionskonflikt: erwartet {args.expect}, gefunden {old}")
        new = bump(old, args.level)
        line = lines[index]
        eol = "\r\n" if line.endswith("\r\n") else "\n" if line.endswith("\n") else ""
        quote = match.group("quote")
        lines[index] = f'{match.group("prefix")}{quote}{new}{quote}{match.group("suffix")}{eol}'
        if not args.dry_run:
            payload = "".join(lines).encode("utf-8")
            if bom:
                payload = codecs.BOM_UTF8 + payload
            path.write_bytes(payload)
        report(file=str(path), command="bump", result="ok", old_version=old,
               new_version=new, level=args.level, version_changed=True, dry_run=args.dry_run)
        return 0
    except VersionError as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
