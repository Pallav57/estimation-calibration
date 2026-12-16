# Estimation Calibration Assistant

A tool for Agile teams to improve estimation accuracy by comparing new stories with similar past stories.

## What It Does

- **Estimate stories**: Find similar past stories and suggest whether your estimate is likely under, over, or consistent
- **Risk signals**: Identify potential blockers and dependencies that could impact effort
- **Sprint analysis**: Check if team commitments align with historical performance
- **Learning loop**: Add completed stories to improve future estimates

## Data

Stories are stored in `data/raw/` as JSON files:

| File | Purpose |
|------|---------|
| `stories.json` | All stories with estimates and actuals |
| `sprints.json` | Sprint definitions |
| `teams.json` | Team definitions |
| `engineers.json` | Engineer records |
| `worklogs.json` | Time tracking records |
| `pull_requests.json` | PR metadata |
| `pr_reviews.json` | PR review records |
| `story_links.json` | Story dependencies |
| `story_blockers.json` | Blockers with categories |
| `story_revisions.json` | Field change history |
| `samples.json` | Estimation scenarios |

> The dataset is a curated/synthetic sample of a property-rental API (48 stories, 2 teams). It exists so the tool can be tried end to end without real company data.

## Installation

```bash
# Create and activate virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt
```

## Usage

### Command Line

```python
import sys
sys.path.insert(0, 'src')  # the modules live in src/

from estimator import estimate_story

story = {
    'title': 'Implement caching for search API',
    'description': 'Add Redis cache for...',
    'labels': ['caching', 'search'],
    'components': ['api'],
    'original_estimate_hours': 3,
}
result = estimate_story(story, k=5)
print(result['explanation'])
```

### Sample scenarios

Runs all the estimation scenarios in `data/raw/samples.json` and compares the verdicts with the expected results in the spec:

```bash
python scripts/run_samples.py
```

### Streamlit Dashboard

```bash
streamlit run app/dashboard.py
```

The dashboard has 3 tabs:
1. **Estimate**: Enter a story to get an estimation with evidence
2. **Sprint**: Analyze team sprint commitments
3. **Learning**: Submit completed stories to improve future estimates

### Unit Tests

```bash
pytest tests/ -v
```

## Backtest Results

```
Stories evaluated: 45

Mean Absolute Error (hours):
  neighbour_median          2.39h
  estimate_x_1_5            1.01h
  same_points_median        0.88h ⭐ WINNER
```

**Key Finding:** Story points are a better predictor than text similarity on this dataset.

## Data Limitations

- **45 history stories** is small, so statistics for rare story sizes may be thin
- **No over-estimated stories** in the dataset, so "over" flag cannot be validated
- **Short stories** may return weak similarity matches with plain TF-IDF

## Project Structure

```
estimation-calibration/
├── app/
│   └── dashboard.py      # Streamlit UI
├── data/
│   ├── raw/              # Source JSON files
│   └── processed/        # Derived data
├── docs/
│   └── PROJECT_SPEC.md   # Full specification
├── src/
│   ├── config.py         # Configuration
│   ├── load_data.py      # Data loading & enrichment
│   ├── similarity.py     # TF-IDF + cosine similarity
│   ├── flagging.py       # Estimation flags
│   ├── graph_base.py     # Graph interface
│   ├── graph_networkx.py # NetworkX backend
│   ├── graph_neo4j.py    # Neo4j backend (optional)
│   ├── graph_factory.py  # Backend factory
│   ├── estimator.py      # Main estimation logic
│   ├── learning.py       # Learning loop
│   ├── sprint.py         # Sprint analysis
│   └── backtest.py       # Leave-one-out evaluation
├── scripts/
│   └── run_samples.py    # Runs all sample scenarios
└── tests/
    └── test_*.py         # Unit tests
```

## Configuration

Create `.env` file to configure Neo4j (optional):

```
GRAPH_BACKEND=networkx  # or neo4j
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=password
```

## License

MIT
