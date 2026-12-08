---
name: annotate-review
description: Review a change (working tree, staged, branch comparison, commit, PR, or anything the user describes) and produce an HTML review report with reading order, merge risk, domain changes, Mermaid diagrams and numbered change recommendations, plus a hunk terminal session with the same annotations inline.
argument-hint: "[staged | <base>...<head> | <base> | <commit> | #<pr> | <pr-url> | free text, e.g. 'the PR for ticket ABC-12']"
disable-model-invocation: true
---

# annotate-review

Help a human review a change. Understand it, explain it, find what should change, and hand the reviewer two views of the same picture: an **HTML report** and a **hunk session** in a new terminal with inline annotations.

This skill does not edit code, run tests, linters or builds, commit, or push. It reads, explains and recommends. Changes happen only after the user picks recommendations (step 9).

References (read when you reach the step that needs them):
- `references/report.md`: report YAML fields and content rules
- `references/review-axes.md`: sub-agent briefs for the three review axes
- `references/mermaid.md`: diagram choice and syntax rules
- `references/hunk.md`: hunk targets, file order sidecar, live comments, reading decisions
- `assets/report-example.yaml`: complete example of the report YAML
- `assets/report-template.html`: page shell the script renders into (do not edit per report)
- `scripts/render-report.py`: YAML to HTML, hunk file order and comment batch; recommendation ids; decisions
- `scripts/hunk-session.sh`: install check, terminal launch

Paths are relative to this skill's directory.

## 1. Resolve the target

The argument is free-form. Map it to a concrete diff:

| Argument | Target |
|---|---|
| none | Uncommitted changes exist: working tree plus staged, including untracked files. Otherwise the current branch against the default branch (merge base). Both empty or ambiguous: ask. |
| `staged` | `git diff --staged` |
| `<base>...<head>` or `<base>` | `git diff <base>...<head>` (head defaults to `HEAD`) |
| `<commit>` | `git show <commit>` |
| `#123`, PR URL | that pull request |
| free text | Find it yourself: search PRs (`gh pr list --search`, `gh pr view`), the issue tracker (`gh issue list --search`, or any tracker tool or MCP server available in the session), branches (`git branch -a --list '*<term>*'`), commit messages (`git log --all --grep`). Several PRs that belong to the same task (e.g. one ticket, many PRs): see "Several pull requests" below. Ask only if nothing or several unrelated candidates come up. |

Fail early on a bad ref or an empty diff, before spawning anything.

Determine the default branch with `gh repo view --json defaultBranchRef -q .defaultBranchRef.name` or `git symbolic-ref refs/remotes/origin/HEAD`.

**Pull requests:** read them with `gh pr view <n> --json title,body,baseRefName,headRefName,headRefOid,files,commits,url` and `gh pr diff <n>`. Never check out a PR for the review. If HEAD already is the PR head, treat it as a local branch comparison. Otherwise, to read full files and grep call sites at the PR state, fetch without touching the working tree: `git fetch origin pull/<n>/head` and use `FETCH_HEAD` with `git show FETCH_HEAD:<path>` and `git grep <term> FETCH_HEAD`.

**Several pull requests** for one task: do not review them all at once and do not pick one silently. First plan the order from metadata only (no diffs yet):

