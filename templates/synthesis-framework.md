# Cross-Model Research Synthesis: {{TOPIC}}

You have {{NUM_MODELS}} research reports on the same topic, each produced by a different AI model.
Your job is to extract signal from noise — identify where models agree (high-confidence findings),
where they diverge (areas needing human judgment), and where any model surfaced something unique.

## Source Reports
{{MODEL_LIST_WITH_FILENAMES}}

## Analysis Framework

### 1. Consensus Map
Identify claims where 3+ models independently converge. Rate each:
- **Unanimous** (all models agree)
- **Strong** (all but one agree)
- **Majority with dissent** (majority agrees, one actively disagrees)

### 2. Divergence Analysis
Where do models meaningfully disagree? For each divergence:
- State the disagreement
- Summarize each model's position
- Assess: genuine analytical disagreement or different source quality?
- Flag which divergences matter most for the decision

### 3. Unique Contributions
What did each model surface that others missed? For each:
- Which model found it
- What the finding is
- Assessment: genuinely valuable or filler?

### 4. Scoring Reconciliation (if applicable)
If models produced numerical scores, build a reconciled table showing ranges,
medians, and flags where spread >= 2 points.

### 5. Source Quality Assessment
Rank the reports from most to least rigorous based on:
- Recency of sources cited
- Source quality (official docs vs. affiliate content vs. anecdotes)
- Traceability of claims
- Completeness of coverage

### 6. Decision-Ready Summary
Synthesize into actionable tiers:
- **Tier 1 (recommended)**: High consensus, strong scores
- **Tier 2 (viable alternative)**: Solid with known tradeoffs
- **Tier 3 (situational)**: Only under specific conditions
- **Tier 4 (avoid)**: Consensus red flags

### 7. Open Questions
What can't be resolved from the research alone?

---

## Full Reports

{{RESULTS}}
