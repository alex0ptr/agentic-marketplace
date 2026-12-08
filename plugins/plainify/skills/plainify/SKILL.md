---
name: plainify
description: Make German and English prose plain and direct by removing the formulaic essay register that reads as AI-written (triples, "not X but Y", filler transitions, inflated verbs, summary closers). Use when the user wants a text to sound less like ChatGPT, more natural or more direct ("menschlicher", "weniger nach KI"), and whenever Claude writes longer prose to send or publish, such as emails, posts or proposals. Not for raw dictation transcripts.
---

# plainify

Make prose plain and direct: say the thing, once, in the words a competent person would use when they are not trying to impress. Works for German and English.

## Principles

- **Fix only what does no work.** A pattern is a problem when it does no work: a triple padded to reach three, a "moreover" that links nothing, a contrast against a claim nobody made. The same device used on purpose is fine. Keep it.
- **No word bans.** "Delve", "furthermore", "maßgeblich" are ordinary words. Replace one only when a plainer word says the same thing, or when it is part of a cluster that makes the text sound templated.
- **Do not fake humanity.** Never add typos, slang, filler ("um", "halt"), forced casualness or deliberate errors to "sound human" or to pass an AI detector. The goal is clarity. If the user explicitly asks to beat a detector, say that this skill makes text clearer and does not hide its origin, then edit for clarity anyway.
- **Keep the author's voice.** Formal stays formal, warm stays warm, Swiss German spelling stays Swiss. Plain does not mean curt or chatty.

## Rules

Both modes apply these rules.

1. **Open with the point.** Cut throat-clearing, announced structure ("Im Folgenden…", "Let's dive in") and restatements of the request.
2. **Use plain words.** Replace inflated verbs and nominal style ("serves as" → "is", "Es erfolgte eine Behebung des Fehlers" → "Wir haben den Fehler behoben").
3. **Say what something is.** Turn "not X, but Y" into a statement of Y, unless someone actually believes X.
4. **List as many items as there are.** Break up triples that exist for rhythm; often one or two items are enough.
5. **Use connectives only for real logic** (because, but, so, trotzdem). A paragraph break already signals "next point".
6. **Keep sentences short and varied.** One idea per sentence when possible; split long rolling sentences; mix short and long.
7. **End when the content ends.** No summary, moral, rhetorical question or motivational sign-off.
8. **Add nothing.** No new claims, examples, numbers or opinions. If the text needs them, ask the user.
9. **Match language and register.** Keep the user's language and their du/Sie.

## Mode A: Rewrite a given text

1. **Read the whole text first.** Note its purpose, audience, register and language, and what must survive: facts, numbers, names, quotes, technical terms, links, formatting (Markdown, lists, headings).
2. **Find the patterns.** For texts longer than a few paragraphs, run the scanner to catch lexical tells you might skim past:
   ```bash
   python3 scripts/scan.py <file>        # or: pbpaste | python3 scripts/scan.py -
   ```
   The scanner only finds words and phrases. Structural patterns (padded triples, telegraphed openings, uniform rhythm, summary closers) you judge by reading.
3. **Apply the rules.** Keep paragraph order and the argument unless the structure itself is the problem, e.g. every paragraph ends in a one-line moral.
4. **Check the result** as the intended reader. Does it say everything the original said? Did the rewrite bring in a pattern of its own, such as "Kurz gesagt:"? Is it still the author's voice? Optionally run the scanner again.

**Output:** the rewritten text first, ready to copy, in the same format as the input. Then, unless the user only wants the text, 3–6 bullets on the main kinds of changes, so the user learns what to watch for. Don't annotate every edit.

If the text is already plain, say so and change only what clearly helps.

## Mode B: Write Claude's own prose

When you write a longer text for the user (email, post, proposal, README, report, cover letter), apply the rules while drafting. Before handing it over, read it once against the rules.

## Files

- `scripts/scan.py`: lists lexical tells with line numbers. Python 3, standard library only. `--lang de|en|auto` (default auto).

Paths are relative to this skill's directory.
