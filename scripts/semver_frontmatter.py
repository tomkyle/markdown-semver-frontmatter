#!/usr/bin/env python3
"""Check or bump an existing SemVer in Markdown YAML frontmatter, without adding one.

Only an existing top-level 'version' value may change. Each command prints a
JSON report to stdout. Exit code 0 covers success and skipped files, exit code 2
covers errors reported on stderr; the file is never modified on error. A skipped
result means the file was not changed. Permission bits are preserved, read-only
files and symlinks are refused, and writes replace the file atomically. Python
standard library only. There is deliberately no initialization command.
"""

import argparse
import codecs
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path

VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z")
# A real YAML mapping key requires whitespace (or end of line) after the colon;
# 'version:1.0.0' is a plain scalar in YAML, not a mapping, so it is not a field.
KEY = re.compile(r"^version[ \t]*:(?=[ \t]|\Z)")
# An inline comment must be preceded by whitespace; '0.3.1#next' is a single
# scalar in YAML and therefore not an accepted simple scalar value.
FIELD = re.compile(
    r"^(?P<prefix>version[ \t]*:[ \t]*)(?P<quote>['\"]?)"
    r"(?P<value>[^'\"#\r\n\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029]*?)"
    r"(?P=quote)(?P<suffix>(?:[ \t]+#.*|[ \t]*))$"
)


class VersionError(Exception):
    """Raised when a version operation must not proceed; the file is left unchanged."""


def report(**kwargs):
    print(json.dumps(kwargs, ensure_ascii=False, sort_keys=True))


def parse_field(line):
    """Match one frontmatter field line in the supported simple YAML scalar form.

    Returns the full regex match and the stripped scalar value; raises
    VersionError for anything but a plain or single- or double-quoted scalar.
    """
    match = FIELD.fullmatch(line.rstrip("\r\n"))
    if match is None:
        raise VersionError("Frontmatter field has no supported simple YAML scalar form")
    return match, match.group("value").strip()


def load(path):
    """Read a Markdown file and locate its existing frontmatter version.

    Returns a dict with the file lines, BOM flag, version line index, match and
    version value. Returns {'skipped': <reason>, 'path': path} instead for
    non-Markdown files and for files without frontmatter or without a version
    field, with reason being one of 'not_markdown', 'no_frontmatter',
    'no_version'.

    Raises VersionError for unreadable files, a missing closing frontmatter
    delimiter, duplicate version fields and invalid or unsupported values.
    """
    if path.suffix.lower() not in (".md", ".markdown"):
        return {"skipped": "not_markdown", "path": path}
    try:
        raw = path.read_bytes()
        text = raw.decode("utf-8-sig")
    except FileNotFoundError as exc:
        raise VersionError(f"File not found: {path}") from exc
    except IsADirectoryError as exc:
        raise VersionError(f"Not a file: {path}") from exc
    except (OSError, UnicodeError) as exc:
        raise VersionError(f"File is not readable as UTF-8: {exc}") from exc
    bom = raw.startswith(codecs.BOM_UTF8)
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\r\n") != "---":
        return {"skipped": "no_frontmatter", "path": path}
    closing = next((i for i in range(1, len(lines)) if lines[i].rstrip("\r\n") == "---"), None)
    if closing is None:
        raise VersionError("Closing YAML frontmatter delimiter is missing")
    matches = [i for i in range(1, closing) if KEY.match(lines[i].rstrip("\r\n"))]
    if len(matches) > 1:
        raise VersionError("Duplicate field: version")
    if not matches:
        return {"skipped": "no_version", "path": path}
    index = matches[0]
    match, version = parse_field(lines[index])
    if VERSION.fullmatch(version) is None:
        raise VersionError(f"Invalid version: {version!r}; expected MAJOR.MINOR.PATCH")
    return {"path": path, "lines": lines, "bom": bom, "index": index,
            "match": match, "version": version}


def bump(version, level):
    """Return the next version for the given bump level."""
    major, minor, patch = map(int, version.split("."))
    if level == "major":
        return f"{major + 1}.0.0"
    if level == "minor":
        return f"{major}.{minor + 1}.0"
    if level == "patch":
        return f"{major}.{minor}.{patch + 1}"
    raise VersionError(f"Unknown level: {level}")


def fsync_directory(path):
    """Best-effort fsync of the target directory after an atomic replace."""
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def write_version(doc, new_version):
    """Replace only the version value in the parsed lines and write the file back.

    Prefix, quotes, inline comment and line ending of the version line are
    preserved, as is every other byte, including a leading UTF-8 BOM and lone
    carriage returns. The file is replaced atomically via a temporary file in
    the same directory. A read-only file or symlink is never overwritten, and
    the original permission bits are carried over to the replacement file.
    """
    path = doc["path"]
    if path.is_symlink():
        raise VersionError(f"Refusing to modify symlink: {path}")
    index = doc["index"]
    match = doc["match"]
    old_line = doc["lines"][index]
    try:
        mode = stat.S_IMODE(os.stat(path).st_mode)
    except OSError as exc:
        raise VersionError(f"Cannot stat file: {exc}") from exc
    if not mode & stat.S_IWUSR:
        raise VersionError(f"File is read-only, refusing to overwrite: {path}")
    eol = ("\r\n" if old_line.endswith("\r\n") else "\n" if old_line.endswith("\n")
           else "\r" if old_line.endswith("\r") else "")
    quote = match.group("quote")
    lines = list(doc["lines"])
    lines[index] = f"{match.group('prefix')}{quote}{new_version}{quote}{match.group('suffix')}{eol}"
    payload = "".join(lines).encode("utf-8")
    if doc["bom"]:
        payload = codecs.BOM_UTF8 + payload
    tmp = None
    try:
        fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
        tmp = Path(tmp_name)
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
        tmp = None
        fsync_directory(path.parent)
    except OSError as exc:
        raise VersionError(f"Cannot write file: {exc}") from exc
    finally:
        if tmp is not None:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass


def main(argv=None):
    """Run the command line interface and return the process exit code.

    Returns 0 for a successful or skipped operation, 2 for an error reported
    on stderr.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("check", "bump"):
        p = sub.add_parser(command)
        p.add_argument("file", type=Path)
        if command == "bump":
            p.add_argument("--level", choices=("patch", "minor", "major"), required=True)
            p.add_argument("--expect", help="Abort if the current version differs")
            p.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        doc = load(args.file)
        if "skipped" in doc:
            report(file=str(args.file), command=args.command, result="skipped",
                   reason=doc["skipped"], old_version=None, new_version=None,
                   version_changed=False, would_change=False)
            return 0
        old = doc["version"]
        if args.command == "check":
            report(file=str(args.file), command="check", result="ok",
                   old_version=old, new_version=old, version_changed=False,
                   would_change=False)
            return 0
        if args.expect is not None and args.expect != old:
            raise VersionError(f"Version conflict: expected {args.expect}, found {old}")
        new = bump(old, args.level)
        dry_run = args.dry_run
        if not dry_run:
            write_version(doc, new)
        report(file=str(args.file), command="bump", result="ok", old_version=old,
               new_version=new, level=args.level, version_changed=not dry_run,
               would_change=True, dry_run=dry_run)
        return 0
    except VersionError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
