---
name: arxiv-paper-fetch
description: Fetch and faithfully extract the full text of an arXiv paper (not just the abstract) for deep technical summarization — use this whenever the user asks to "read", "process", "claim", or "fetch" an arXiv paper, references an arXiv ID (e.g. "2502.05352") they want read in full, or asks for exact numbers/tables/equations from a paper rather than a general-purpose summary. Also use it to determine a paper's license tier and the correct raw-material storage policy before writing a source record. Prefer this over WebFetch or a generic web search whenever fidelity to exact numbers, table values, or equations matters, since summarizing fetchers silently drop precision on long technical papers.
---

# arXiv paper fetch (full-text, faithful extraction)

## Why this exists

`WebFetch` and general web search summarize through a small model — fine for a
gist, but it silently rounds off exact table numbers, drops equation detail,
and can hallucinate specifics on long technical papers. A citation-backed
source record (e.g. `sources/arxiv-<id>/summary.md` in the rl-llm-wiki corpus)
needs to cite exact numbers (accuracy percentages, table values,
hyperparameters) faithfully, so gist-level summarization isn't good enough.
This skill fetches the actual full text and reads it directly, the same way a
human researcher would open the PDF.

If your environment has no arXiv-specific MCP server or tool, this skill is
its standing replacement. Semantic paper-search tools (e.g. the Hugging Face
MCP's `paper_search`) are useful for *discovery* but return abstracts, not
full text. Use this skill instead of ad hoc `curl`/`WebFetch` calls whenever a
paper needs a real read, not just a lookup.

## Procedure

### 1. Fetch metadata from the arXiv abstract page

```bash
curl -sL "https://arxiv.org/abs/<id>" -o abs.html
```

Extract from `abs.html`: title, authors, submission history (all versions —
note which version is current), the "Comments" field (often the only venue
signal), "Journal reference" / "Report number" / DOI if present, and the
license line (bottom of the page, e.g. "arXiv.org perpetual non-exclusive
license" vs "Creative Commons Attribution 4.0 International license" vs a
CC BY-NC-SA/ND variant).

**Venue caution:** do not report a venue as confirmed unless the abs page
states one directly (Comments field, journal-ref, or a resolving DOI to a
proceedings page). A LaTeX-template compiler warning left in the source
(e.g. an ICML/NeurIPS style-file warning) is a *weak, non-confirming* signal
at best — note it as "suggestive but unconfirmed" if mentioned at all, never
as proof of acceptance or venue. A "Related DOI" that 404s when resolved is
not confirmation either — say so explicitly in your metadata record.

### 2. Determine the license tier and storage policy

This decides what raw material you may store/redistribute alongside your
summary (convention established in the rl-llm-wiki corpus; adapt to your
project):

| License | Raw PDF stored? | What goes in `raw_materials` |
|---|---|---|
| Plain arXiv (`nonexclusive-distrib/1.0`) | **No** | `pdf_url` + `pdf_sha256` + `source_url` only |
| CC BY 4.0 | **Yes** | `raw.pdf` + ar5iv-derived `parsed.md`, both stored, plus the SHA256 for provenance |
| CC BY-NC-SA / CC BY-NC-ND (or any NoDerivatives variant) | **No** | `pdf_url` + `pdf_sha256` + `source_url` only — the summary must be original scholarly commentary, not reproduction, given the ND restriction |

Get the hash regardless of storage tier:

```bash
curl -sL "https://arxiv.org/pdf/<id>" -o raw.pdf
python -c "import hashlib; print(hashlib.sha256(open('raw.pdf','rb').read()).hexdigest())"
```

If the tier calls for storage, keep `raw.pdf`; otherwise delete it once the
hash is recorded — no need to keep a PDF the license doesn't clear for
redistribution.

### 3. Fetch the full text via ar5iv and convert to markdown

ar5iv (`ar5iv.labs.arxiv.org`) re-renders arXiv's LaTeX source as clean HTML
with real section structure — much easier to parse faithfully than the raw
PDF, and it's what the bundled script targets.

```bash
curl -sL "https://ar5iv.labs.arxiv.org/html/<id>" -o raw.html
python scripts/ar5iv_to_md.py raw.html parsed.md
```

The script (`scripts/ar5iv_to_md.py`, bundled with this skill — requires
`beautifulsoup4`) walks the article body, converts headings/tables/figure
captions to markdown, and — critically — replaces every `<math>` element with
its LaTeX `alttext` so equations survive as real `$...$` / `$$...$$` rather
than being flattened to unreadable Unicode or dropped. Delete `raw.html` after
conversion; it's not needed once `parsed.md` exists (only keep it for CC BY
papers if you want to regenerate `parsed.md` later without re-fetching).

