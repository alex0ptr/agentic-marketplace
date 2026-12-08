#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6"]
# ///
"""Render an annotate-review report from YAML and derive the hunk files from it.

Usage (run with `uv run --script`, or python3 with PyYAML installed):
  render-report.py render <report.yaml>
      Writes <base>.html, <base>.order.json (hunk file order) and
      <base>.comments.json (hunk live comment batch) next to the YAML.
  render-report.py ids <report.yaml> < apply-result.json
      Reads the `hunk session comment apply --json` result from stdin and writes
      <base>.recommendations.json, mapping each recommendation id to its commentId.
  render-report.py decisions <report.yaml> --repo <dir>
      Lists the agent comments still present in the live hunk session and prints
      which recommendations were rejected (deleted) and which remain, plus the
      reviewer's own notes and replies.

The YAML format is documented in references/report.md. Exit codes: 0 ok,
1 invalid YAML or schema (errors are printed with their location), 2 usage error.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "assets" / "report-template.html"

LABELS = {
    "en": {
        "contents": "Contents", "overview": "At a glance", "risk": "Merge risk",
        "domain": "Domain changes", "architecture": "Architecture", "flows": "Flows",
        "files": "Key files", "new_functions": "New functions and callers",
        "new_functions_toc": "New functions", "tricky": "Tricky spots",
        "reading_order": "Reading order", "recommendations": "Recommendations",
        "open": "Open questions", "appendix": "Appendix",
        "blast_radius": "Blast radius", "low": "low", "medium": "medium", "high": "high",
        "two-way": "Two-way door", "one-way": "One-way door",
        "files_pill": "{n} files · +{a} −{d}",
        "pipeline": {"green": "pipeline green", "red": "pipeline red", "running": "pipeline running",
                     "none": "no pipeline found", "uncommitted": "no pipeline (uncommitted)"},
        "task": "task: {t}", "no_task": "no task found",
        "hunk": {"open": "hunk session open", "not-started": "hunk not started"},
        "consumers": "Affected consumers", "changed": "Changed", "used_by": "Used by", "effect": "Effect",
        "contracts": "Contracts, migrations, config", "way_back": "Way back",
        "tests": "Tests on the risky parts",
        "behaviour": "Behaviour", "before": "Before", "after": "After",
        "concepts": "New concepts", "term": "Term", "meaning": "Meaning", "where": "Where",
        "file": "File", "role": "Role", "what_changed": "What changed", "lines": "Lines",
        "mechanical": "Mechanical changes: {n} files", "kind": "Kind",
        "function": "Function / type", "called_from": "Called from", "why": "Why it exists",
        "no_caller": "no caller yet",
        "axis_task": "Task", "axis_correctness": "Correctness", "axis_standards": "Standards",
        "no_findings": "No findings.", "task_skipped": "No task found, task axis skipped.",
        "problem": "Problem", "change": "Change",
        "applied": "applied", "rejected": "rejected",
        "recs_intro": "Delete the recommendations you reject in hunk, or reply with the numbers "
                      "you do not want, e.g. \"all except {p}3 and {p}5\".",
        "recs_link": "{n} recommendations",
        "blocker": "Blocker", "decision": "Decision", "rationale": "Rationale",
        "step": "Step", "explain": "Explain", "new": "New", "risk_note": "Risk",
        "next": "Next", "check": "Check",
        "delete_hint": "Delete this comment to reject {id}.",
    },
    "de": {
        "contents": "Inhalt", "overview": "Auf einen Blick", "risk": "Merge-Risiko",
        "domain": "Fachliche Änderungen", "architecture": "Architektur", "flows": "Abläufe",
        "files": "Wichtige Dateien", "new_functions": "Neue Funktionen und Aufrufer",
        "new_functions_toc": "Neue Funktionen", "tricky": "Knifflige Stellen",
        "reading_order": "Lesereihenfolge", "recommendations": "Empfehlungen",
        "open": "Offene Fragen", "appendix": "Anhang",
        "blast_radius": "Blast Radius", "low": "niedrig", "medium": "mittel", "high": "hoch",
        "two-way": "Umkehrbar", "one-way": "Einbahnstraße",
        "files_pill": "{n} Dateien · +{a} −{d}",
        "pipeline": {"green": "Pipeline grün", "red": "Pipeline rot", "running": "Pipeline läuft",
                     "none": "keine Pipeline gefunden", "uncommitted": "keine Pipeline (uncommitted)"},
        "task": "Aufgabe: {t}", "no_task": "keine Aufgabe gefunden",
        "hunk": {"open": "hunk-Session offen", "not-started": "hunk nicht gestartet"},
        "consumers": "Betroffene Nutzer", "changed": "Geändert", "used_by": "Genutzt von",
        "effect": "Auswirkung", "contracts": "Verträge, Migrationen, Konfiguration",
        "way_back": "Weg zurück", "tests": "Tests für die riskanten Teile",
        "behaviour": "Verhalten", "before": "Vorher", "after": "Nachher",
        "concepts": "Neue Begriffe", "term": "Begriff", "meaning": "Bedeutung", "where": "Wo",
        "file": "Datei", "role": "Rolle", "what_changed": "Was sich ändert", "lines": "Zeilen",
        "mechanical": "Mechanische Änderungen: {n} Dateien", "kind": "Art",
        "function": "Funktion / Typ", "called_from": "Aufgerufen von", "why": "Warum es sie gibt",
        "no_caller": "noch kein Aufrufer",
        "axis_task": "Aufgabe", "axis_correctness": "Korrektheit", "axis_standards": "Standards",
        "no_findings": "Keine Befunde.", "task_skipped": "Keine Aufgabe gefunden, Aufgaben-Achse übersprungen.",
        "problem": "Problem", "change": "Änderung",
        "applied": "umgesetzt", "rejected": "abgelehnt",
        "recs_intro": "Lösche in hunk die Empfehlungen, die du ablehnst, oder nenne die Nummern, "
                      "die du nicht willst, z. B. \"alle außer {p}3 und {p}5\".",
        "recs_link": "{n} Empfehlungen",
        "blocker": "Blocker", "decision": "Entscheidung", "rationale": "Begründung",
        "step": "Schritt", "explain": "Erklärung", "new": "Neu", "risk_note": "Risiko",
        "next": "Weiter", "check": "Prüfen",
        "delete_hint": "Lösche diesen Kommentar, um {id} abzulehnen.",
    },
}
PREFIX = {"en": "R", "de": "E"}
LEVEL_TONE = {"low": "ok", "medium": "warn", "high": "bad"}
PIPE_TONE = {"green": "ok", "red": "bad", "running": "warn", "none": "warn", "uncommitted": "warn"}
WEIGHTS = ("must", "should", "could")
AXES = ("task", "correctness", "standards")


class SchemaError(Exception):
    pass


# ---------------------------------------------------------------- validation helpers

def need(d, key, where, kind=None, allowed=None, optional=False):
    if not isinstance(d, dict):
        raise SchemaError(f"{where}: expected a mapping, got {type(d).__name__}")
    if key not in d or d[key] is None:
        if optional:
            return None
        raise SchemaError(f"{where}.{key}: missing")
    v = d[key]
    if kind is str:
        if isinstance(v, (dict, list)):
            raise SchemaError(f"{where}.{key}: expected text, got {type(v).__name__} "
                              "(a ': ' inside unquoted text starts a mapping; quote it or use '|')")
        v = str(v) if not isinstance(v, bool) else ("yes" if v else "no")
    elif kind is int:
        if isinstance(v, bool) or not isinstance(v, int):
            raise SchemaError(f"{where}.{key}: expected a number, got {v!r}")
    elif kind is list:
        if not isinstance(v, list):
            raise SchemaError(f"{where}.{key}: expected a list, got {type(v).__name__}")
    elif kind is dict:
        if not isinstance(v, dict):
            raise SchemaError(f"{where}.{key}: expected a mapping, got {type(v).__name__}")
    if allowed is not None and v not in allowed:
        raise SchemaError(f"{where}.{key}: {v!r} is not one of {', '.join(map(str, allowed))}")
    return v


def opt(d, key, where, kind=str, allowed=None):
    return need(d, key, where, kind, allowed, optional=True)


def items(d, key, where):
    v = opt(d, key, where, list)
    return v or []


# ---------------------------------------------------------------- text helpers

def esc(s) -> str:
    return html.escape(str(s), quote=True)


INLINE_CODE = re.compile(r"`([^`]+)`")


def inline(s) -> str:
    """Escape text and render `code`, **bold** and [text](url)."""
    out = []
    for i, part in enumerate(INLINE_CODE.split(str(s))):
        if i % 2:
            out.append(f"<code>{esc(part)}</code>")
            continue
        t = esc(part)
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+|vscode://[^)\s]+|#[\w-]+)\)", r'<a href="\2">\1</a>', t)
        out.append(t)
    return "".join(out)


def block(s) -> str:
    """Paragraphs separated by blank lines, '- ' lists, ``` fenced code."""
    lines = str(s).strip("\n").splitlines()
    out, para, lst, i = [], [], [], 0

    def flush():
        if para:
            out.append(f"<p>{inline(' '.join(x.strip() for x in para))}</p>")
            para.clear()
        if lst:
            out.append('<ul class="tight">' + "".join(f"<li>{inline(x)}</li>" for x in lst) + "</ul>")
            lst.clear()

    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("```"):
            flush()
            code = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            out.append(f'<pre class="code">{esc(chr(10).join(code))}</pre>')
        elif line.lstrip().startswith("- "):
            if para:
                flush()
            lst.append(line.lstrip()[2:])
        elif not line.strip():
            flush()
        else:
            if lst:
                flush()
            para.append(line)
        i += 1
    flush()
    return "".join(out)


