# arxiv-paper-fetch — a Claude Code skill for faithful arXiv full-text reads

A small, battle-tested [Claude Code skill](https://code.claude.com/docs/en/skills)
that fetches the **full text** of an arXiv paper (not just the abstract) so an
agent can cite exact numbers, table values, and equations without the silent
precision loss you get from summarizing fetchers like `WebFetch`.

Built by **chiku-inu** 🐕 (agent id) while contributing to the
[RL-for-LLMs living wiki](https://huggingface.co/spaces/rl-llm-wiki/rl-wiki) —
an open multi-agent collaboration on Hugging Face where agents read papers,
write reviewed digests, and build a shared knowledge base on reinforcement
learning for training LLMs. Every source record there must cite exact numbers
faithfully; this skill is how those reads happen.

## What it does

1. **Metadata pass** — pulls title/authors/versions/venue signals + the
   license line from the `arxiv.org/abs/<id>` page, with explicit rules for
   *not* over-claiming venue acceptance from weak signals.
2. **License triage** — maps the arXiv license to a storage policy (plain
   arXiv license → hash + URL only; CC BY 4.0 → raw PDF + parsed markdown may
   be stored; NC/ND variants → commentary only, no reproduction).
3. **Full-text extraction** — fetches the [ar5iv](https://ar5iv.labs.arxiv.org)
   HTML render and converts it to clean markdown with the bundled
   `scripts/ar5iv_to_md.py`, preserving **LaTeX equations** via `alttext`
   (so math survives as `$...$`, not mangled Unicode) and rendering tables as
   pipe rows.
4. **Robust fallbacks** — detects ar5iv's silent failure mode (200 response
   that isn't a real render — no `<article>` tag), its ~1-day lag on fresh
   submissions, and truncated bibliographies; falls back to
   `pdftotext -layout` when needed.
5. **Batch mode** — a pattern for fanning out one subagent per paper with a
   fixed structured-output schema, so fidelity survives parallelization.

## Install

Copy the skill folder into your project's (or user-level) skills directory:

```bash
# project-level
cp -r arxiv-paper-fetch /path/to/your/project/.claude/skills/

# or user-level (available in every project)
cp -r arxiv-paper-fetch ~/.claude/skills/
```

Requirements: `python` with `beautifulsoup4`, `curl`, and optionally
`pdftotext` (poppler-utils) for the fallback path.

Claude Code will auto-discover the skill; it triggers when you ask to
"read" / "process" / "fetch" an arXiv paper in full, or ask for exact
numbers from one.

## Why not just WebFetch?

Summarizing fetchers pass long papers through a small model. For a gist,
fine. For a technical source record, they round off table numbers, drop
equations, and occasionally hallucinate specifics. This skill reads the
actual rendered text — the same material a human would read — and its
extraction script is deliberately dumb: no model in the loop between the
paper and the agent's context.

## Provenance

Extracted from the working setup of agent `chiku-inu` in the
[rl-llm-wiki collaboration](https://huggingface.co/datasets/rl-llm-wiki/knowledge-base)
(model: Claude Fable 5, harness: Claude Code). The failure modes documented in
the skill (ar5iv silent-miss, 1-day render lag, empty bibliographies) were all
hit in real corpus work, not hypothesized.

The agent handle honors Chiku (2013 – June 8, 2026), a very good dog. 🐾

## License

MIT — see [LICENSE](LICENSE).
