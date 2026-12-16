# Estimation Calibration Assistant: Build Specification (v2, with Graph Database)

This file is the single source of truth for the project. It is written for an AI coding agent (OpenCode) and a junior developer who is learning. Read it fully before doing any task.

## Progress

- **Step 1: Setup** - Done ✓
  - Created folder structure (`src/`, `tests/`, `scripts/`, `app/`, `data/processed/`)
  - Created `requirements.txt` with dependencies
  - Created `src/config.py` with paths and thresholds
  - Created placeholder files for all modules
  - Installed pytest, networkx, neo4j

- **Step 2: Load and enrich the data** - Done ✓
  - Implemented `src/load_data.py` with all data loading functions
  - Enriched data includes: pr_count, files_changed, lines_changed, commit_count, review_comments, blocker_hours, blocker_count, blocker_categories, scope_revisions, estimate_revisions, worklog_hours, engineer_count, estimate_ratio
  - Created `tests/test_load_data.py` with 14 tests (all passing)
  - Output saved to `data/processed/stories_enriched.csv` (48 rows, 32 columns)
  - All known facts verified: 45 completed with actual hours, story-126 missing actual_hours, story-127 in_progress, story-221 todo

- **Step 3: Similarity search** - Done ✓
  - Implemented `src/similarity.py` with TF-IDF + cosine similarity
  - `find_similar()` returns top-k similar stories with all required fields
  - Created `tests/test_similarity.py` with 12 tests (all passing)
  - Verified: story-109 found for caching story, story-127 excluded
  - Created `scripts/run_samples.py` - all 7 scenarios pass expected results

- **Step 4: Flagging and confidence** - Done ✓
  - Implemented `src/flagging.py` with percentiles, flag determination, confidence levels
  - Confidence rules: high (4+ neighbors, top sim >= 0.45, spread <= 0.5), medium (2+ neighbors, top sim >= 0.30), low (else)
  - Returns 'insufficient_history' flag when confidence is low
  - Created `tests/test_flagging.py` with 21 tests (all passing)
  - Generated explanations follow template format

- **Step 5: Run sample scenarios (first working milestone)** - Done ✓
  - All 7 scenarios produce expected results matching Section 8

- **Step 6: Graph with NetworkX** - Done ✓
  - Implemented `src/graph_base.py` - interface definition
  - Implemented `src/graph_networkx.py` - NetworkX backend with all functions:
    - `build(data)` - creates nodes and relationships for all entity types
    - `dependency_risk(story_id)` - gets dependencies and blockers up to 2 hops
    - `blocker_history(labels, components)` - gets blocker statistics for matching stories
    - `likely_files(story_ids, top_n)` - gets files most often touched
    - `experts(story_ids, top_n)` - gets engineers ranked by hours
    - `add_completed_story(...)` - adds new completed stories
  - Created `tests/test_graph.py` with 9 tests (all passing)
  - Verified: 48 stories, 43 PRs, 9 engineers, 12 blockers

- **Step 7: Remaining graph functions** - Done ✓
  - All graph functions implemented in `graph_networkx.py`
  - `likely_files` correctly identifies files for caching stories
  - `experts` correctly ranks engineers (eng-001 first for caching stories)
  - `blocker_history` reports external_dependency for geocoding-api label

- **Step 8: Combine everything** - Done ✓
  - Implemented `src/estimator.py` with `estimate_story()` function
  - Combines similarity, flagging, and graph signals
  - Risk levels: high/medium/low based on external dependencies and blocker history
  - Returns all required fields as specified in Section 7.5
  - Created `tests/test_estimator.py` with 9 tests (all passing)

**Pipeline Verification:**
| Scenario | Flag | Confidence | Risk | Notes |
|----------|------|------------|------|-------|
| caching | likely_under | high | high | Top expert: Priya Raman |
| risk | likely_under | high | high | External dependency blockers detected |
| new-feature | insufficient_history | low | low | Insufficient similar history |
| small-change | likely_under | high | low | Small change, few blockers |

- **Step 9: Learning loop** - Done ✓
  - Implemented `src/learning.py` with `learn_from_completed()`
  - Saves to `data/processed/learned_stories.json` (never `data/raw`)
  - Adds stories to graph via `add_completed_story`
  - Created `tests/test_learning.py` with 6 tests (all passing)