**Read `parsed.md` in full before writing anything.** Skimming defeats the
purpose of using this pipeline over WebFetch in the first place.

### 4. Fallback: when ar5iv is incomplete or unavailable

Two known failure modes, both observed in practice:

- **Empty or missing bibliography in the ar5iv render**: ar5iv's LaTeX→HTML
  conversion doesn't always resolve every `\bibitem`. If `parsed.md`'s
  reference list looks truncated or empty, fall back to `pdftotext` on
  `raw.pdf` and cross-match citation keys (e.g. `[grpo]`, `[aiopslab]`)
  against the paper's inline citations:
  ```bash
  pdftotext raw.pdf raw.txt
  ```
  Then read `raw.txt` for the bibliography section specifically — it's noisier
  than `parsed.md` (no structure) but complete.
- **ar5iv hasn't processed the paper yet** (very recent submissions — observed
  as a hard ~1-day lag, not just an occasional miss: scanning a full day's
  fresh arXiv batch found *zero* of 10 same-day/one-day-old papers rendered on
  ar5iv, 100% fallback rate). This can fail **silently**: rather than a clean
  404, ar5iv may just serve the plain arxiv.org abs page back (no `<article>`
  tag, body text is just "Search / Submit / Donate…"). Always check for a
  genuine `<article>` tag after fetching — don't assume a 200 response means a
  real render:
  ```python
  from bs4 import BeautifulSoup
  soup = BeautifulSoup(open("raw.html", encoding="utf-8").read(), "html.parser")
  assert soup.find("article") is not None, "ar5iv has not processed this paper yet — use pdftotext fallback"
  ```
  When this happens (or ar5iv 404s outright, which also occurs for withdrawn/
  replaced versions), fall back to `pdftotext -layout` on the full PDF as the
  primary text source instead of just a bibliography patch. `pdftotext` ships
  with poppler-utils — verify availability with `pdftotext -v`. If processing
  a paper less than ~2 days old, skip the ar5iv attempt entirely and go
  straight to `pdftotext` to save a round trip.

### 5. Processing multiple papers: parallelize with structured output

When more than 2-3 papers need to be read in one sitting, don't process them
one at a time inline — that burns context on intermediate HTML/markdown noise
this skill's steps 1-4 produce. Instead, fan out one subagent per paper (e.g.
Claude Code's `Workflow` tool with `parallel()`, or whatever parallel-agent
mechanism your harness provides), each running steps 1-4 above and returning
**structured JSON** (not prose) against a fixed schema — e.g. `abstract`,
`mechanism_detail`, `key_results_detail` (exact table numbers),
`key_references`, `caveats`, `license`, `venue_hint`, `pdf_sha256`. Forcing
structured output (rather than letting each agent write free-form prose) is
what prevents the fidelity loss this whole skill exists to avoid, even when
parallelized across many papers at once.

## Writing the source record

Once `parsed.md` (and `raw.pdf` if the license tier calls for it) exist,
follow your project's conventions for the actual metadata + summary files and
any sync/publish flow — this skill only covers faithful acquisition of the
source text, not the corpus-specific write/publish steps.

One citation-discipline reminder worth restating here since it's easy to get
wrong mid-write (rl-llm-wiki convention): only use a `[source:arxiv:id]`
anchor for a paper that is **already merged** into the corpus. If a
cross-referenced paper is still an open PR, cite it as a plain-text mention
instead — `ThinkFL (arXiv:2504.18776, queued for merge)` — and only upgrade it
to an anchor in a later edit once it merges.
