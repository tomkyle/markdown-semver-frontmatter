# markdown-semver-frontmatter

An [agent skill](https://agentskills.io) that checks and bumps an existing semantic version (`MAJOR.MINOR.PATCH`) in the YAML frontmatter of Markdown files — without ever introducing one.

- `version` must already exist at the top level of the frontmatter; files without it are left untouched.
- Only the `version` value changes; formatting, line endings, and all other content are preserved byte-exactly.
- Bumping requires an explicit level (`patch` / `minor` / `major`); the skill never guesses a classification.

## Install

```bash
npx skills add <your-github-username>/markdown-semver-frontmatter
```

Works with OpenCode, Claude Code, Codex, Cursor, and [75+ other agents](https://github.com/vercel-labs/skills/blob/main/docs/agents.md).

## Helper script

```bash
python3 scripts/semver_frontmatter.py check dokument.md
python3 scripts/semver_frontmatter.py bump dokument.md --level minor --expect 0.3.1
python3 scripts/semver_frontmatter.py bump dokument.md --level patch --dry-run
```

`check` is read-only; `bump` needs a deliberately chosen level. Files without a `version` key or frontmatter are reported as `skipped` and never modified.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