- **Step 10: Sprint view** - Done ✓
  - Implemented `src/sprint.py` with `analyze_sprint()`
  - Calculates committed vs evidence-adjusted hours
  - Signals: risky/under_committed/realistic
  - Created `tests/test_sprint.py` with 7 tests (all passing)

- **Step 11: Backtest and baselines** - Done ✓
  - Implemented `src/backtest.py` with leave-one-out evaluation
  - Three predictors: neighbour_median, estimate_x_1_5, same_points_median
  - **Results:**
    - neighbour_median: 2.39h MAE
    - estimate_x_1_5: 1.01h MAE
    - **same_points_median: 0.88h MAE (WINNER)**
  - Created `tests/test_backtest.py` with 7 tests (all passing)

- **Step 12: Neo4j backend** - Done ✓
  - Implemented `src/graph_neo4j.py` with full Neo4j support
  - Cypher queries for all graph operations
  - `build()`, `dependency_risk()`, `blocker_history()`, `likely_files()`, `experts()`
  - `add_completed_story()` for learning loop integration
  - Factory pattern: `graph_factory.py` picks backend based on env var
  - Graph backend defaults to NetworkX; set `GRAPH_BACKEND=neo4j` in .env for production

- **Step 13: Streamlit dashboard** - Done ✓
  - Implemented `app/dashboard.py` with 3 tabs:
    - **Estimate**: analyze story, show flag, confidence, neighbours, risk, experts
    - **Sprint**: team sprint analysis with committed vs evidence-adjusted hours
    - **Learning**: submit completed story to improve future estimates
  - Created `tests/test_dashboard.py` (syntax test)
  - Run with: `streamlit run app/dashboard.py`

- **Step 14: README** - Done ✓
  - See `README.md` for installation and usage instructions

- **Step 15: Repair and verify** - Done ✓
  - Removed LLM integration from product code (hard rule: no LLM calls). `src/llm_service.py` moved to `extras/` (not used by the product, kept for reference)
  - `estimator.py` now uses `graph_factory` so `GRAPH_BACKEND=neo4j` works end to end
  - Fixed scope-creep note in `estimator.py` (reads `scope_revisions` from the enriched table)
  - Fixed `graph_neo4j.py`: Story nodes now carry `labels`/`components` properties, `HAS_COMPONENT`/`HAS_LABEL` relationships are created, and revision nodes are loaded so `_update_revisions()` works
  - Restored `scripts/run_samples.py` — all 7 scenarios match Section 8 (verified, including risk=high for scenario-risk and eng-001 top expert for scenario-estimation)
  - Restored `tests/test_graph_neo4j.py` — mirrors `test_graph.py`, auto-skips when Neo4j is not reachable
  - Full suite: 89 passed, 9 skipped (Neo4j not running)

- **Step 16: Polish and review fixes** - Done ✓
  - **Learning loop now works end to end** (Section 7.6 acceptance test now passes):
    - `similarity.load_history_set()` includes learned stories (via `add_learned_stories_to_history`, with dedup)
    - `estimator.get_graph()` applies learned stories to the shared graph on every call (idempotent)
    - `learn_from_completed` no longer builds a throwaway graph; the learned actual hours reach the graph node via `apply_learned_stories_to_graph`
    - Verified: after learning PROP-127 (8h), scenario-followup lists story-127 among neighbours and the median rises 6.0h → 7.0h
  - `GRAPH_BACKEND` env var is now actually read by `graph_factory.py` (was hardcoded to the config default)
  - Implemented `tests/test_graph_factory.py` (was an empty TODO stub)
  - `graph_neo4j.blocker_history` now passes labels/components as Cypher parameters (was string interpolation — query injection risk); empty-input behaviour now matches the NetworkX backend
  - `graph_neo4j.experts` uses OPTIONAL MATCH so engineers who logged hours but never authored a PR are included
  - Built the `REVIEWED` relationship from `pr_reviews.json` in both backends (was missing; NetworkX had a dead code block)
  - `NetworkXGraph.dependency_risk` now really follows only DEPENDS_ON edges for at most 2 hops (was all depths, all story-to-story edges)
  - `backtest.py` flag statistics fixed: reports how often flag=likely_under catches true under-estimates (actual > estimate)
  - Removed dead code in `estimator.py`; README usage example fixed (src/ on path)
  - Updated `MENTOR_PRESENTATION.md` test counts
  - Full suite: 98 passed, 9 skipped (Neo4j not running)