def parse_where(s: str, where: str):
    """'path:12', 'path:12-20' or 'path' -> (path, start, end)."""
    m = re.fullmatch(r"(.+?):(\d+)(?:-(\d+))?", s.strip())
    if not m:
        return s.strip(), None, None
    a = int(m.group(2))
    b = int(m.group(3)) if m.group(3) else a
    if b < a:
        raise SchemaError(f"{where}: line range {a}-{b} ends before it starts")
    return m.group(1), a, b


class Ctx:
    def __init__(self, data: dict):
        self.lang = opt(data, "lang", "report", str) or "en"
        base = LABELS["en"] | LABELS.get(self.lang, {})
        self.L = base | (opt(data, "labels", "report", dict) or {})
        self.prefix = opt(data, "rec_prefix", "report", str) or PREFIX.get(self.lang, "R")
        self.vscode_root = opt(data, "vscode_root", "report", str)

    def code_ref(self, ref: str) -> str:
        c = f"<code>{esc(ref)}</code>"
        if self.vscode_root:
            path, line, _ = parse_where(ref, "ref")
            target = f"vscode://file/{self.vscode_root.rstrip('/')}/{path}" + (f":{line}" if line else "")
            return f'<a href="{esc(target)}">{c}</a>'
        return c


# ---------------------------------------------------------------- recommendations

