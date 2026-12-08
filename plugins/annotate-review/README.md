# annotate-review

> **Experimental.** The workflow, report format and hunk integration may still change between versions.

A Claude Code skill (`/annotate-review`) that helps a human review a change. It works on the working tree, staged changes, a branch comparison, a commit, a pull request, or anything you describe ("the PR for ticket ABC-12").

It produces two views of the same review:

- **HTML report**: reading order, merge risk (blast radius, one-way/two-way door), domain changes and new concepts, before/after Mermaid diagrams (`architecture-beta` with edge labels, sequence diagrams, flowcharts), key files, new functions with their callers, tricky spots, and numbered change recommendations you accept or reject by number.
- **hunk session**: opens [hunk](https://hunk.dev) in a new iTerm2 tab or window (fallback Terminal.app) with the same annotations inline and the files in reading order. Offers to install hunk via Homebrew or mise when missing.

The skill does not run tests or edit code on its own; it applies recommendations only after you choose them.

Requirements: git, `uv` (or python3 with PyYAML) to render the report, `gh` for pull requests and pipeline status, macOS with iTerm2 or Terminal.app for the automatic hunk launch.

## Credits

The review axis briefs are adapted from the `code-review` skill in [mattpocock/skills](https://github.com/mattpocock/skills) by Matt Pocock (MIT License); see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The smell baseline follows Martin Fowler's *Refactoring*. Reports are rendered with [Mermaid](https://mermaid.js.org) loaded from a CDN; review sessions use [hunk](https://hunk.dev).
