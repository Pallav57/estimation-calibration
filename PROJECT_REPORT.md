# Estimation Calibration Assistant — Project Report

**For:** Mentor review
**Date:** December 2026
**Repo:** `estimation-calibration` (6 commits, clean working tree)

---

## 1. Executive summary

The Estimation Calibration Assistant is a tool for Agile teams that compares a new
story's estimate against similar past stories, flags likely under- or over-estimation,
and explains the verdict with evidence — plus graph-based risk signals (dependencies,
blocker history, likely code impact, people to consult). It rolls results up into a
sprint-level commitment check and learns from completed stories.

**Final state:**

| Metric | Value |
|---|---|
| Test suite | **98 passed, 9 skipped** (Neo4j tests auto-skip without a database) |
| Sample scenarios | All 7 match the spec's reference expectations |
| Backtest winner | `same_points_median` — 0.88h MAE (honest finding, see §4.3) |
| Learning loop | Verified end-to-end: median 6h → 7h after learning one story |
| Dashboard | Streamlit, 3 tabs (Estimate / Sprint / Learning) |

The report's focus, as requested: **the issues faced during development and how each
was resolved** (§5).

---

## 2. Problem statement

Scrum teams systematically under-estimate. On this dataset, actual effort was
**above** the original estimate for 41 of 45 completed stories (overrun ratio
median **1.50×**, range 1.00–2.50×). The tool's job at sprint planning:

> Given a story and a proposed estimate in hours, tell me whether history agrees,
> show the evidence, state how confident the tool is, and warn about inherited
> risks — without replacing the team's judgment.

Design constraints (from the project spec):
- No LLM calls in product code — explanations are built from templates over retrieved data.
- `data/raw/` is read-only; everything derived goes to `data/processed/`.
- Estimates in hours; story points are secondary.
- Expertise output must be labelled "who to ask / pair with", never a performance judgment.

---

## 3. Solution overview

### 3.1 Architecture

```
data/raw (11 JSON files, 48 stories)
   │
   ▼  load_data.py           JSON → enriched pandas table (48 rows × 32 cols)
   │                         pr_count, files_changed, lines_changed, blocker_hours,
   │                         scope_revisions, worklog_hours, estimate_ratio, ...
   │
   ├─► similarity.py         TF-IDF + cosine over title/description/labels/
   │                         components/acceptance criteria → top-k neighbours
   │
   ├─► flagging.py           p25/median/p75 of neighbour ACTUAL hours
   │                         → flag + confidence + template explanation
   │
   ├─► graph layer           NetworkX (default) or Neo4j (optional), same interface
   │    graph_factory.py     picked by GRAPH_BACKEND env var
   │    ├─ dependency_risk   DEPENDS_ON up to 2 hops + inherited blockers
   │    ├─ blocker_history   blockers by shared label/component
   │    ├─ likely_files      files most touched by neighbours' PRs
   │    └─ experts           engineers by logged hours on neighbour stories
   │
   ├─► estimator.py          estimate_story() combines all of the above
   ├─► learning.py           completed stories → data/processed/learned_stories.json
   │                         → included in history + graph on next run
   ├─► sprint.py             committed vs evidence-adjusted hours + risk signal
   └─► backtest.py           leave-one-out evaluation vs two baselines

app/dashboard.py             Streamlit UI (Estimate / Sprint / Learning)
scripts/run_samples.py       runs all 7 sample scenarios, checks them against the spec
```

### 3.2 Data

48 stories, 43 PRs, 9 engineers, 2 teams, 14 sprints, 12 blockers, 12 story links,
57 PR reviews, ~120 worklog entries. **History set** = completed stories with
non-null actual hours = **45 stories** (story-126 is completed but has no actuals;
story-127 is in-progress; story-221 is todo).

### 3.3 Flagging rules

- proposed < p25 of neighbour actuals → `likely_under`; > p75 → `likely_over`; else `consistent`
- confidence `high`: ≥4 neighbours with similarity ≥ 0.25, top similarity ≥ 0.45,
  spread (p75−p25)/median ≤ 0.5