def collect_recs(data, ctx):
    recs_in = need(data, "recommendations", "report", dict)
    numbered, n = {}, 0
    for axis in AXES:
        lst = recs_in.get(axis, [] if axis != "task" else None)
        if lst is None:
            numbered[axis] = None
            continue
        if not isinstance(lst, list):
            raise SchemaError(f"recommendations.{axis}: expected a list")
        out = []
        for j, r in enumerate(lst):
            w = f"recommendations.{axis}[{j}]"
            n += 1
            rec = {
                "id": f"{ctx.prefix}{n}",
                "weight": need(r, "weight", w, str, WEIGHTS),
                "kind": need(r, "kind", w, str, ("hard", "judgement")),
                "title": need(r, "title", w, str),
                "where": need(r, "where", w, str),
                "problem": need(r, "problem", w, str),
                "change": need(r, "change", w, str),
                "status": opt(r, "status", w, str, ("applied", "rejected")),
                "old": bool(r.get("old", False)),
            }
            parse_where(rec["where"], f"{w}.where")
            out.append(rec)
        numbered[axis] = out
    return numbered


def all_recs(numbered):
    return [r for axis in AXES for r in (numbered[axis] or [])]


# ---------------------------------------------------------------- html sections

def table(headers, rows, num_cols=()):
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = ""
    for row in rows:
        cells = "".join(
            f'<td class="num">{c}</td>' if k in num_cols else f"<td>{c}</td>" for k, c in enumerate(row))
        body += f"<tr>{cells}</tr>"
    return f'<div class="tablebox"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def diagram(src, caption=None):
    cap = f'<p class="cap">{esc(caption)}</p>' if caption else ""
    return f'<div class="diagram">{cap}<pre class="mermaid">\n{esc(str(src).strip())}\n</pre></div>'


