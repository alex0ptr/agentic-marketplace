# hunk session

[hunk](https://hunk.dev) is a terminal diff viewer for agent-assisted review. The skill opens it in a new iTerm2 tab/window with the files in reading order, then posts its annotations as **live comments**, so the reviewer can reply to them and delete recommendations they reject. Verified against hunk 0.25.0.

Do not put annotations into the `--agent-context` sidecar: sidecar notes are read-only, the reviewer can neither reply to nor delete them. The sidecar only sets the file order.

## Script

`scripts/hunk-session.sh` (relative to this skill's directory):

```bash
scripts/hunk-session.sh check                       # exit 3 if missing; lists brew/mise
scripts/hunk-session.sh install brew|mise           # only after the user chose
scripts/hunk-session.sh command --repo <dir> --notes <file> -- <hunk args>   # dry run
scripts/hunk-session.sh open    --repo <dir> --notes <file> -- <hunk args>
```

`open` types the command into a login shell in iTerm2 (new tab if already inside iTerm2, otherwise a new window; fallback Terminal.app), then waits up to 15s until `hunk session get --repo <dir>` succeeds. Exit 4 means no supported terminal (not macOS, or a cloud session): show the printed command to the user instead and post the comments once the user has started it. Exit 5 means the session did not register; the sandbox may block loopback, so retry `hunk session get` with sandbox escalation before giving up.

The script always adds `--agent-notes` (agent comments visible at start; they are hidden by default) and, for `diff`/`show`, `--watch` (reloads on code changes).

## Target to hunk arguments

| Target | hunk args |
|---|---|
| Working tree (incl. untracked) | `diff` |
| Staged only | `diff --staged` |
| Branch vs base | `diff <base>...<head>` |
| Single commit | `show <sha>` |
| Commit range | `diff <from> <to>` |
| PR, checked out locally (HEAD is the PR head) | `diff <base>...HEAD` |
| PR, not checked out | `gh pr <n>` (or `gh pr <url>`); never check it out for this |
| Remote branch comparison | `gh compare <base>...<head> --repo <owner/repo>` |

`hunk gh` needs `GH_TOKEN` or `GITHUB_TOKEN` for private repos. For `gh` targets the script prefixes the command with an `export GH_TOKEN=...` that the opened shell resolves from `GH_TOKEN`, `GITHUB_TOKEN` or `gh auth token`, so no token is written into the command, a file or the report.

## File order sidecar

`scripts/render-report.py render` writes `<report-basename>.order.json` from the reading order (then the key files); pass it with `--notes`. **Files appear in hunk in sidecar order, before all other files.** It holds paths only, no `summary`, no `annotations`:

```json
{
  "version": 1,
  "files": [
    { "path": "src/sync/service.go" },
    { "path": "src/sync/names.go" }
  ]
}
```

`path` is the current path (or the previous path for a rename). Validate with `python3 -m json.tool`.

## Live comments

`scripts/render-report.py render` writes the batch `<report-basename>.comments.json` from the report YAML: a `Step n/N` comment on the first file of each reading-order step, `Explain` for `tricky`, `New` for `new_functions` with `where`, `Risk` for `risk.hotspots`, and every recommendation not yet rejected. After `open` succeeded, post it in **one** call and pipe the result into `ids`, which saves the mapping `R<n> → commentId` to `<report-basename>.recommendations.json`:

```bash
hunk session comment apply --repo <dir> --stdin --focus --json < <report-basename>.comments.json \
  | uv run --script scripts/render-report.py ids <report-basename>.yaml
```

The batch format, for comments you add later by hand:

```json
{
  "comments": [
    {
      "filePath": "src/sync/service.go",
      "newLine": 42,
      "summary": "Step 1/5 · Start here: SyncPlanExecute now runs archive after store.",
      "rationale": "Order matters because ... Next: step 2 in names.go.",
      "author": "annotate-review"
    },
    {
      "filePath": "src/sync/service.go",
      "newLine": 77,
      "summary": "R3 · must · Error from restore is logged and returned twice.",
      "rationale": "Problem ... Suggested change ... (see report R3). Delete this comment to reject R3.",
      "author": "annotate-review"
    }
  ]
}
```

- Each comment needs `summary` plus `filePath` with exactly one of `newLine`, `oldLine` (deleted code) or `hunk`. Line numbers are 1-based. The batch is validated before anything is applied.
- `summary` is one short line, details go to `rationale`.
- `--focus` jumps to the first comment and turns agent notes on.
- The result lists a `commentId` per comment, in input order; `ids` relies on that.
- Live comments live only as long as the hunk session. If the user closes hunk before deciding, ask for the decision in the conversation instead.

### Comment kinds and prefixes

Prefixes are written in the report language; the English forms are shown here.

| Kind | Summary prefix | Where |
|---|---|---|
| Reading order | `Step n/N ·` | First relevant line of each step; rationale says what to look for and what comes next. |
| Explanation | `Explain ·` | Tricky code: non-obvious algorithms, invariants, concurrency, clever one-liners. |
| New function | `New ·` | Definition of a new function/type whose purpose is not obvious: who calls it (`path:line`), why it exists. |
| Recommendation | `R<n> · <weight> ·` | Line the recommendation is about; same number as in the report. The rationale ends with "Delete this comment to reject R<n>." (localized). |
| Risk | `Risk ·` | Lines that drive the blast radius (public API, migration, config key). |

Do not annotate every hunk. Aim for the notes a senior colleague would leave when walking someone through the change.

## Reading the reviewer's decisions

The reviewer replies to a comment or deletes it in hunk. hunk lets a reviewer delete an agent comment only while it has no replies.

```bash
uv run --script scripts/render-report.py decisions <report-basename>.yaml --repo <dir>
```

It compares `<report-basename>.recommendations.json` with `hunk session comment list --type agent` and prints the rejected and remaining recommendations, then the reviewer's replies and own notes (`--type user`) with their `noteId`.

- **Deleted recommendation = rejected.** A recommendation whose `commentId` from `<report-basename>.recommendations.json` is missing from the agent list was rejected.
- **Recommendation still present = not rejected.** Replies on it are the reviewer's input (a change to the suggestion, a question); read them before applying.
- Deleted step, explanation or risk comments mean nothing; ignore them.
- The reviewer's own notes on other lines are review comments for you: answer them in the conversation and with a reply (`hunk session comment add --repo <dir> --reply-to <noteId> --summary ...`).

## Updating comments later

- New or changed explanations: add live comments with `comment apply` (works for every target, including `gh pr`).
- Answer a reviewer note with `--reply-to <noteId>`.
- Navigate with `hunk session navigate --repo <dir> --file <path> --new-line <n>`.

Agents cannot edit the user's own notes. Never run `hunk session comment clear --include-user` without asking.
