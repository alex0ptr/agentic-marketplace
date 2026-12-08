# Report

You write the report **content** as YAML; `scripts/render-report.py` turns it into the HTML page and derives the hunk files from it. Never write or edit the HTML yourself. `assets/report-example.yaml` shows every field; copy its structure.

The script builds everything that is not content: headings and labels in the report language, the pills, counts, table of contents, section order, recommendation numbers (`R1…` in English, `E1…` in German), escaping, the hunk file order and the hunk comment batch.

## Content rules

- Written in the language of the conversation (`lang: en | de`). Code identifiers, paths and commit messages stay as they are.
- **Every number comes from a command run in this review** (`git diff --numstat`, `gh pr checks`, grep counts). No estimates. If something was not checked, say so under `open`.
- **Domain language first.** Use the terms from the task, GLOSSARY.md, docs and code; explain a term once in `domain.concepts`.
- Diagrams over prose for structure and flow (see `mermaid.md`).
- Leave out optional parts that do not apply; never write "not applicable".
- No emojis, no praise, no filler.

## Text fields

Text supports `` `code` ``, `**bold**` and `[text](url)`. Multi-line fields (`overview`, `problem`, `change`, `text`, `intro`) also support blank-line paragraphs, `- ` lists and fenced code blocks.

YAML rules that keep the file parsing:
- Use `|` for anything multi-line (Mermaid, code, several paragraphs).
- Put a one-line value in double quotes when it contains `: ` or ` #`, or starts with `` ` ``, `*`, `&`, `!`, `|`, `>`, `'`, `"`, `%`, `@`, `[` or `{`.
- References to code are `path`, `path:line` or `path:start-end` (new-side lines). For a recommendation on deleted code add `old: true`.

The script validates the file and prints the location of the first error; fix it and run again.

## Fields

### Header
- `repo`, `target` (e.g. `main...feat/sync`, `PR #42`, `working tree`, `staged`, `abc1234`), `date`.
- `title`: what the change is, 2 to 5 words, in domain terms ("Logbook as time tracker").
- `lede`: 1 to 2 sentences: what is possible or different after the merge, and how it is built.
- `facts`: `blast_radius`, `door`, `files`/`additions`/`deletions` (from numstat), `pipeline` (+ `pipeline_detail` with the failed job), `task` (omit if none was found), `hunk` (`open` or `not-started`). The pills are built from these.
- Optional `vscode_root: <absolute repo path>` turns code references into `vscode://` links; set it only if the user's setup suggests VS Code.

### `overview` (always)
3 to 5 sentences: what changes in domain terms, why (from the task), and the single biggest risk. The link to the recommendations with counts is added by the script.

### `risk` (always)
- `blast_radius_why`: level justification, using these criteria:
  - **high:** public API, contract or schema, data migration, authn/authz or security, shared config, infrastructure/deployment, persisted formats, or more than about 10 affected call sites
  - **medium:** internal interfaces with several callers, behaviour change in an existing flow
  - **low:** new isolated functionality, tests, docs, local refactorings
- `door_why`: two-way (a revert undoes it) or one-way (migration, published API, deleted or rewritten data, external side effects); say what makes it one-way.
- `consumers`: `changed | used_by (path:line or service) | effect`. Find callers with grep at the reviewed state.
- `contracts`, `way_back` (and whether data written in the meantime survives a rollback), `tests` (which risky change is pinned by which test, and which is not).
- `hotspots` (optional): lines that drive the blast radius; they become `Risk` comments in hunk.

### `domain` (always)
- `changes`: `behaviour | before | after` for every user- or domain-visible change.
- `concepts`: `term | meaning | where` for concepts the change introduces.

### `architecture` (if the structure changes)
`before` and `after` as `architecture-beta`, `layout: compare` (side by side) or `stacked` (diagrams wider than about 4 nodes), `text` with one or two sentences on the central idea. Only `after` for a small, purely additive change.

### `flows` (if a flow changes or is new)
Per use case: `title`, `after` (and `before` when the flow changed) as sequence diagram or flowchart, `notes` with 3 to 5 edge cases and known effects.

### `files` (always)
`key`: `path | role | change | add | del`, ordered by importance (same order as the reading order). `mechanical`: generated files, lockfiles, snapshots and pure renames (`path | kind | add | del`), shown collapsed.

### `new_functions` (if not obvious)
`name`, `where` (definition, becomes a `New` comment in hunk), `called_from` (each call site found by grep; empty means "no caller yet", worth a recommendation or open question), `why`. Only for new symbols whose purpose is not evident from name and location.

### `tricky` (if any)
`where` and `text`: non-obvious algorithms, invariants, concurrency, performance tricks, workarounds. Each becomes an `Explain` comment in hunk.

### `reading_order` (always)
The most important part for the reviewer: `intro` and 3 to 8 `steps`, each with `title`, `files` (with the line range of the relevant part), `why` (why this comes now, what you understand afterwards), `check` (concrete questions), `skip: true` for "skim or skip" steps.

Order principle: start where the behaviour enters (API, command, handler, public type), then follow the data/call flow inward, then supporting changes (config, wiring), then tests that pin the behaviour, then generated or mechanical files. Large mechanical changes get one final skip step. The script uses this order for the files in hunk and puts a `Step n/N` comment on the first file of each step.

### `recommendations` (always)
Three lists in this order: `task`, `correctness`, `standards`. `task: null` (or omitted) means no task was found; `[]` means no findings. Each item: `weight` (`must` / `should` / `could`), `kind` (`hard` / `judgement`), `title` (one line), `where`, `problem` (1 to 2 sentences, with the failing scenario for correctness findings), `change` (prose, optionally a short code block). Do not number them; the script does, continuously across the lists.

After the reviewer decided, set `status: applied` or `status: rejected` and render again.

### `open` (if any)
`blockers` (red pipeline, missing migration, unclear requirement) and `questions` (to the author, not checked, follow-up work outside the scope).

### `appendix` (if available)
`decisions` (`decision | rationale`) from the task or conversation, `text` for pipeline details. Keep short.

## Output

- Write the YAML to `${TMPDIR:-/tmp}/annotate-review/<repo>-<target-slug>.yaml` (slug: lowercase, `[a-z0-9-]`, e.g. `main-feat-sync`, `pr-42`, `working-tree`). Re-running on the same target overwrites the same files.
- Render: `uv run --script scripts/render-report.py render <yaml>` (without uv: `python3` with PyYAML). It writes `<base>.html`, `<base>.order.json` and `<base>.comments.json` next to the YAML.
- Always print the absolute path and a `file://` URL of the HTML so it is clickable in the session.
- If the Artifact tool is available (e.g. Claude Desktop), publish the HTML as a private Artifact so it opens there, and re-publish to the same artifact on later runs for the same target. Do not `open` the local file in that case.
- Only without an Artifact tool (plain Claude Code session): on macOS run `open <file>`.