def diagrams(d, where, ctx):
    before = opt(d, "before", where, str)
    after = need(d, "after", where, str)
    layout = opt(d, "layout", where, str, ("compare", "stacked")) or "compare"
    if not before:
        return diagram(after)
    cls = "compare stacked" if layout == "stacked" else "compare"
    return f'<div class="{cls}">{diagram(before, ctx.L["before"])}{diagram(after, ctx.L["after"])}</div>'


def lines_cell(r, where):
    a = need(r, "add", where, int)
    d = need(r, "del", where, int)
    return f"+{a} −{d}"


def render_html(data, ctx, numbered):
    L = ctx.L
    sections = []  # (id, toc label, html, key)

    # header
    facts = need(data, "facts", "report", dict)
    level = need(facts, "blast_radius", "facts", str, tuple(LEVEL_TONE))
    door = need(facts, "door", "facts", str, ("two-way", "one-way"))
    pipe = need(facts, "pipeline", "facts", str, tuple(PIPE_TONE))
    pipe_detail = opt(facts, "pipeline_detail", "facts", str)
    task = opt(facts, "task", "facts", str)
    hunk = opt(facts, "hunk", "facts", str, ("open", "not-started")) or "not-started"
    recs = all_recs(numbered)
    counts = {w: sum(1 for r in recs if r["weight"] == w) for w in WEIGHTS}
    pipe_text = L["pipeline"][pipe] + (f": {pipe_detail}" if pipe_detail else "")
    pills = [
        (LEVEL_TONE[level], f'{L["blast_radius"]}: {L[level]}'),
        ("ok" if door == "two-way" else "bad", L[door]),
        ("", L["files_pill"].format(n=need(facts, "files", "facts", int),
                                    a=need(facts, "additions", "facts", int),
                                    d=need(facts, "deletions", "facts", int))),
        (PIPE_TONE[pipe], pipe_text),
        ("", L["task"].format(t=task)) if task else ("warn", L["no_task"]),
        ("bad" if counts["must"] else "", f'{ctx.prefix}: ' + " · ".join(f"{counts[w]} {w}" for w in WEIGHTS)),
        ("ok" if hunk == "open" else "warn", L["hunk"][hunk]),
    ]
    date = str(opt(data, "date", "report", str) or dt.date.today().isoformat())
    header = (
        '<header class="top">'
        f'<p class="eyebrow">{esc(need(data, "repo", "report", str))} · {esc(need(data, "target", "report", str))} · {esc(date)}</p>'
        f'<h1>{esc(need(data, "title", "report", str))}</h1>'
        f'<p class="lede">{inline(need(data, "lede", "report", str))}</p>'
        '<div class="status">' + "".join(f'<span class="pill {t}">{esc(x)}</span>' for t, x in pills) + "</div>"
        "</header>"
    )

    # 1 overview
    link = (f'<p><a href="#recommendations">{esc(L["recs_link"].format(n=len(recs)))}</a>: '
            + ", ".join(f"{counts[w]} {w}" for w in WEIGHTS) + ".</p>")
    sections.append(("overview", L["overview"], block(need(data, "overview", "report", str)) + link, False))

    # 2 risk
    risk = need(data, "risk", "report", dict)
    h = ('<div class="risk">'
         f'<div><span class="level {LEVEL_TONE[level]}">{esc(L["blast_radius"])}: {esc(L[level])}</span>'
         f'<p>{inline(need(risk, "blast_radius_why", "risk", str))}</p></div>'
         f'<div><span class="level {"ok" if door == "two-way" else "bad"}">{esc(L[door])}</span>'
         f'<p>{inline(need(risk, "door_why", "risk", str))}</p></div></div>')
    consumers = items(risk, "consumers", "risk")
    if consumers:
        rows = []
        for j, c in enumerate(consumers):
            w = f"risk.consumers[{j}]"
            rows.append([f"<code>{esc(need(c, 'changed', w, str))}</code>",
                         ctx.code_ref(need(c, "used_by", w, str)), inline(need(c, "effect", w, str))])
        h += f'<h3>{esc(L["consumers"])}</h3>' + table([L["changed"], L["used_by"], L["effect"]], rows)
    bullets = [(L[k], opt(risk, k, "risk", str)) for k in ("contracts", "way_back", "tests")]
    bullets = [(k, v) for k, v in bullets if v]
    if bullets:
        h += '<ul class="tight">' + "".join(f"<li><strong>{esc(k)}:</strong> {inline(v)}</li>" for k, v in bullets) + "</ul>"
    sections.append(("risk", L["risk"], h, False))

    # 3 domain
    dom = need(data, "domain", "report", dict)
    rows = []
    for j, c in enumerate(items(dom, "changes", "domain")):
        w = f"domain.changes[{j}]"
        rows.append([inline(need(c, "behaviour", w, str)),
                     f'<span class="muted">{inline(need(c, "before", w, str))}</span>',
                     inline(need(c, "after", w, str))])
    h = table([L["behaviour"], L["before"], L["after"]], rows) if rows else ""
    concepts = items(dom, "concepts", "domain")
    if concepts:
        rows = []
        for j, c in enumerate(concepts):
            w = f"domain.concepts[{j}]"
            rows.append([f"<strong>{esc(need(c, 'term', w, str))}</strong>", inline(need(c, "meaning", w, str)),
                         f"<code>{esc(need(c, 'where', w, str))}</code>"])
        h += f'<h3>{esc(L["concepts"])}</h3>' + table([L["term"], L["meaning"], L["where"]], rows)
    sections.append(("domain", L["domain"], h, False))

    # 4 architecture
    arch = opt(data, "architecture", "report", dict)
    if arch:
        h = diagrams(arch, "architecture", ctx)
        if opt(arch, "text", "architecture", str):
            h += block(arch["text"])
        sections.append(("architecture", L["architecture"], h, False))

    # 5 flows
    flows = items(data, "flows", "report")
    if flows:
        h = ""
        for j, f in enumerate(flows):
            w = f"flows[{j}]"
            h += f'<h3>{esc(need(f, "title", w, str))}</h3>' + diagrams(f, w, ctx)
            notes = items(f, "notes", w)
            if notes:
                h += '<ul class="tight">' + "".join(f"<li>{inline(x)}</li>" for x in notes) + "</ul>"
        sections.append(("flows", L["flows"], h, False))

    # 6 files
    files = need(data, "files", "report", dict)
    rows = []
    for j, f in enumerate(need(files, "key", "files", list)):
        w = f"files.key[{j}]"
        rows.append([f"<code>{esc(need(f, 'path', w, str))}</code>", inline(need(f, "role", w, str)),
                     inline(need(f, "change", w, str)), lines_cell(f, w)])
    h = table([L["file"], L["role"], L["what_changed"], L["lines"]], rows, num_cols=(3,))
    mech = items(files, "mechanical", "files")
    if mech:
        rows = []
        for j, f in enumerate(mech):
            w = f"files.mechanical[{j}]"
            rows.append([f"<code>{esc(need(f, 'path', w, str))}</code>", inline(need(f, "kind", w, str)),
                         lines_cell(f, w)])
        h += (f'<details><summary>{esc(L["mechanical"].format(n=len(mech)))}</summary>'
              + table([L["file"], L["kind"], L["lines"]], rows, num_cols=(2,)) + "</details>")
    sections.append(("files", L["files"], h, False))

    # 7 new functions
    nf = items(data, "new_functions", "report")
    if nf:
        rows = []
        for j, f in enumerate(nf):
            w = f"new_functions[{j}]"
            callers = items(f, "called_from", w)
            cell = "<br>".join(ctx.code_ref(str(c)) for c in callers) or f'<span class="muted">{esc(L["no_caller"])}</span>'
            rows.append([f"<code>{esc(need(f, 'name', w, str))}</code>", cell, inline(need(f, "why", w, str))])
        sections.append(("new-functions", L["new_functions"],
                         table([L["function"], L["called_from"], L["why"]], rows), False))

    # 8 tricky
    tricky = items(data, "tricky", "report")
    if tricky:
        lis = "".join(f'<li>{ctx.code_ref(need(t, "where", f"tricky[{j}]", str))}: {inline(need(t, "text", f"tricky[{j}]", str))}</li>'
                      for j, t in enumerate(tricky))
        sections.append(("tricky", L["tricky"], f'<ul class="tight">{lis}</ul>', False))

    # 9 reading order
    ro = need(data, "reading_order", "report", dict)
    h = block(opt(ro, "intro", "reading_order", str) or "")
    h += '<ol class="steps">'
    for j, s in enumerate(need(ro, "steps", "reading_order", list)):
        w = f"reading_order.steps[{j}]"
        cls = ' class="skip"' if s.get("skip") is True else ""
        files_html = " ".join(ctx.code_ref(str(x)) for x in need(s, "files", w, list))
        checks = items(s, "check", w)
        h += (f'<li{cls}><h3>{esc(need(s, "title", w, str))}</h3>'
              f'<p class="files">{files_html}</p>'
              f'<p class="why">{inline(need(s, "why", w, str))}</p>'
              + ('<ul class="check">' + "".join(f"<li>{inline(c)}</li>" for c in checks) + "</ul>" if checks else "")
              + "</li>")
    h += "</ol>"
    sections.append(("reading-order", L["reading_order"], h, True))

    # 10 recommendations
    h = f'<p>{esc(L["recs_intro"].format(p=ctx.prefix))}</p>'
    for axis in AXES:
        h += f'<h3>{esc(L["axis_" + axis])}</h3>'
        lst = numbered[axis]
        if lst is None:
            h += f'<p class="muted">{esc(L["task_skipped"])}</p>'
            continue
        if not lst:
            h += f'<p class="muted">{esc(L["no_findings"])}</p>'
            continue
        h += '<div class="recs">'
        for r in lst:
            status = f'<span class="badge {r["status"]}">{esc(L[r["status"]])}</span>' if r["status"] else ""
            h += (f'<article class="rec {r["weight"]}{" rejected" if r["status"] == "rejected" else ""}" id="{r["id"].lower()}">'
                  f'<div class="head"><span class="id">{r["id"]}</span>'
                  f'<span class="badge {r["weight"]}">{r["weight"]}</span><span class="badge">{r["kind"]}</span>'
                  f'{status}<span class="title">{inline(r["title"])}</span></div>'
                  f'<p class="loc">{ctx.code_ref(r["where"])}</p>'
                  f'<div class="part"><span class="label">{esc(L["problem"])}</span>{block(r["problem"])}</div>'
                  f'<div class="part"><span class="label">{esc(L["change"])}</span>{block(r["change"])}</div>'
                  "</article>")
        h += "</div>"
    sections.append(("recommendations", L["recommendations"], h, True))

    # 11 open
    op = opt(data, "open", "report", dict)
    if op:
        h = "".join(f'<div class="note bad"><p><strong>{esc(L["blocker"])}:</strong> {inline(b)}</p></div>'
                    for b in items(op, "blockers", "open"))
        qs = items(op, "questions", "open")
        if qs:
            h += '<ul class="tight">' + "".join(f"<li>{inline(q)}</li>" for q in qs) + "</ul>"
        if h:
            sections.append(("open", L["open"], h, False))

    # appendix
    ap = opt(data, "appendix", "report", dict)
    if ap:
        h = ""
        dec = items(ap, "decisions", "appendix")
        if dec:
            rows = [[str(j + 1), inline(need(d, "decision", f"appendix.decisions[{j}]", str)),
                     inline(need(d, "rationale", f"appendix.decisions[{j}]", str))] for j, d in enumerate(dec)]
            h += table(["#", L["decision"], L["rationale"]], rows)
        if opt(ap, "text", "appendix", str):
            h += block(ap["text"])
        if h:
            sections.append(("appendix", L["appendix"], h, False))

    toc_labels = {"new-functions": L["new_functions_toc"]}
    key_cls = ' class="key"'
    toc = "".join(
        f'<li><a href="#{sid}"{key_cls if key else ""}>{esc(toc_labels.get(sid, label))}</a></li>'
        for sid, label, _, key in sections)
    body = "".join(f'<section id="{sid}"><h2>{esc(label)}</h2>{content}</section>'
                   for sid, label, content, _ in sections)
    nav = f'<nav class="toc" aria-label="{esc(L["contents"])}"><p>{esc(L["contents"])}</p><ol>{toc}</ol></nav>'
    main = f"<main>{header}{body}</main>"

    page = TEMPLATE.read_text(encoding="utf-8")
    return (page.replace("{{LANG}}", esc(ctx.lang))
                .replace("{{TITLE}}", esc(data["title"]))
                .replace("{{CONTENT}}", f'<div class="wrap">{nav}{main}</div>'))