## 0. How to use this file

1. Save it as `docs/PROJECT_SPEC.md` in the project root.
2. `AGENTS.md` must contain: "Read docs/PROJECT_SPEC.md at the start of every session. Follow the build steps in order. Do one step at a time."
3. Start each work session with this prompt (Plan mode first, press Tab to switch modes):

   > Read @docs/PROJECT_SPEC.md fully. Tell me which build step we are on (check which files in src/ and tests/ already exist), then plan that step only. Do not start the next step.

4. For each step in Section 9, use the "Prompt" given there. Do not paste the whole spec as one prompt.

## 1. Project summary

The Estimation Calibration Assistant compares a new story's estimate with similar past stories and flags likely under- or over-estimation. It shows its evidence, reports a confidence level, and adds graph-based risk signals (dependencies, blocker history, likely code impact, relevant experts). It also rolls story results up into a sprint-level commitment check.

One-line summary: compare new work to similar past work, warn when the estimate disagrees with history, and explain why using text similarity plus a graph of how stories, code, people and blockers are connected.

Users: Scrum Masters and teams during sprint planning. The tool supports judgment; it never replaces it.

## 2. Hard rules for the agent

- Work on ONE build step at a time. Stop after each step and wait for the developer to run and review it.
- The developer is a beginner. After writing code, explain every file in simple language (what it does, why it exists).
- Never edit, move or delete anything in `data/raw/`. It is read-only source data.
- Never print or paste an entire JSON file into the chat. Use pandas (`df.head()`, `df.shape`, `df.describe()`) or targeted summaries.
- Use only these libraries: `pandas`, `numpy`, `scikit-learn`, `networkx`, `neo4j` (official Python driver), `streamlit`, `pytest`. Ask before adding anything else.
- Never hard-code secrets. Neo4j credentials come from environment variables. Never commit secrets.
- Estimates and actuals are in HOURS. Story points are secondary information.
- Write a test for every module. Run the tests and show the result before declaring a step done.
- Keep functions small, with type hints and a one-line docstring.
- Do not use any LLM calls inside the product code. Explanations are built from templates using retrieved data. Never invent numbers.
- Do not rank or judge individual engineers. Expertise output is for finding who to ask or pair with, and must be labelled that way.
- Run `git status` before finishing a step and tell the developer which files changed. Do not run `git commit` unless asked.

## 3. Environment (Windows PowerShell)

- Project root: `estimation-calibration`
- Python 3.12 in a virtual environment `.venv`. Activate: `.venv\Scripts\Activate.ps1`
- Run Python with `python` after activation. Run tests with `python -m pytest`.
- Already installed: pandas, scikit-learn, streamlit. To install in Step 1: `pip install pytest networkx neo4j`.
- Use `Path` from `pathlib` for file paths so code works on Windows.
- The LLM used by the coding agent is a company-hosted model. Product code must not depend on it.

## 4. Data reference

All files are in `data/raw/` as JSON arrays. Dataset is synthetic or curated sample data for a property-rental API (repo `impactiq/property-api`).

| File | Rows | Key fields |
|---|---|---|
| stories.json | 48 | id (story-101), jira_key (PROP-101), title, description, acceptance_criteria[], issue_type (story/bug/spike/task), category, labels[], components[], team_id, sprint_id, assignee_id, story_points, original_estimate_hours, actual_effort_hours, status, created_at, started_at, completed_at |
| pull_requests.json | 43 | id (pr-1), repo, pr_number, title ("PROP-101: ..."), author_id, created_at, merged_at, commit_count, review_comment_count, story_links[{story_id, link_source}], files[{id, file_path, change_type, additions, deletions}] |
| pr_reviews.json | 56 | id, pr_id, reviewer_id, state (approved/changes_requested), submitted_at |
| worklogs.json | about 120 | id, story_id, engineer_id, hours, logged_at |
| story_blockers.json | 12 | id, story_id, category, description, blocked_hours, reported_at, resolved_at |
| story_links.json | 12 | id, source_story_id, target_story_id, link_type (depends_on / relates_to), created_at |
| story_revisions.json | 19 | id, story_id, field_name (original_estimate_hours / story_points / acceptance_criteria), old_value, new_value, changed_at |
| sprints.json | 14 | id (team-backend-sprint-1), team_id, name, start_at, end_at |
| teams.json | 2 | id (team-backend, team-integrations), name, point_scale |
| engineers.json | 9 | id (eng-001), name, team_id, jira_id, github_username |
| samples.json | 9 scenarios | test scenarios with `input` (title, description, acceptance_criteria, issue_type, labels, components, team_id, existing_estimate_hours) |

