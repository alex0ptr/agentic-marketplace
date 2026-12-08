# Review axes

The task and standards briefs and the smell baseline are adapted from the `code-review` skill in [mattpocock/skills](https://github.com/mattpocock/skills) (MIT License, Copyright (c) 2026 Matt Pocock). See `THIRD_PARTY_NOTICES.md` in the plugin root.

Three independent reviews run as parallel sub-agents, each with a fresh context. They are reported per axis and never merged or re-ranked against each other.

| Axis | Question | Runs when |
|---|---|---|
| **Task** | Is it the right thing? | A task was found (ticket, issue, PR description, conversation). Otherwise skip it and say "no task found" in the report. |
| **Standards** | Is it built right? | Always. |
| **Correctness** | Does it work? | Always. |

## Common brief (prepend to every axis)

```
You are reviewing a code change. Read-only: do not edit files, do not commit, do not run
tests, linters or builds, do not call running services or the network.
Do not invoke any skill (in particular /code-review or /annotate-review) and do not spawn
further agents: perform this review directly.

Change: <how to read the diff, e.g. `git diff <base>...<head>` or `gh pr diff <n>`>
Commits: <`git log --oneline <base>..<head>` output, or "uncommitted">
Changed files: <list>
To read full files at the reviewed state: <e.g. read the working tree, or `git show <ref>:<path>`>

Report each finding as:
- `path:line` (new-side line number), one-sentence problem, quoted code or source,
  suggested change, and kind: HARD (violates a stated rule / clearly broken) or
  JUDGEMENT (heuristic, debatable).
Skip anything a linter, formatter or type checker in this repo already enforces.
No praise, no summary of the change. Under 400 words.
```

## Task axis

```
The task this change is meant to implement:
<verbatim task text: ticket/issue body, acceptance criteria, PR description, or the
relevant conversation excerpt; include linked docs if found>

Report:
(a) requirements that are missing or only partly implemented;
(b) behaviour in the diff that the task did not ask for (scope creep);
(c) requirements that look implemented but where the implementation looks wrong.
Quote the task line for every finding.
```

## Standards axis

```
Standards sources (repo overrides the baseline):
<paste or point to: CLAUDE.md, AGENTS.md, CONTRIBUTING.md, CODING_STANDARDS.md,
architecture docs, ADRs, lint/arch config that encodes conventions>

Smell baseline (Fowler, Refactoring ch. 3). Each is a judgement call, never a hard
violation; name it as "possible <smell>":
- Mysterious Name: name does not reveal intent -> rename
- Duplicated Code: same logic in several places -> extract
- Feature Envy: method uses another module's data more than its own -> move it
- Data Clumps: same group of values travels together -> introduce a type
- Primitive Obsession: domain concept as raw string/int -> small value type
- Repeated Switches: same switch on a type in several places -> polymorphism or map
- Shotgun Surgery: one change needs edits in many places -> gather it
- Divergent Change: one module changes for unrelated reasons -> split it
- Speculative Generality: abstraction for needs nobody has -> delete it
- Message Chains: a.b().c().d() -> hide the delegate
- Middle Man: class that only delegates -> inline it
- Refused Bequest: subclass ignores most of what it inherits -> composition

Report (a) violations of a documented standard, citing file and rule, and
(b) baseline smells, naming the smell and quoting the hunk.
Also check consistency with how neighbouring code solves the same problem.
```

## Correctness axis

```
Look for defects the change introduces or exposes:
- logic errors, off-by-one, wrong conditions, inverted checks
- unhandled errors, swallowed errors, missing cleanup, resource leaks
- nil/null/undefined, empty collections, boundary values, time zones, encoding
- concurrency: races, shared state, ordering, idempotency, retries
- security: injection, authz/authn gaps, secrets in logs, unsafe input handling
- compatibility: changed public signatures, persisted formats, config keys,
  migrations, API contracts; callers that were not updated
- tests that do not actually assert the new behaviour
For every finding give a concrete failing scenario (input/state -> wrong result).
```

## After the sub-agents report

Sub-agent output is a hypothesis, not evidence. Before a finding becomes a recommendation:

1. Open the cited code and confirm the finding is real at the reviewed state.
2. Drop findings that are wrong, duplicated across axes (keep it under the axis where it fits best and mention the other), or enforced by tooling.
3. Assign a weight: **must** (bug, broken requirement, hard violation with real impact), **should** (clear improvement, hard violation with low impact), **could** (judgement call, polish).
4. Observations that need no code change (questions to the author, risks to watch) go to "Open questions", not to the recommendations.
