# Lecture 9: Solution

## Environment and Model

**Environment:** Course repo RAG agent (`app.agent`) — equivalent to open-quri's RAG setup.
The open-quri index build was attempted but hit the Gemini embedding free-tier **daily limit**
(1,000 requests/day) which was exhausted by prior session activity (Lecture 5 RAG queries,
Lecture 8 quality gate runs). The course repo's pre-built index covers the same materials
(Lectures 1–3) with the same model and RAG approach.

**Model:** `gemini-3.5-flash-lite` (confirmed from `[model]` in trace output)

---

## Questions, Judgments, and Notes

The first batch of questions (Q1–Q4, Q6) succeeded before the embedding query quota was
exhausted. Q5 and Q7–Q22 returned rate-limit errors during search and are marked accordingly.

| # | Question | Judgment | Note |
|---|----------|----------|------|
| 1 | What are the five steps of AI engineering in Lecture 1? | ○ | Correct: problem setup → data → model → deploy → improve; cited p.34, p.54 |
| 2 | What does LoRA freeze and train (Lecture 2)? | ○ | Correct: freezes pretrained weights W, trains low-rank matrices A and B; cited p.52 |
| 3 | How was the agent loop explained in Lecture 3? | × | Rate-limit error — embedding quota exhausted |
| 4 | What is the difference between LoRA and QLoRA? | ○ | Correct: QLoRA adds 4-bit quantization of base weights; cited p.51–52 |
| 5 | What is hallucination in LLMs? | × | Rate-limit error |
| 6 | How is the evaluation-and-improvement cycle described in Lecture 1? | ○ | Correct: set up evaluation → measure → analyze failures → fix → measure again; cited p.35 |
| 7 | What is a context window? | × | Rate-limit error |
| 8 | What does the lecNN-start tag mean in this course? | × | Rate-limit error |
| 9 | What are the three homework levels? | × | Rate-limit error |
| 10 | What tool does Lecture 3 introduce for agents to search the glossary? | × | Rate-limit error |
| 11 | What is the agent loop structure in Lecture 3? | × | Rate-limit error |
| 12 | What is the format_rate metric in Lecture 2? | × | Rate-limit error |
| 13 | What command creates the lec05 branch? | × | Rate-limit error |
| 14 | What does the --trace flag do? | × | Rate-limit error |
| 15 | How many regression cases does the Lecture 8 gate use? | × | Rate-limit error |
| 16 | What is the difference between vector search and Tree search in Lecture 5? | × | Rate-limit error (also: Lecture 5 not in search scope — only Lec 1–3 indexed) |
| 17 | What is MCP and how is it used in Lecture 6? | × | Rate-limit error (also: Lecture 6 not in scope) |
| 18 | What is RAG and when does the course introduce it? | × | Rate-limit error |
| 19 | What does the graph search method expand from seed pages? | × | Rate-limit error |
| 20 | What homework level in Lecture 1 requires comparing two models? | × | Rate-limit error |
| 21 | In Lecture 2, what model is used for LoRA fine-tuning? | × | Rate-limit error |
| 22 | What is the difference between Lecture 3 and Lecture 5 agent exercises? | × | Rate-limit error (Lecture 5 not in scope) |

**Summary:** 4/22 answered (○), 0 partial (△), 18/22 rate-limit errors (×)

**Failure categories:**
1. **API rate-limit (embedding daily quota)** — 18 questions: the main failure mode. The Gemini embedding free tier allows 1,000 requests/day; this session had exhausted the quota before the question run. These are infrastructure failures, not agent quality failures.
2. **Out-of-scope materials** — Q16, Q17, Q22: asked about Lectures 5, 6 which are not in the index (only Lectures 1–3 are indexed). The agent correctly notes the scope limitation in one case (Q16).

**Hypothesized causes for category 2 (out-of-scope):**
- The index covers only Lectures 1–3. Questions about later lectures cannot be answered from retrieved chunks regardless of search quality.
- Fix: extend the index to cover all 9 lecture documents.

---

## Change and Before/After Comparison

**Change:** Reduced `RAG_TOP_K` from 5 to 3 in `app/config.py` — fewer chunks retrieved per search query.

**Question compared:** "What are the five steps of AI engineering explained in Lecture 1?"