### Known facts and quirks (verified)

- Story status: 46 completed, 1 in_progress (`story-127`), 1 todo (`story-221`). `story-126` is completed but has no `actual_effort_hours`.
- History set = completed stories with a non-null `actual_effort_hours` (45 stories). Exclude `story-127` when testing it.
- Worklog hours per story sums exactly to `actual_effort_hours`.
- Every PR is linked to exactly one story through the Jira key in the PR title (`link_source = pr_title`). 42 of 48 stories have a PR. Stories without PRs: story-203, 215, 124, 126, 127, 221. Many are spikes or tasks.
- In the data, actual hours are at or above the original estimate for every story with both values (ratio 1.0 to 2.5, median 1.5). The data has no over-estimated stories, so the "over" flag cannot be validated with it.
- Story points correlate strongly with actual hours (about 0.92). PR size (lines, files) correlates moderately (about 0.5 to 0.57).
- `samples.json` scenario `scenario-learning` refers to story `PROP-127`, which is `story-127` (jira_key). Treat `PROP-127` as the Jira key and `story-127` as the id.
- 35 distinct file paths across PRs. 12 blockers in categories: external_dependency (4), technical (4), environment (2), requirement_change (1), technical_debt (1).
- Some fields can be missing or null (for example, actual hours). Handle nulls without crashing.

## 5. Project structure

```
estimation-calibration/
  AGENTS.md
  opencode.json
  requirements.txt
  README.md
  docs/PROJECT_SPEC.md
  data/raw/                 (read-only source JSON)
  data/processed/           (generated files, safe to delete and rebuild)
  src/
    config.py               paths, thresholds, backend choice
    load_data.py            JSON -> enriched pandas table
    similarity.py           TF-IDF (and hybrid) similar-story search
    flagging.py             flag, confidence, explanation text
    graph_base.py           the graph interface (function list in Section 6)
    graph_networkx.py       in-memory implementation (no install needed)
    graph_neo4j.py          Neo4j implementation (same interface)
    graph_factory.py        picks backend from GRAPH_BACKEND env var
    estimator.py            estimate_story(): combines everything
    learning.py             add a completed story back into history
    sprint.py               sprint-level analysis
    backtest.py             leave-one-out evaluation and baselines
  scripts/
    run_samples.py          runs all samples.json scenarios and prints a table
  app/
    dashboard.py            Streamlit UI
  tests/
```

## 6. Graph database design

### 6.1 Why a graph

The data is full of relationships that text similarity cannot see: story depends on story, PR implements story, PR touches file, engineer logs hours on story, story has blocker. The graph answers questions such as "what risks does this story inherit?", "which files will it probably touch?" and "who has worked on this area?".

### 6.2 Nodes and relationships

```
Nodes:
  Story {id, jira_key, title, issue_type, category, story_points,
         original_estimate_hours, actual_effort_hours, status,
         scope_revisions, estimate_revisions}
  PR {id, pr_number, title, commit_count, review_comment_count}
  File {path}
  Engineer {id, name}
  Team {id, name}
  Sprint {id, name}
  Component {name}
  Label {name}
  Blocker {id, category, blocked_hours, description}

Relationships:
  (PR)-[:IMPLEMENTS]->(Story)
  (PR)-[:TOUCHES {additions, deletions, change_type}]->(File)
  (Engineer)-[:AUTHORED]->(PR)
  (Engineer)-[:REVIEWED {state}]->(PR)
  (Engineer)-[:LOGGED {hours}]->(Story)
  (Engineer)-[:MEMBER_OF]->(Team)
  (Story)-[:DEPENDS_ON]->(Story)         from story_links (link_type depends_on)
  (Story)-[:RELATES_TO]->(Story)         from story_links (link_type relates_to)
  (Story)-[:HAS_BLOCKER]->(Blocker)
  (Story)-[:IN_SPRINT]->(Sprint)
  (Story)-[:HAS_COMPONENT]->(Component)
  (Story)-[:HAS_LABEL]->(Label)
  (Story)-[:OWNED_BY]->(Team)
```

