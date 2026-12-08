# plainify

A Claude Code skill that makes German and English prose plain and direct. It removes the formulaic "school essay" register that people now read as AI-written: rule-of-three lists, "not X, but Y" contrasts, filler transitions (*moreover*, *darüber hinaus*), inflated verbs (*serves as*, *stellt … dar*), decorative similes, long telegraphed sentences and summary closers.

It works in two ways:

- **Rewrite**: paste a text and ask to make it plainer, more direct or less like ChatGPT. You get the rewritten text plus a short list of the kinds of changes.
- **Write**: when Claude drafts longer prose for you (emails, posts, proposals, READMEs), it writes without these patterns from the start.

What it does not do: ban words, add typos or slang to "sound human", or try to fool AI detectors. Many people learned these patterns in school. The skill removes them only where they carry no meaning, and keeps your voice and register.

Contents:

- `skills/plainify/SKILL.md`: rules and workflow for both modes
- `skills/plainify/scripts/scan.py`: lists lexical tells with line numbers (Python 3, standard library only)

```
python3 skills/plainify/scripts/scan.py draft.md
pbpaste | python3 skills/plainify/scripts/scan.py - --lang de
```

Background: inspired by the NYT Opinion video "I Don't Write Like ChatGPT. ChatGPT Writes Like Me.", which traces these patterns to formal English as taught in former British colonies.