# ---------------------------------------------------------------- hunk files

def target(ref: str, where: str, old=False) -> dict:
    path, start, _ = parse_where(ref, where)
    t = {"filePath": path}
    if start is None:
        t["hunk"] = 1
    else:
        t["oldLine" if old else "newLine"] = start
    return t


def hunk_files(data, ctx, numbered):
    L = ctx.L
    steps = need(need(data, "reading_order", "report", dict), "steps", "reading_order", list)
    order = []
    for s in steps:
        for f in s["files"]:
            p = parse_where(str(f), "reading_order")[0]
            if p not in order:
                order.append(p)
    for f in need(data, "files", "report", dict).get("key", []):
        if f["path"] not in order:
            order.append(f["path"])

    comments, rec_index = [], {}
    n = len(steps)
    for j, s in enumerate(steps):
        w = f"reading_order.steps[{j}]"
        parts = [str(s["why"]).strip()]
        if s.get("check"):
            parts.append(f'{L["check"]}: ' + "; ".join(map(str, s["check"])))
        if j + 1 < n:
            parts.append(f'{L["next"]}: {L["step"]} {j + 2}/{n} · {steps[j + 1]["title"]}')
        comments.append(target(str(s["files"][0]), w)
                        | {"summary": f'{L["step"]} {j + 1}/{n} · {s["title"]}', "rationale": "\n\n".join(parts)})
    for j, t in enumerate(items(data, "tricky", "report")):
        comments.append(target(t["where"], f"tricky[{j}]")
                        | {"summary": f'{L["explain"]} · {first_line(t["text"])}', "rationale": str(t["text"])})
    for j, f in enumerate(items(data, "new_functions", "report")):
        if f.get("where"):
            callers = ", ".join(map(str, f.get("called_from") or [])) or L["no_caller"]
            comments.append(target(str(f["where"]), f"new_functions[{j}]")
                            | {"summary": f'{L["new"]} · {f["name"]}',
                               "rationale": f'{f["why"]}\n\n{L["called_from"]}: {callers}'})
    for j, r in enumerate(items(need(data, "risk", "report", dict), "hotspots", "risk")):
        comments.append(target(need(r, "where", f"risk.hotspots[{j}]", str), f"risk.hotspots[{j}]")
                        | {"summary": f'{L["risk_note"]} · {first_line(need(r, "text", f"risk.hotspots[{j}]", str))}',
                           "rationale": str(r["text"])})
    for r in all_recs(numbered):
        if r["status"] == "rejected":
            continue
        rec_index[len(comments)] = r["id"]
        comments.append(target(r["where"], r["id"], old=r["old"])
                        | {"summary": f'{r["id"]} · {r["weight"]} · {r["title"]}',
                           "rationale": f'{r["problem"].strip()}\n\n{L["change"]}: {r["change"].strip()}\n\n'
                                        + L["delete_hint"].format(id=r["id"])})
    for c in comments:
        c["author"] = "annotate-review"
    return {"version": 1, "files": [{"path": p} for p in order]}, {"comments": comments}, rec_index