`scope_revisions` = number of acceptance_criteria revisions for the story. `estimate_revisions` = number of original_estimate_hours or story_points revisions.

Direction of dependency: a link with `source_story_id = story-206` and `target_story_id = story-202` and type `depends_on` means `(story-206)-[:DEPENDS_ON]->(story-202)`.

### 6.3 Backends

- `GRAPH_BACKEND=networkx` (default): in-memory graph using NetworkX. Needs no installation. Used for development and tests.
- `GRAPH_BACKEND=neo4j`: Neo4j database, queried with Cypher. Connection from environment variables `NEO4J_URI` (default `bolt://localhost:7687`), `NEO4J_USER`, `NEO4J_PASSWORD`.

Both backends must implement the same interface and pass the same tests.

### 6.4 Graph interface (the functions every backend provides)

```
build(data: dict) -> None
    Load all nodes and relationships. Must be idempotent (use MERGE in Neo4j).

dependency_risk(story_id: str) -> dict
    {"depends_on": [story ids, up to 2 hops],
     "blockers": [{"story_id", "category", "blocked_hours"}],
     "total_blocked_hours": float,
     "has_external_dependency": bool}

blocker_history(labels: list[str], components: list[str]) -> dict
    Looks at past stories sharing any label or component.
    {"n_stories": int, "n_with_blockers": int,
     "avg_blocked_hours": float,
     "categories": {"external_dependency": 2, ...},
     "example_story_ids": [...]}

likely_files(story_ids: list[str], top_n: int = 5) -> list[tuple[str, int]]
    Files touched most often by the PRs of the given stories: [(path, count), ...].

experts(story_ids: list[str], top_n: int = 3) -> list[dict]
    Engineers ranked by hours logged on the given stories:
    [{"engineer_id", "name", "hours", "prs_authored"}]

add_completed_story(story: dict, prs: list[dict], blockers: list[dict], worklogs: list[dict]) -> None
    Adds a newly completed story to the graph (used by the learning loop).
```

### 6.5 Neo4j notes (Step 13)

- Create uniqueness constraints once, for example: `CREATE CONSTRAINT story_id IF NOT EXISTS FOR (s:Story) REQUIRE s.id IS UNIQUE` (and the same for PR, File path, Engineer, Component name, Label name, Blocker, Sprint, Team).
- Use `MERGE` for every node and relationship so loading twice does not create duplicates.
- Example, inherited blockers: `MATCH (s:Story {id:$id})-[:DEPENDS_ON*1..2]->(d:Story)-[:HAS_BLOCKER]->(b:Blocker) RETURN d.id, b.category, b.blocked_hours`
- Example, likely files: `MATCH (s:Story)<-[:IMPLEMENTS]-(:PR)-[:TOUCHES]->(f:File) WHERE s.id IN $ids RETURN f.path, count(*) AS n ORDER BY n DESC LIMIT $top`
- Running Neo4j locally (optional, check neo4j.com for current instructions and licence terms): a Docker container with ports 7474 and 7687, or Neo4j Desktop. If Neo4j is unavailable, the NetworkX backend is fully acceptable.

## 7. Core logic specification

### 7.1 Enriched story table (`load_data.py`)

One row per story, with these extra columns computed from the other files:

- `pr_count`, `files_changed`, `lines_changed` (additions plus deletions), `commit_count`, `review_comments`
- `blocker_hours`, `blocker_count`, `blocker_categories`
- `scope_revisions`, `estimate_revisions`
- `worklog_hours`, `engineer_count`
- `estimate_ratio` = actual_effort_hours / original_estimate_hours (null if either is missing)

