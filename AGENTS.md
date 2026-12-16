# AGENTS.md

## Repository Purpose

Estimation calibration tool for Agile software teams. Stores historical story/estimate/actual data to help teams improve future estimation accuracy.

## Data Structure

All data is in `data/raw/` as JSON files:

| File | Purpose |
|------|---------|
| `stories.json` | All stories (backlog, in-progress, completed) with estimates (`original_estimate_hours`, `story_points`) and actuals (`actual_effort_hours`) |
| `sprints.json` | Sprint definitions with `team_id`, `start_at`, `end_at` |
| `teams.json` | Team definitions (`team-backend`, `team-integrations`) with `point_scale` |
| `engineers.json` | Engineer records with `id`, `team_id`, `jira_id`, `github_username` |
| `worklogs.json` | Time tracking records linking `story_id`, `engineer_id`, `hours` |
| `pull_requests.json` | PR metadata with commit counts, review comments, affected files |
| `story_links.json` | Dependencies between stories (`depends_on`, `relates_to`) |
| `story_blockers.json` | Blockers with `category` (environment, technical, external_dependency, requirement_change, technical_debt) and `blocked_hours` |
| `story_revisions.json` | Field change history (estimates updated, acceptance criteria modified) |
| `samples.json` | Estimation scenarios used for calibration training |

## Team Structure

- **team-backend** (Platform Backend): API core, search, caching, database, monitoring
- **team-integrations** (Bookings & Integrations): Auth, bookings, payments, notifications, external APIs

Both teams use **fibonacci** point scales.

## Key Conventions

### Story IDs
- Format: `story-XXX` (e.g., `story-101`)
- Jira keys follow pattern: `PROP-XXX` (Platform) or `BOOK-XXX` (Bookings/Integrations)

### Estimation Fields
- `original_estimate_hours`: Planner's initial time estimate
- `actual_effort_hours`: Real time spent (may be null for in-progress)
- `story_points`: Fibonacci points (1, 2, 3, 5, 8, 13...)

### Blocker Categories
Use `category` field in `story_blockers.json`:
- `environment`: Infrastructure, tooling, access delays
- `technical`: Design issues, bugs, unexpected complexity
- `external_dependency`: Third-party API delays, vendor issues
- `requirement_change`: Scope changes, legal/PO decisions
- `technical_debt`: Legacy code, missing tests, refactoring debt

### Data Flow
Stories → PRs → Worklogs → Completed stories with `actual_effort_hours`

## For Estimation Calibration

To compare estimates vs actuals:
1. Filter `stories.json` by `status: "completed"` and a date range
2. Join `worklogs.json` to verify total hours match `actual_effort_hours`
3. Analyze `story_revisions.json` to detect estimate changes mid-story
4. Cross-reference `story_blockers.json` to understand effort variance

## Architectural Patterns (inferred from PR files)

- Layered: `models.py`, `service.py`, `routes.py`, `repository.py`
- Feature teams own full stacks: `apartments`, `bookings`, `search`, `auth`, `notifications`, `integrations`, `caching`, `monitoring`, `common`
- Tests in `tests/` with `test_<feature>.py` naming

## Important Notes

- No codebase present—this is purely a data/analysis repository
- All timestamps are ISO 8601 UTC (`2026-08-03T09:00:00Z`)
- Engineers may contribute to multiple stories (check `worklogs.json` for distribution)
- `samples.json` contains scenario templates used for estimation training exercises

## How to start a work session

**Read `docs/PROJECT_SPEC.md` at the start of every session. Follow the build steps in order. Do one step at a time.**

Start each session with: "Read @docs/PROJECT_SPEC.md fully. Tell me which build step we are on (check which files in src/ and tests/ already exist), then plan that step only. Do not start the next step."
