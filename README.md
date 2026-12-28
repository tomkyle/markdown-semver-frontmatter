# markdown-semver-frontmatter

An [agent skill](https://agentskills.io) that checks and bumps an existing semantic version (`MAJOR.MINOR.PATCH`) in the YAML frontmatter of Markdown files — without ever introducing one.

- `version` must already exist at the top level of the frontmatter; files without it are left untouched, and a `skipped` report always means nothing was written.
- Only the `version` value changes; formatting, line endings, permission bits, and all other content are preserved byte-exactly. Read-only files and symlinks are refused rather than overwritten.
- Bumping requires an explicit level (`patch` / `minor` / `major`); the skill never guesses a classification. Every bump requires `--expect` with the previously read version.

## Install

```bash
npx skills add tomkyle/markdown-semver-frontmatter@v1.1.0
```

Should work with any modern [agent environment](https://github.com/vercel-labs/skills/blob/main/docs/agents.md). Version changes use the bundled Python script and need Python 3 and shell access; only if the script cannot be run at all may the skill fall back to a manual, byte-preserving edit under the documented exception rules. Script errors (exit code 2) are never bypassed.

## Helper script

Whenever the script can be run, version changes must go through `scripts/semver_frontmatter.py`. A `skipped` result is not an error and never triggers a fallback; neither does exit code 2 (read-only file, symlink, invalid version, expectation conflict, or write error).

```bash
python3 scripts/semver_frontmatter.py check dokument.md
python3 scripts/semver_frontmatter.py bump dokument.md --level minor --expect 0.3.1
python3 scripts/semver_frontmatter.py bump dokument.md --level patch --expect 0.3.1 --dry-run
```

### Commands

- `check` is read-only
- `bump` needs a deliberately chosen `--level` (`patch` / `minor` / `major`)
- `--expect` checks the expected previous version before writing; a mismatch fails with exit code 2. The skill protocol requires `--expect` on every bump.
- `--dry-run` simulates the bump and never writes; `would_change` reports the simulation, `version_changed` stays false
- There is deliberately no initialization command

### Skipped and Error Handling

Files without a `version` key or frontmatter are reported as `skipped` and never modified. A `skipped` result means the file was not changed. Permission bits are preserved. Read-only files and symlinks are refused. Writes replace the file atomically via a temporary file in the same directory.

- Exit code 0 covers success and skipped files
- Exit code 2 reports an error on stderr and leaves the file unchanged

### Manual Fallback

Manual fallback is allowed only when the script cannot be started at all, must follow the same form, byte-preservation, and classification rules, and must be reported as a manual change after re-reading the file.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