def first_line(s) -> str:
    line = str(s).strip().splitlines()[0]
    return line if len(line) <= 90 else line[:87].rstrip() + "..."


# ---------------------------------------------------------------- commands

def load(path: Path):
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        loc = f" at line {mark.line + 1}, column {mark.column + 1}" if mark else ""
        problem = getattr(e, "problem", None) or str(e)
        raise SchemaError(f"YAML error{loc}: {problem}. Text containing ': ' or ' #', or starting with "
                          "` * & ! | > ' \" % @ [ {, needs double quotes or a '|' block.")
    if not isinstance(data, dict):
        raise SchemaError("report: top level must be a mapping")
    ctx = Ctx(data)
    return data, ctx, collect_recs(data, ctx)


def base_of(path: Path) -> Path:
    return path.with_suffix("")


def cmd_render(path: Path):
    data, ctx, numbered = load(path)
    page = render_html(data, ctx, numbered)
    order, comments, _ = hunk_files(data, ctx, numbered)
    b = base_of(path)
    out = {"html": b.with_suffix(".html"), "order": Path(f"{b}.order.json"), "comments": Path(f"{b}.comments.json")}
    out["html"].write_text(page, encoding="utf-8")
    out["order"].write_text(json.dumps(order, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    out["comments"].write_text(json.dumps(comments, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    recs = all_recs(numbered)
    for k, v in out.items():
        print(f"{k}: {v}")
    print("recommendations: " + (", ".join(f'{r["id"]} {r["weight"]}' + (f' ({r["status"]})' if r["status"] else "")
                                           for r in recs) or "none"))


def cmd_ids(path: Path):
    data, ctx, numbered = load(path)
    _, comments, rec_index = hunk_files(data, ctx, numbered)
    result = json.load(sys.stdin)
    applied = (result.get("result") or result).get("applied") or []
    if len(applied) != len(comments["comments"]):
        raise SchemaError(f"apply result has {len(applied)} comments, the batch has {len(comments['comments'])}; "
                          "re-render and apply the current batch")
    mapping = {rec_index[i]: applied[i]["commentId"] for i in rec_index}
    out = Path(f"{base_of(path)}.recommendations.json")
    out.write_text(json.dumps(mapping, indent=2) + "\n", encoding="utf-8")
    print(f"recommendations: {out} ({len(mapping)} ids)")


def hunk_json(args):
    p = subprocess.run(["hunk", "session", "comment", "list", *args, "--json"], capture_output=True, text=True)
    if p.returncode:
        raise SchemaError(f"hunk session comment list failed: {p.stderr.strip() or p.stdout.strip()}")
    return json.loads(p.stdout).get("comments", [])


def cmd_decisions(path: Path, repo: str):
    data, ctx, numbered = load(path)
    mapping_file = Path(f"{base_of(path)}.recommendations.json")
    if not mapping_file.exists():
        raise SchemaError(f"{mapping_file} not found; run `ids` after applying the comments")
    mapping = json.loads(mapping_file.read_text(encoding="utf-8"))
    present = {c.get("noteId") or c.get("commentId") for c in hunk_json(["--repo", repo, "--type", "agent"])}
    rejected = [rid for rid, cid in mapping.items() if cid not in present]
    kept = [rid for rid, cid in mapping.items() if cid in present]
    print("rejected (deleted in hunk): " + (", ".join(rejected) or "none"))
    print("still present: " + (", ".join(kept) or "none"))
    notes = hunk_json(["--repo", repo, "--type", "user"])
    print(f"reviewer notes and replies: {len(notes)}")
    for c in notes:
        rng = c.get("newRange") or c.get("oldRange") or ["?"]
        print(f'- {c.get("noteId")} {c.get("filePath")}:{rng[0]}: {c.get("body", "").strip()}')


def main(argv):
    if len(argv) < 3 or argv[1] not in ("render", "ids", "decisions"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    path = Path(argv[2]).resolve()
    try:
        if argv[1] == "render":
            cmd_render(path)
        elif argv[1] == "ids":
            cmd_ids(path)
        else:
            if "--repo" not in argv:
                print("decisions needs --repo <dir>", file=sys.stderr)
                return 2
            cmd_decisions(path, argv[argv.index("--repo") + 1])
    except SchemaError as e:
        print(f"render-report: {e}", file=sys.stderr)
        return 1
    except FileNotFoundError as e:
        print(f"render-report: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