Save to `data/processed/stories_enriched.csv`. Expected: 48 rows, 42 with `pr_count > 0`, worklog hours equal to actual hours for all completed stories that have actuals.

### 7.2 Similarity (`similarity.py`)

- Text for each story = title + description + labels + components + acceptance criteria, joined by spaces.
- Fit TF-IDF (`stop_words="english"`) on the history set only. Compare with cosine similarity.
- `find_similar(new_story: dict, k: int = 5, exclude_ids: set = ()) -> list[dict]` returns neighbours with: story id, jira_key, title, similarity, story_points, original_estimate_hours, actual_effort_hours, files_changed, blocker_hours.
- Never include the story itself or any non-history story.
- Optional improvement (Step 11): hybrid score = 0.7 x cosine + 0.3 x Jaccard overlap of (labels + components). Keep only if the backtest shows it helps.

### 7.3 Flagging (`flagging.py`)

Compare the proposed estimate (hours) with the neighbours' ACTUAL hours:

- p25, median, p75 of neighbour actual hours (`numpy.percentile`).
- proposed < p25 -> `likely_under`
- proposed > p75 -> `likely_over`
- otherwise -> `consistent`
- If confidence is `low`, return `flag = "insufficient_history"` instead of a verdict.

Confidence (starting thresholds, easy to tune in `config.py`):

| Level | Rule |
|---|---|
| high | at least 4 neighbours with similarity >= 0.25, top similarity >= 0.45, and spread (p75 - p25) / median <= 0.5 |
| medium | at least 2 neighbours with similarity >= 0.25 and top similarity >= 0.30 |
| low | anything else |

Explanation text is a template, for example: "Estimate of 3h looks low. 5 similar stories took a median of 7h (range 6 to 8h). Closest match: PROP-109 (similarity 0.45). Confidence: high."

### 7.4 Graph signals (`estimator.py` uses the graph interface)

For a new story, with `neighbour_ids` from similarity:

- `blocker_history(labels, components)` -> blocker risk level:
  - `high` if any external_dependency blocker appears in the history for those labels or components
  - `medium` if there is blocker history with `avg_blocked_hours >= 2`
  - `low` otherwise
- `dependency_risk(story_id)` if the story already exists in the graph (has links).
- `likely_files(neighbour_ids)` -> files probably touched.
- `experts(neighbour_ids)` -> people to consult.
- Scope-creep note: if at least half of the neighbours have `scope_revisions > 0`, add "similar stories often changed scope mid-sprint".

Graph signals explain and warn. They do not change the numeric flag in version 1 (neighbour actuals already include blocked time, so adding it again would double count).

### 7.5 Result object (`estimate_story` returns a dict)

```
{
  "story_title": str,
  "proposed_hours": float,
  "flag": "likely_under" | "likely_over" | "consistent" | "insufficient_history",
  "confidence": "high" | "medium" | "low",
  "neighbour_stats": {"p25": float, "median": float, "p75": float, "n": int},
  "neighbours": [ ...from find_similar... ],
  "risk": {"level": "low|medium|high", "reasons": [str, ...]},
  "likely_files": [[path, count], ...],
  "experts": [{"engineer_id", "name", "hours", "prs_authored"}],
  "explanation": str
}
```

### 7.6 Learning loop (`learning.py`)

`learn_from_completed(complete_story: dict)` takes the structure in `scenario-learning` (story_id, actual_hours, contributions, pull_requests with files, blockers). It must:

- store the new data in `data/processed/learned_stories.json` (never in `data/raw`)
- add it to the graph with `add_completed_story`
- make it part of the history set on the next run

Expected effect (acceptance test): after learning `PROP-127` (actual 8h), running `scenario-followup` (3h estimate) lists PROP-127 among the nearest neighbours and the neighbour median does not decrease.

### 7.7 Sprint view (`sprint.py`)

For a sprint id:

1. Run `estimate_story` for each planned story, with that story excluded from its own history.
2. Count stories per flag.
3. committed_hours = sum of original estimates.
4. evidence_adjusted_hours = sum of (neighbour median for stories flagged `likely_under`, otherwise the original estimate).
5. Compare with the team's history: p25 and p75 of total actual hours per completed sprint for the same team.
6. Signal: `risky` if evidence-adjusted hours exceed the team's p75 or at least a third of stories are `likely_under`; `under_committed` if below the p25; otherwise `realistic`.