1. Collect every PR for the task, across repositories if the ticket spans several (`gh search prs <ticket-id> --json repository,number,title,state,isDraft,url`, plus links in the ticket). Include every state (open, draft, merged, closed). For each PR read `gh pr view <n> --repo <owner/repo> --json number,title,body,state,isDraft,baseRefName,headRefName,labels,additions,deletions,changedFiles,files,createdAt,reviewDecision,mergeStateStatus`.
2. Group them, e.g. by repository or component and by kind (contract/schema/API, core logic, consumers/UI, config/infra, docs, mechanical). Merged and closed PRs are review candidates too; show their state.
3. Order them: dependencies first (a stacked PR's base PR before it; contract, schema or shared library before its consumers; producer before consumer), then the PR that carries the core behaviour, then the rest, mechanical PRs last. Use references between PRs in bodies and branch names as dependency hints.
4. Show a table `# | PR | Group | Size (+A −D, files) | State | Why at this position`, say in one sentence why the first one comes first, and propose starting with it. Wait for the user to accept or pick another one.

Then run steps 2 to 9 for that one PR. In the hand-over (step 8), propose the next PR in the planned order.

**Untracked files** in working-tree reviews: list them with `git ls-files --others --exclude-standard` and read them directly. Do not stage them.

## 2. Find the task

Look for what the change is meant to achieve. The task drives the task axis and the "why" in the report.

- **Target is a PR or issue:** read its body, linked issues and tickets (`Fixes #12`, tracker IDs), and follow links to docs. Do not ask.
- **Target is a concrete diff, commit or description given by the user:** use what is there (the user's words, commit messages). Do not ask.
- **Target is the user's own work without context** (no argument, or a bare branch): search in this order: conversation context, branch name, commit messages with ticket IDs, a PR for the branch (`gh pr view --json body`), the issue tracker. If nothing is found, **ask the user** for the task; if they have none, continue without.

Without a task, the task axis is skipped and the report says "no task found".

## 3. Gather the facts

Collect, and keep the command output for the report's numbers:

- `git diff --numstat` and `--stat` for the target; commit list (`git log --oneline <base>..<head>`).
- Classify files: source, tests, config, docs, generated (header comments like "Code generated", `*.gen.*`, `generated/`), lockfiles, renames.
- Project guidance: CLAUDE.md, AGENTS.md, CONTRIBUTING.md, CODING_STANDARDS.md, GLOSSARY.md, architecture docs and ADRs that touch the changed areas.
- **Pipeline status** (status only, never read logs): `gh pr checks <n>` for PRs, or `gh run list --branch <branch> --limit 1 --json status,conclusion,name,headSha` for pushed branches, checking that `headSha` matches the reviewed head. Report green, red with failed job names, running, or none (uncommitted / no CI found). Use the matching CLI for non-GitHub hosts if available.
- **Call sites** of new and changed public symbols: grep at the reviewed state. These feed "New functions and callers", "Affected consumers" and the blast radius.

## 4. Run the three review axes

Read `references/review-axes.md`. Spawn the Task, Standards and Correctness sub-agents **in parallel**, each with the common brief plus its axis brief. Skip Task if no task was found. While they run, continue with step 5.

When they report, verify each finding against the code yourself, drop false or tooling-enforced ones, and turn the rest into recommendations with weight (must / should / could) and kind (hard / judgement). Observations without a code change go to "Open questions".

## 5. Understand and explain

Work out, from the diff and surrounding code:

- **Reading order:** the path a reviewer should take, as 3 to 8 steps (rules in `references/report.md`, section "Reading order").
- **Merge risk:** blast radius (low / medium / high, criteria in `references/report.md`), door (two-way / one-way), affected consumers, contracts, migrations, config, way back, test coverage of the risky parts.
- **Domain changes:** behaviour before vs after; new domain concepts.
- **Structure and flows:** whether the architecture or a flow changed, and which diagram shows it best (`references/mermaid.md`). Show before and after when something changed rather than only got added.
- **Key files** with their role, **new functions** whose purpose is not obvious (with call sites and reason), **tricky spots** with an explanation.

## 6. Write the report YAML and render it

Read `references/report.md` and `assets/report-example.yaml`. Write the report content as YAML to `${TMPDIR:-/tmp}/annotate-review/<repo>-<target-slug>.yaml`, in the language of the conversation. Never write HTML yourself. Every number must come from a command you ran. Set `facts.hunk: open`; change it to `not-started` and render again if hunk does not start in step 7.

Render it (`R` stands for the script path, `scripts/render-report.py`):

```bash
uv run --script R render <yaml>      # without uv: python3 R render <yaml> (needs PyYAML)
```

It writes `<base>.html`, the hunk file order `<base>.order.json` and the hunk comment batch `<base>.comments.json`, and lists the recommendation numbers. On exit 1 it prints the location of the first YAML or schema error: fix the YAML and render again.

## 7. Open hunk and post the comments

Read `references/hunk.md`. Annotations go into hunk as **live comments**, never as sidecar notes: sidecar notes are read-only, live comments can be answered and deleted by the reviewer.

1. `scripts/hunk-session.sh check`. If hunk is missing, ask the user whether to install it with Homebrew or mise (offer only the installers `check` lists), then run `scripts/hunk-session.sh install <choice>`. If the user declines, skip hunk.
2. `scripts/hunk-session.sh open --repo <repo-root> --notes <base>.order.json -- <hunk args for the target>`. Always start it; do not ask. On exit 4 (no supported terminal, e.g. not macOS or a cloud session) show the printed command for the user to run, and post the comments once they have started it. On exit 5 retry `hunk session get --repo <root>` once with sandbox escalation; if it still fails, report the command.
3. Post the batch and record the comment ids of the recommendations:

```bash
hunk session comment apply --repo <repo-root> --stdin --focus --json < <base>.comments.json \
  | uv run --script R ids <yaml>
```

Then show the report: print the absolute path and the `file://` URL of `<base>.html`.

- **Artifact tool available** (e.g. Claude Desktop): publish the HTML as a private Artifact so it opens in Claude Desktop (re-publish to the same one on later runs for the same target). Do not `open` the local file.
- **No Artifact tool** (plain Claude Code session): on macOS `open` the local file.

## 8. Hand over

Reply briefly in the conversation language:
- link to the report (path / URL, Artifact link if published) and whether the hunk session is open
- one sentence on whether you recommend merging; do not repeat the recommendations, they are in the report
- the invitation: "Delete the recommendations you reject in hunk, reply there if you want one changed, then tell me to go on. Or tell me here, e.g. 'all except R3 and R7'."

## 9. After the user picks recommendations

Collect the decision before changing anything (details in `references/hunk.md`, "Reading the reviewer's decisions"):

- Run `uv run --script R decisions <yaml> --repo <repo-root>`. It prints the rejected and the remaining recommendations and the user's notes and replies in hunk.
- **Deleted in hunk = rejected.** Recommendations still present are accepted, unless the user says otherwise in the conversation; the conversation wins over hunk.
- Take the user's replies and notes into account; answer questions with a reply in hunk.
- State the resulting set in one line (accepted / rejected by number) before acting.

Then:

- **Local checkout of the reviewed code** (working tree, local branch, PR checked out): apply the chosen recommendations in the working tree. Do not commit or push unless the user says so. Afterwards set `status: applied` / `status: rejected` in the YAML, render again (and re-publish the Artifact), and reply in hunk to each applied recommendation with what changed. Do not post the regenerated comment batch again.
- **PR that is not checked out:** offer to post the chosen recommendations as PR review comments (`gh api` review with line comments). Post only after the user confirms the exact set.
- Questions about the change later in the session: answer in the conversation and, where it helps, leave a live hunk comment at the relevant line (`hunk session comment apply`, see `references/hunk.md`).