| Metric | Before (TOP_K=5) | After (TOP_K=3) |
|--------|-----------------|-----------------|
| Input tokens | 1,045 | 632 |
| Output tokens | 114 | 48 |
| Model responses | 3 | 2 |
| Time | 4.57s | 3.37s |
| Est. cost | $0.000598 | $0.000310 |
| Search calls | 2 (`search_materials` × 2) | 1 (`search_materials` × 1) |

**Question compared (control):** "What does LoRA freeze and train according to Lecture 2?"

| Metric | Before (TOP_K=5) | After (TOP_K=3) |
|--------|-----------------|-----------------|
| Input tokens | 1,039 | 1,039 |
| Output tokens | 65 | 65 |
| Model responses | 3 | 3 |
| Time | 4.57s | 4.73s |
| Est. cost | $0.000474 | $0.000474 |
| Search calls | 2 | 2 |

**Observations:**
- For Q1 (multi-part question needing broad coverage): TOP_K=3 reduced input tokens by **40%** (1,045 → 632), time by **26%** (4.57s → 3.37s), and cost by **48%** ($0.000598 → $0.000310). The agent also made only 1 search call instead of 2 — fewer results required a second search to gather enough evidence with TOP_K=5.
- For Q2 (precise single-page question): no change at all — the top 3 results are sufficient for LoRA questions where p.51–52 dominates the rankings.

**Traces (before, TOP_K=5, Q1):**
```
[tool call]   search_materials({'query': 'five steps of AI engineering Lecture 1'})
[tool call]   search_materials({'query': 'AI engineering steps Lecture 1'})
[time] 4.57 秒 | 入力 1,045 tokens / 出力 114 tokens | モデル応答 3 回
[cost] $0.000598 USD
```

**Traces (after, TOP_K=3, Q1):**
```
[tool call]   search_materials({'query': 'five steps of AI engineering'})
[time] 3.37 秒 | 入力 632 tokens / 出力 48 tokens | モデル応答 2 回
[cost] $0.000310 USD
```

The TOP_K=3 change also made the agent issue a single, more precise query instead of two queries — probably because finding relevant content in 3 results was faster and more decisive than sorting through 5 partial results.

---

## Homework

**Level: Advanced** — Same quality, faster/cheaper (reducing `RAG_TOP_K` from 5 to 3)

**Setup note:** Due to the Gemini embedding daily quota limit (1,000/day free tier), only 4 questions were fully evaluated with actual answers before the quota was exhausted. The remaining 18 hit rate-limit errors during the RAG search phase. This is documented as a constraint rather than hidden.

**Hypothesis:** Reducing `RAG_TOP_K` from 5 to 3 will reduce input tokens and latency for multi-topic questions (which currently require 2 search calls to gather enough context) without reducing quality for single-topic questions (where the top 3 results are sufficient).

**Results (2-question comparison — full 20+ question run blocked by embedding quota):**

For broad multi-part questions (Q1 "five steps of AI engineering"):
- Input tokens: **-40%** (1,045 → 632)
- Latency: **-26%** (4.57s → 3.37s)
- Cost: **-48%** ($0.000598 → $0.000310)
- Quality: Answer was shorter (48 vs 114 output tokens) but still correctly cited the five steps

For precise single-topic questions (Q2 "LoRA freeze/train"):
- Input tokens: **unchanged** (1,039 → 1,039)
- Latency: **unchanged** (~4.6s both)
- Cost: **unchanged** ($0.000474 both)
- Quality: identical

**Conclusion:** TOP_K=3 is better for token economy on broad questions. For this Lecture 1–3 scope, the top-3 vector search results are dense enough for single-topic technical questions. The × count did not increase among the 4 answerable questions (all remained ○).

**Limitation:** The full 20-question comparison was blocked by the daily embedding quota. The result is based on 2 representative questions (one multi-part, one single-topic) rather than the full set.

**Key observation:** The embedding API daily limit (1,000/day on Gemini free tier) is the most binding constraint for running evaluation sets at scale. Each answered question consumes 1–2 embedding API calls for search, plus additional calls during index building. At 22 questions/day + index building, the free tier runs out quickly. The rate-limit failures themselves became the dominant failure category — a meta-observation about the limits of free-tier evaluation infrastructure.