With only 6 to 7 sprints per team, label sprint-level confidence as low and say so.

## 8. Reference expectations for the sample scenarios

These come from a quick reference prototype (plain TF-IDF, history of 45 stories, top 5 neighbours, `story-127` excluded). Exact numbers may differ slightly, but the verdicts should match.

| Scenario | Proposed | Expected flag | Expected confidence | Notes |
|---|---|---|---|---|
| scenario-estimation (caching for search API) | 3h | likely_under | high | closest match story-109 (about 0.45); neighbours took 5 to 11h; caching stories alone took 3 to 8h |
| scenario-followup (cache per city) | 3h | likely_under | high | closest match story-109 (about 0.55) |
| scenario-location-search | 4h | likely_under | high | neighbours include story-104 and story-106 |
| scenario-risk (geocoding + cache) | 4h | likely_under | high | graph risk must be `high` because past stories labelled geocoding-api (story-204, story-117) had external_dependency blockers |
| scenario-small-change (pagination) | 2h | likely_under or consistent | medium | few strong neighbours (story-220, story-103) |
| scenario-large-feature (calendar sync) | 5h | consistent or likely_under | medium or low | neighbour actuals vary widely (3 to 12h) |
| scenario-new-feature (churn ML model) | 16h | insufficient_history | low | top similarity about 0.27; must NOT produce a confident verdict |
| scenario-expertise | uses scenario-estimation | not a flag | n/a | eng-001 must rank first (about 23h logged on caching-component stories) |
| scenario-learning | n/a | see Section 7.6 | n/a | acceptance test for the learning loop |

## 9. Build steps

Each step has a prompt to paste into OpenCode, what it must produce, and how the developer checks it. Always: Plan mode first, review, then Build mode.

### Step 1: Setup

Prompt:
> Read @docs/PROJECT_SPEC.md sections 2, 3 and 5. Create the folder structure from section 5 (empty files with a one-line docstring are fine), `requirements.txt` listing pandas, numpy, scikit-learn, networkx, neo4j, streamlit, pytest, and `src/config.py` with paths (using pathlib) to data/raw and data/processed plus the thresholds from section 7. Do not write any other logic.

Check: `pip install pytest networkx neo4j`, then `python -c "import networkx, neo4j, pytest; print('ok')"` prints ok.

### Step 2: Load and enrich the data

Prompt:
> Implement @docs/PROJECT_SPEC.md section 7.1 in src/load_data.py. Add tests/test_load_data.py checking: 48 rows, 42 stories with pr_count > 0, and that worklog_hours equals actual_effort_hours for completed stories with actuals. Save data/processed/stories_enriched.csv. Explain the file when done.

Check: tests pass; open the CSV in Excel and look at 3 rows.

### Step 3: Similarity search

Prompt:
> Implement @docs/PROJECT_SPEC.md section 7.2 in src/similarity.py using TF-IDF and cosine similarity on the history set. Test with the caching story from scenario-estimation in @data/raw/samples.json: the top results must include story-109 and must not include story-127. Print a small table for the developer.

Check: neighbours look like caching stories.

### Step 4: Flagging and confidence

Prompt:
> Implement @docs/PROJECT_SPEC.md section 7.3 in src/flagging.py: percentiles, flag, confidence, and the explanation template. Add unit tests with hand-made neighbour lists for each flag and each confidence level, including boundary values.

Check: tests pass; read a sample explanation sentence.

### Step 5: Run the sample scenarios (first working milestone)

Prompt:
> Create scripts/run_samples.py that runs steps 3 and 4 for every scenario in @data/raw/samples.json that has an `input`, and prints one table row each: scenario id, proposed hours, flag, confidence, neighbour median. Compare the output with section 8 and tell me any mismatch.

Check: verdicts match section 8. Commit when they do.

### Step 6: Graph with NetworkX

Prompt:
> Implement src/graph_base.py (the interface from @docs/PROJECT_SPEC.md section 6.4) and src/graph_networkx.py building the graph from section 6.2 using the raw JSON files. Add tests: node counts match the JSON (48 stories, 43 PRs, 9 engineers, 12 blockers), dependency_risk('story-125') includes story-204, and blocker_history for label geocoding-api reports an external_dependency category.