- confidence `medium`: ≥2 such neighbours, top similarity ≥ 0.30
- low confidence → flag becomes `insufficient_history` (refuses to guess)

### 3.4 Graph design

Nodes: Story, PR, File, Engineer, Team, Sprint, Component, Label, Blocker.
Relationships include `IMPLEMENTS`, `TOUCHES`, `AUTHORED`, `REVIEWED`, `LOGGED`,
`DEPENDS_ON`, `RELATES_TO`, `HAS_BLOCKER`, `IN_SPRINT`, `HAS_COMPONENT`, `HAS_LABEL`,
`OWNED_BY`. Both backends implement the same 6-function interface and pass the same
test file (Neo4j tests auto-skip when no database is reachable).

---

## 4. Results

### 4.1 Sample scenarios (spec §8)

| Scenario | Estimate | Flag | Confidence | Risk |
|---|---|---|---|---|
| estimation (caching) | 3h | likely_under | high | high |
| followup (cache per city) | 3h | likely_under | high | high |
| location-search | 4h | likely_under | high | high |
| risk (geocoding + cache) | 4h | likely_under | high | **high** (external-dependency blockers in history) |
| small-change | 2h | likely_under | medium | high |
| large-feature | 5h | consistent | medium | high |
| new-feature (churn ML) | 16h | **insufficient_history** | low | low |

All 7 match the reference expectations, including the two hard requirements:
risk = high for `scenario-risk`, and no confident verdict for `scenario-new-feature`.

### 4.2 Backtest (leave-one-out, n = 45)

