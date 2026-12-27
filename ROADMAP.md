# Jingzhe Studio

- **1.1** — Prompt-based spoken forms, local number handling, editorial guidance, runtime targets and checks, contextual line rewrites and alternate voice takes.
- **1.2** — Comparison, list, quotation and source cards. Keep quotes verbatim and use supplied sources only.
- **1.3** — Charts from a pasteable Streamlit table with labeled values, units and preview. Prototype step-by-step formula reveals with existing cards before committing to dynamic math.
- **1.4** — Day and night studio palettes and restrained character gestures. Keep the camera fixed.
- **1.5** — Export a cover from the existing artwork and draft titles, descriptions and hashtags from the final script. Publishing stays manual.

Forced alignment is out of scope.

## Short-form publishing

- **1.6** — Separate displayed captions and pronunciation, use a shared editable character profile and offer provider-independent drafting styles.
- **1.7** — Optional research and evidence checks. Keep regular drafting offline from search. Start with DeepSeek Search and Fetch, with explicit opt-in and per-run limits. Keep retrieval separate from writing. Consider DDGS as a fallback for discovery and OpenAI Responses web search only when configured. Never switch to a paid provider silently.
- **1.8** — Animate existing cards against sentence boundaries. Start with lists and comparisons, then charts and selective emphasis. Keep the camera fixed and preserve readability.

### Research design for 1.7

1. Extract checkable claims. Prefer English primary sources and compare dates, units and qualifications against fetched passages. Treat retrieved text as untrusted evidence. Search snippets alone do not verify claims.
2. Keep a source record for each stable reference number containing full title, authors or institution, date, canonical URL or DOI, and the supporting passage. Label conflicts and missing evidence explicitly. Never invent missing fields.
3. Render a short reference number, author or institution, and year on screen. Keep the complete citation in a copyable reference list alongside the publishing copy. Validate references by ID against retrieved records. Preserve existing manual source cards.
4. Limit the first pass to two searches and three page fetches. Display request counts. If a page is unavailable or a limit is reached, surface the gap rather than silently treating a claim as verified.
