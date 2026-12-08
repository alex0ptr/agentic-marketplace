#!/usr/bin/env python3
"""List lexical tells of the formulaic essay register in German or English text.

Usage:
    python3 scan.py FILE [--lang de|en|auto]
    pbpaste | python3 scan.py - [--lang auto]

Prints one line per hit (line number, category, matched text) and a summary.
Only surface markers are found; structural patterns need a human (or model) read.
Standard library only.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter

# (category, regex) pairs. Regexes are case-insensitive and matched per line.
PATTERNS = {
    "en": [
        ("announcing", r"\b(in this (post|article|guide)|let['’]?s (dive|delve) in|here['’]?s the thing|it['’]?s worth noting|it is (important|worth) (to note|noting))\b"),
        ("closer", r"\b(in conclusion|in summary|ultimately|at the end of the day|all in all|to sum up)\b"),
        ("contrast", r"((not|n['’]t) (just|only|merely) [^.;:]{1,60}?(,|—|–|;| -)\s*(but|it['’]?s|it is)|isn['’]?t (just )?about [^.]{1,60}?\.\s*it['’]?s about|it['’]?s not [^.;]{1,50}?[;,—–]\s*it['’]?s)"),
        ("transition", r"(^|[.!?]\s+)(moreover|furthermore|additionally|in addition|consequently|notably|importantly|indeed|that said)\b"),
        ("inflated verb", r"\b(serves? as|stands? as|acts? as a|plays? an? (crucial|pivotal|key|vital|central|important) role|boasts?|leverag(e|es|ing)|utiliz(e|es|ing)|facilitat(e|es|ing)|underscor(e|es|ing)|delv(e|es|ing)|navigat(e|es|ing) the)\b"),
        ("buzzword", r"\b(landscape|realm|journey|tapestry|testament|beacon|seamless(ly)?|robust|holistic|cutting-edge|game-?changer|transformative|unlock(s|ing)?|empower(s|ing)?|elevat(e|es|ing)|foster(s|ing)?|synerg(y|ies)|ever-evolving|fast-paced world)\b"),
        ("intensifier", r"\b(truly|incredibly|deeply|absolutely|remarkably|profoundly)\b"),
        ("vague source", r"\b(experts (say|agree|believe)|studies (show|suggest)|research (shows|suggests)|many (believe|argue))\b"),
    ],
    "de": [
        ("ankündigung", r"(im folgenden|in diesem (beitrag|artikel|text)|es ist (wichtig|erwähnenswert) zu (erwähnen|betonen|beachten)|an dieser stelle sei|werfen wir einen blick)"),
        ("schlussformel", r"(zusammenfassend (lässt sich|kann man)|letztendlich|unterm strich|alles in allem|eines ist (klar|sicher)|abschließend lässt sich)"),
        ("kontrast", r"(nicht nur\b[^.]{1,80}?\bsondern( auch)?|es geht nicht (nur |bloß )?um [^.]{1,60}?sondern)"),
        ("überleitung", r"(^|[.!?]\s+)(darüber hinaus|zudem|des weiteren|ferner|folglich|nicht zuletzt|insbesondere|überdies|außerdem)\b"),
        ("aufgeblähtes verb", r"\b(stellt|stellen|stellte) [^.]{0,90}?\bdar\b|\bspielt(en)? eine (entscheidende|zentrale|wichtige|maßgebliche) rolle|\bverfügt über|\bzum einsatz (bringen|kommen)|\b(unterstreicht|verdeutlicht)\b|\beintauchen\b"),
        ("nominalstil", r"\b(erfolgt(e)? (die|eine|der|ein)|(die|eine) (durchführung|umsetzung|implementierung|realisierung) (der|des|von)|in die wege geleitet)\b"),
        ("buzzword", r"\b(landschaft|nahtlos(e|en|er)?|ganzheitlich(e|en|er)?|zukunftsweisend(e|en|er)?|mehrwert|potenziale? (heben|entfalten)|maßgeblich(e|en)?|essenziell(e|en)?|meilenstein|schnelllebigen welt|auf ein neues level)\b"),
        ("verstärker", r"\b(wirklich|absolut|enorm|unglaublich|äußerst|zutiefst)\b"),
        ("vage quelle", r"\b(experten (sagen|sind sich einig)|studien (zeigen|belegen)|viele sind sich einig)\b"),
    ],
}

DASH = re.compile(r"\s[—–]\s|—")
DE_HINTS = re.compile(r"\b(und|der|die|das|nicht|ist|sind|wir|mit|für|auch|sich)\b", re.I)
EN_HINTS = re.compile(r"\b(and|the|is|are|not|with|for|also|we|this|that|it)\b", re.I)


def detect_lang(text: str) -> str:
    return "de" if len(DE_HINTS.findall(text)) >= len(EN_HINTS.findall(text)) else "en"


def long_sentences(text: str, limit: int):
    for s in re.split(r"(?<=[.!?])\s+", text):
        words = s.split()
        if len(words) > limit:
            yield len(words), " ".join(words[:12]) + " …"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="text file, or - for stdin")
    ap.add_argument("--lang", choices=["de", "en", "auto"], default="auto")
    ap.add_argument("--long", type=int, default=30, help="flag sentences longer than N words (default 30)")
    args = ap.parse_args()

    text = sys.stdin.read() if args.file == "-" else open(args.file, encoding="utf-8").read()
    lang = detect_lang(text) if args.lang == "auto" else args.lang
    compiled = [(cat, re.compile(rx, re.I)) for cat, rx in PATTERNS[lang]]

    counts: Counter[str] = Counter()
    print(f"language: {lang}")
    for n, line in enumerate(text.splitlines(), 1):
        for cat, rx in compiled:
            for m in rx.finditer(line):
                counts[cat] += 1
                print(f"{n:>4}  {cat:<18} {m.group(0).strip()}")
        dashes = len(DASH.findall(line))
        if dashes:
            counts["dash"] += dashes

    longs = list(long_sentences(text, args.long))
    for words, start in longs:
        counts["long sentence"] += 1
        print(f"   -  long sentence ({words} words): {start}")

    words = max(len(text.split()), 1)
    print("\nsummary:", ", ".join(f"{k} {v}" for k, v in counts.most_common()) or "no hits")
    print(f"dashes per 100 words: {100 * counts['dash'] / words:.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