| Predictor | MAE (hours) |
|---|---|
| neighbour_median (TF-IDF neighbours) | 2.39 |
| estimate × 1.5 (team's median overrun) | 1.01 |
| **same_points_median (same story points)** | **0.88** ⭐ |

Flag behaviour: the `likely_under` flag fired 25 times and caught
**21 of 41 true under-estimates** (~51%); `likely_over` fired twice (the dataset
contains no over-estimated stories, so that direction is untestable — §7).

### 4.3 Honest interpretation

**Story points beat text similarity on this dataset.** On 45 stories, similarity is
a weak predictor of hours; points carry most of the signal (points↔hours correlation
≈ 0.92). This is disclosed in the README rather than hidden. The tool's value
proposition is therefore not "predict better than your team's intuition" but:
**explainable warnings with evidence** (which stories, why), **risk context** the
team otherwise has to dig for, and a **confidence gate** that refuses to guess when
history is thin.

---

## 5. Issues faced during development and how they were resolved

This is the core of the report. Issues are grouped by category. Each one lists what
happened, why it mattered, and the resolution.

### 5.1 Data issues

**D1. The dataset is small and skewed.**
Only 45 usable history stories, and **every one of them ran over its estimate**
(overrun 1.0×–2.5×). The `likely_over` flag therefore has zero positive examples to
validate against.
*Resolution:* documented as a first-class limitation (README §Data Limitations,
spec §10). The flag logic still implements `likely_over` symmetrically, and the
backtest reports honestly that this direction is untestable. Low-confidence results
for rare story sizes are treated as *correct behaviour*, not a bug.

**D2. Data quirks that would silently corrupt the history set.**
story-126 is completed but has `actual_effort_hours: null`; story-127 is in-progress;
story-221 is todo. Naively filtering on `status == "completed"` would have included
a story with no actuals, producing NaN percentiles.
*Resolution:* the history set is strictly `completed AND actual_effort_hours NOT NULL`,
and the quirks are pinned by unit tests (`test_story_126_no_actual_hours`,
`test_story_127_in_progress`, `test_story_221_todo`) so any future data change that
breaks an assumption fails loudly.

**D3. Cross-file consistency had to be earned, not assumed.**
Worklog hours per story were expected to sum exactly to `actual_effort_hours`.
*Resolution:* turned that expectation into a test
(`test_worklog_hours_equals_actual`). It passed — which also validated the
enrichment joins (PR counts, blocker hours, revision counts) before anything built
on top of them.

**D4. The backtest result threatened the core hypothesis.**
TF-IDF neighbour median (2.39h MAE) was *worse* than the trivial baselines.
*Resolution:* instead of tuning similarity until it "won", the result was kept and
disclosed (README, report, presentation slide 13). The spec explicitly anticipated
this ("Story points may beat similarity on this small dataset. That is a valid
finding, not a failure"). This shaped the final positioning in §4.3.

### 5.2 Architecture and design issues

**A1. LLM-generated explanations broke a hard rule.**
An early version generated explanation text with an LLM service, violating the
project rule *"no LLM calls in product code; explanations are built from templates
using retrieved data; never invent numbers."*
*Resolution (spec step 15):* the LLM service was removed from `src/` entirely
(moved to `extras/`, unused by the product). Explanations are now pure templates
filled with retrieved values, e.g. *"Estimate of 3h looks low. 5 similar stories took
a median of 7h (range 6 to 8h). Closest match: PROP-109 (similarity 0.45)."* Every
number in an explanation is a value read from the data.

**A2. Two graph backends, one must be optional.**
Neo4j is a Docker service that wasn't running during development, but the spec
requires both backends to pass the *same* tests.
*Resolution:* a factory (`graph_factory.py`) selects the backend; the Neo4j test
file mirrors the NetworkX test file and **auto-skips when the database is
unreachable** (connection check before tests). The NetworkX backend is the default,
so the whole product and test suite work with zero external services.

**A3. Risk of circular imports across the learning/similarity/estimator wiring.**
The learning loop needs to feed *both* the similarity history set and the graph,
and the estimator consumes both — a naive import layout creates cycles.
*Resolution:* one-directional imports only: `learning` → `load_data`/`graph_*`,
`similarity` → `learning` (for `add_learned_stories_to_history`), `estimator` →
`similarity`/`flagging`/`learning`. No module imports back upstream. The local
import inside `load_history_set()` keeps the coupling at a single, obvious point.

**A4. Test state pollution through the learning loop.**
`learn_from_completed` writes `data/processed/learned_stories.json`, which
`load_history_set()` reads. Tests that learn a story left the file behind and would
have inflated the history set (45 → 46) for later tests, breaking the
`len(history) == 45` assertions in a confusing, order-dependent way.
*Resolution:* every learning test cleans up (helper + `try/finally` in the
acceptance test), so the history count is deterministic regardless of test order.

### 5.3 Bugs found in review — the learning loop did not actually work

This was the most important issue in the project, and it's the reason the review
process existed. **The feature had "passing" unit tests yet did nothing observable.**

**B1. Spec §7.6 acceptance test failed end-to-end.**
The spec requires: after learning PROP-127 (actual 8h), running
`scenario-followup` must list PROP-127 among the nearest neighbours and the
neighbour median must not decrease. Running it: *nothing changed.*

Three root causes, none of which any single unit test covered:

| # | Root cause | Effect |
|---|---|---|
| 1 | `similarity.load_history_set()` never included learned stories | the similarity model never saw PROP-127 |
| 2 | `learn_from_completed` built a **throwaway** `NetworkXGraph()`, added the story to it, and discarded it | the estimator's graph never saw it either |
| 3 | the story dict passed to `add_completed_story` was still the raw copy with `actual_effort_hours: null` | even the throwaway graph stored the wrong value |

*Resolution:*
- Learned stories persist to `data/processed/learned_stories.json` (never `data/raw`).
- `load_history_set()` now merges learned stories in (with dedup so an already-completed
  story is never double-counted).
- New `apply_learned_stories_to_graph()`: rebuilds the learned story with its **real**
  actual hours and completed status, then calls `add_completed_story` (idempotent —
  node attributes merge, no duplicates). The estimator's shared graph applies learned
  stories on every call, so the graph is always current.
- The acceptance test from the spec is now a real test in `test_learning.py`.

*Verification (live):* before learning, follow-up median = 6.0h, PROP-127 absent;
after learning, PROP-127 is the **top neighbour** and the median = 7.0h.

**B2. The dashboard was making a false claim.**
The Learning tab said "This helps improve future estimates by including it in the
similarity search" — untrue while B1 existed. A mentor clicking "Learn" and seeing
no change would have lost confidence in the whole project.
*Resolution (frontend polish):* the Learning tab now computes the follow-up estimate
**before and after** learning and shows both side by side (flag, median, top
neighbours, with the learned story highlighted ✅), plus a Reset button so the demo
can be repeated. The UI only claims what the pipeline actually does.

### 5.4 Bugs found in review — backend configuration and correctness

**B3. `GRAPH_BACKEND` environment variable was ignored.**
The spec says the factory picks the backend from the env var, and the README tells
users to set `GRAPH_BACKEND=neo4j`. In reality the factory imported a hardcoded
constant from `config.py` — the env var did nothing. Notably, an earlier step's
progress note *claimed* this worked; the review caught that the claim was wrong.
*Resolution:* `graph_factory._resolve_backend()` reads
`os.environ.get('GRAPH_BACKEND', <config default>)`. The formerly empty
`test_graph_factory.py` (it was a literal `# TODO` stub) now has 8 tests using
`monkeypatch` to verify default, override, case-insensitivity, and the
unknown-backend error path.

**B4. Cypher query injection in the Neo4j backend.**
`blocker_history` built its query by interpolating labels/components straight into
the Cypher text (f-string). These values come from user input in the dashboard —
a label containing a quote could corrupt or inject the query.
*Resolution:* fully parameterized: `WHERE ANY(l IN $labels WHERE l IN s.labels) OR
ANY(c IN $components WHERE c IN s.components)`. Also fixed a silent semantic
mismatch: with no labels/components, Neo4j matched *all* stories while NetworkX
matched none — now both return an empty result.

**B5. The `REVIEWED` relationship was missing, with dead code left in place.**
Spec §6.2 defines `(Engineer)-[:REVIEWED {state}]->(PR)`, but `pr_reviews.json` was
never loaded and the NetworkX builder contained a dead loop with the comment
*"This won't work, need to use a different approach."*
*Resolution:* `load_all_data()` now loads `pr_reviews.json` (count pinned at 57 by
a test); both backends build `REVIEWED` edges with the review state. Dead code deleted.

**B6. `dependency_risk` did not actually limit to 2 hops.**
The NetworkX implementation used `nx.descendants` (walks **all** depths, and all
story-to-story edge types including `RELATES_TO`, which is not a dependency), with a
comment claiming "Limit to 2 hops" above a line that only truncated the list to 20
items.
*Resolution:* explicit breadth-first traversal that follows **only `DEPENDS_ON`
edges for at most 2 levels** — matching the spec exactly. The existing test
(story-125 → story-204 dependency) still passes.

**B7. Neo4j `experts()` silently dropped engineers.**
The Cypher used an inner join on `AUTHORED`, so an engineer who logged hours on the
neighbour stories but never authored a PR would vanish from the results —
inconsistent with the NetworkX backend and wrong for the "who to ask" purpose.
*Resolution:* `OPTIONAL MATCH` on authored PRs; both backends now return the same
shape (and the same people) for the same input.

**B8. A backtest statistic computed the wrong thing.**
The spec asks for "how often flag = likely_under **when actual > estimate**". The
code instead reported a meaningless conditional
(`under_flag_count if over_flag_count > 0 else 0`).
*Resolution:* the evaluation now tracks true under-estimates (actual > original
estimate) and reports the catch rate: **21/41 (~51%)**. This number is in the
backtest output and this report.

### 5.5 Code-quality and documentation issues

**C1. Dead code and stale comments.**
A re-read of a story id that was already resolved (`estimator.py`), the dead review
loop (B5), and the misleading "2 hops" comment (B6) were all removed or corrected.
Rule adopted: if a comment describes behaviour the code doesn't perform, the *code*
is the bug.

**C2. Documentation that disagreed with the code.**
- `MENTOR_PRESENTATION.md` said "87/87 tests"; the suite had grown to 98 passed +
  9 skipped, and the per-file breakdown was stale.
- The README's usage example (`from estimator import estimate_story`) would not run
  as written — `src/` isn't on the path.
*Resolution:* regenerated all counts from an actual test run; README example now
shows the required `sys.path` line. The spec's progress log records the fix under
step 16.

**C3. The project was never committed.**
The entire codebase (all of `src/`, `tests/`, `app/`, `docs/`) existed only in the
working tree — one commit ("Set up project folders and raw data") covered the raw
data and nothing else. Any crash or bad edit would have lost the whole project.
*Resolution:* committed in six logical chunks following the build order
(data → similarity/flagging → graph → pipeline → dashboard → docs). `.gitignore`
already cleanly separates personal study notes and local launcher scripts
(gitignored) from project code (committed).

### 5.6 Environment and tooling issues

**E1. Windows/PowerShell specifics.**
The spec targets a `.venv` + PowerShell workflow. Path handling uses `pathlib`
everywhere (per spec) so nothing breaks on Windows; test invocations use
`python -m pytest`. Git emits CRLF line-ending warnings on every commit on this
machine — cosmetic only, no action needed.

**E2. Neo4j not available during development.**
Rather than blocking on Docker, the auto-skip pattern (A2) made the Neo4j backend
*developable but not required*: it's written against the same interface and the same
tests, and can be verified later by running Neo4j and setting
`GRAPH_BACKEND=neo4j` — at which point the skipped tests run and must pass.

---

## 6. Development process

- **Spec-driven, one step at a time.** 15 build steps in `docs/PROJECT_SPEC.md`,
  each with its own prompt, deliverables, and check. Progress is logged in the spec
  itself, including the two "repair" steps (15 and 16) where review findings were
  fixed.
- **Tests per module from day one.** 11 test files, 107 tests total. Known data
  facts (48 stories, 42 with PRs, worklog sums, the three status quirks) are pinned
  by tests so data assumptions fail loudly.
- **Milestone verification.** `scripts/run_samples.py` runs all 7 reference
  scenarios and prints a pass/fail comparison against the spec at every stage —
  the first working milestone (step 5) predated the graph entirely.
- **Review before handoff.** The mentor-review review pass (§5.3–5.5) is what caught
  the learning-loop failure: unit tests were green, but the *spec's acceptance test*
  was not. The lesson: test the acceptance criteria, not just the units.

---

## 7. Honest limitations (as documented in the README)

1. **45 history stories is small.** Statistics for rare story sizes (1 or 8 points)
   are thin; low-confidence results are expected and correct.
2. **No over-estimated stories exist in the dataset**, so the `likely_over`
   direction cannot be validated. It is implemented, unit-tested on synthetic
   neighbour lists, and flagged as unvalidated on real data.
3. **Plain TF-IDF can return weak neighbours** for short stories. The similarity
   score is always shown next to each neighbour, and the confidence gate converts
   weak evidence into `insufficient_history` instead of a false verdict.
4. **Graph signals are explanatory in v1.** They warn and contextualize; they do not
   change the numeric flag (neighbour actuals already include blocked time — adding
   it again would double count).
5. **Sprint-level confidence is low by construction** (6–7 sprints per team) and the
   UI says so.
6. **Similarity is a weaker predictor than story points on this dataset** (§4.3) —
   disclosed, not papered over.

---

## 8. How to verify (reproduce everything)

```powershell
.venv\Scripts\Activate.ps1

python -m pytest tests/ -v        # 98 passed, 9 skipped (Neo4j)
python scripts/run_samples.py     # all 7 scenarios match spec section 8
streamlit run app/dashboard.py    # UI on http://localhost:8501
```

The learning-loop acceptance test is self-contained:
`python -m pytest tests/test_learning.py::TestLearningLoopAcceptance -v`.

---

## 9. Lessons learned

1. **Passing unit tests ≠ working feature.** The learning loop had green tests and
   did nothing. The fix that mattered was writing the spec's *acceptance test* as a
   test.
2. **Trust but verify progress notes.** An earlier step claimed the backend switch
   worked; the env var was never read. Running the system with the setting changed
   caught it in minutes.
3. **Templates beat LLMs for explainable tools** (when the rule is "never invent
   numbers"). Every number in an output should be traceable to a data field.
4. **Honest limitations are a feature.** Disclosing that story points beat the
   similarity model — and designing the tool around evidence and confidence rather
   than a false accuracy claim — made the results defensible.
5. **Commit as you go.** Finding an entire uncommitted codebase in a review is the
   most avoidable risk in this project.
6. **The graph's value is context, not prediction.** Dependency/blocker/expert
   signals answer questions a similarity model can't ("what risks does this story
   inherit?"), and the backtest supports keeping them explanatory in v1.

---

## 10. Future work

1. **Hybrid similarity score** (0.7 × cosine + 0.3 × Jaccard on labels/components)
   — spec'd as optional; keep only if the backtest improves.
2. **Verify the Neo4j backend live** (Docker or Neo4j Desktop, then
   `GRAPH_BACKEND=neo4j` and re-run the suite and `run_samples.py` — output must
   match NetworkX).
3. **Bigger dataset** to validate the `likely_over` direction and improve the
   similarity signal (the current dataset structurally cannot).
4. **Regression model** (hours ~ points + PR size + blockers) as a fourth
   backtest predictor.
5. **Time-aware weighting** of history (recent sprints weighted more heavily).
6. **Estimation-drift tracking** over time to show the team whether calibration is
   improving sprint over sprint.

---

## Appendix A — File map (committed)

```
estimation-calibration/
├── README.md                    # overview, usage, backtest results, limitations
├── requirements.txt             # pandas, numpy, scikit-learn, networkx, neo4j, streamlit, pytest
├── AGENTS.md                    # repo conventions for AI-assisted development
├── docs/PROJECT_SPEC.md         # single source of truth + progress log (steps 1–16)
├── data/raw/                    # 11 source JSON files (read-only, committed)
├── data/processed/              # generated (gitignored): enriched CSV, learned stories
├── src/
│   ├── config.py                # paths, thresholds, defaults
│   ├── load_data.py             # JSON → enriched DataFrame (48 × 32)
│   ├── similarity.py            # TF-IDF + cosine, history set (incl. learned stories)
│   ├── flagging.py              # percentiles, flag, confidence, template explanation
│   ├── graph_base.py            # the 6-function graph interface
│   ├── graph_networkx.py        # in-memory backend (default)
│   ├── graph_neo4j.py           # Cypher backend (optional, parameterized queries)
│   ├── graph_factory.py         # picks backend from GRAPH_BACKEND env var
│   ├── estimator.py             # estimate_story(): combines everything
│   ├── learning.py              # persistence + history/graph integration
│   ├── sprint.py                # sprint commitment analysis
│   └── backtest.py              # leave-one-out evaluation + baselines
├── scripts/run_samples.py       # all 7 scenarios vs spec section 8
├── app/dashboard.py             # Streamlit UI (3 tabs)
└── tests/                       # 11 files, 107 tests (98 pass, 9 auto-skip)
```

## Appendix B — Test suite breakdown

| File | Tests | Covers |
|---|---|---|
| test_load_data.py | 14 | loading, counts, enrichment, data quirks |
| test_similarity.py | 12 | text building, TF-IDF fit, neighbour quality, exclusions |
| test_flagging.py | 21 | percentiles, all flags, all confidence levels, boundaries |
| test_graph.py | 9 | node counts, dependency risk, blockers, files, experts |
| test_graph_factory.py | 8 | env-var selection, defaults, error paths |
| test_graph_neo4j.py | 9 | mirrors test_graph.py, auto-skips without Neo4j |
| test_estimator.py | 9 | full-pipeline results, risk, self-exclusion |
| test_learning.py | 7 | persistence, raw-directory safety, **spec §7.6 acceptance test** |
| test_sprint.py | 9 | sprint selection, signal logic, empty sprints |
| test_backtest.py | 7 | structure, MAE sanity, winner reporting |
| test_dashboard.py | 2 | UI structure |