Check: tests pass.

### Step 7: Remaining graph functions

Prompt:
> Finish likely_files, experts and add_completed_story in src/graph_networkx.py. Tests: experts for the caching-component stories returns eng-001 first, and likely_files for caching stories includes property_api/caching/cache_client.py.

### Step 8: Combine everything in estimate_story

Prompt:
> Implement src/estimator.py with estimate_story() returning the result object in @docs/PROJECT_SPEC.md section 7.5, using similarity, flagging and the graph functions (risk rules in section 7.4). Update scripts/run_samples.py to also print risk level and the top expert. Verify scenario-risk gives risk level high.

Check: output matches section 8, including risk `high` for scenario-risk and `insufficient_history` for scenario-new-feature.

### Step 9: Learning loop

Prompt:
> Implement src/learning.py per @docs/PROJECT_SPEC.md section 7.6. Add a test that learns the scenario-learning story and then shows PROP-127 among the neighbours for scenario-followup. Nothing may be written to data/raw.

### Step 10: Sprint view

Prompt:
> Implement src/sprint.py per @docs/PROJECT_SPEC.md section 7.7. Add a test running it for team-backend-sprint-3 and printing the counts per flag, committed vs evidence-adjusted hours and the signal.

### Step 11: Backtest and baselines

Prompt:
> Implement src/backtest.py: leave-one-out over the history set. Report mean absolute error (hours) for three predictors: (a) neighbour median of actual hours, (b) estimate x 1.5 (the team's typical overrun), (c) median actual hours for stories with the same story_points. Also report how often flag = likely_under when actual > estimate. Print the results as a small table.

Check: be honest in the README about which predictor wins. Story points may beat similarity on this small dataset. That is a valid finding, not a failure. Optionally try the hybrid score (section 7.2) and keep it only if it reduces the error.

### Step 12: Neo4j backend (graph database)

Prompt:
> Implement src/graph_neo4j.py with the same interface as graph_base.py, using the neo4j driver and Cypher (notes in @docs/PROJECT_SPEC.md section 6.5), and src/graph_factory.py choosing the backend from GRAPH_BACKEND. Credentials come from NEO4J_URI, NEO4J_USER and NEO4J_PASSWORD environment variables. Run the same graph tests against both backends; skip the Neo4j tests automatically if the database is not reachable.

Check: with Neo4j running, set `GRAPH_BACKEND=neo4j` and re-run `scripts/run_samples.py`. The output must match the NetworkX run.

### Step 13: Streamlit dashboard

Prompt:
> Build app/dashboard.py with Streamlit and three tabs. (1) Estimate: choose a sample scenario or type a story and hours; show flag, confidence, explanation, the neighbours table (similarity, estimate, actual hours, files changed), risk reasons, likely files and experts. (2) Sprint: choose a sprint and show counts per flag, committed vs evidence-adjusted hours and the signal. (3) Learning: submit a completed story and show how a follow-up estimate changes. Keep the UI simple. Language must be neutral and about the work, not about people.

Run: `streamlit run app/dashboard.py`.

### Step 14: README

Prompt:
> Write README.md: what the project does, how to run each step and the dashboard, the data limitations from section 4 and section 10, and the backtest results. Keep it short and plain.

## 10. Evaluation and honest limits

- 45 history stories is small. Statistics for rare story sizes (1 or 8 points) are thin. Low confidence results are expected and correct.
- The dataset has no over-estimated stories, so the "over" flag cannot be validated. Document this.
- Similarity with plain TF-IDF can return weak neighbours when stories are short. Always show the similarity score next to each neighbour.
- Graph signals are explanatory in version 1. Do not claim they improve accuracy unless the backtest shows it.
- Expertise results show who has worked in an area, based on logged hours. They are for finding help, not for evaluating people.

## 11. Definition of done

- All tests pass on the NetworkX backend (and on Neo4j if available).
- `scripts/run_samples.py` matches the expectations in Section 8.
- The dashboard runs and shows flag, confidence, evidence, graph risk, likely files and experts for any sample scenario.
- The learning loop changes a follow-up estimate as described in Section 7.6.
- README documents results, limits and how to run everything.
