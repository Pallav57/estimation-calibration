"""Tests for the Neo4j graph backend.

These mirror the NetworkX tests in test_graph.py, so both backends must
behave the same way. The whole module is skipped automatically when no
Neo4j database is reachable (set NEO4J_URI / NEO4J_USER / NEO4J_PASSWORD
to point at one, e.g. bolt://localhost:7687).
"""

import sys
sys.path.insert(0, 'src')

import pytest

from load_data import load_all_data, load_json

try:
    from graph_neo4j import Neo4jGraph
except ImportError:  # neo4j driver not installed
    Neo4jGraph = None


def _neo4j_reachable() -> bool:
    """Return True if a Neo4j database answers at the configured address."""
    if Neo4jGraph is None:
        return False
    graph = Neo4jGraph()
    try:
        graph._execute_query("RETURN 1 AS ok")
        return True
    except Exception:
        return False
    finally:
        graph._close()


requires_neo4j = pytest.mark.skipif(
    not _neo4j_reachable(),
    reason="Neo4j database not reachable (set NEO4J_URI/NEO4J_USER/NEO4J_PASSWORD)",
)


@pytest.fixture
def graph():
    """A Neo4jGraph with the raw data loaded (build is idempotent)."""
    g = Neo4jGraph()
    try:
        g.build(load_all_data())
        yield g
    finally:
        g._close()


def count_nodes(graph, label: str) -> int:
    """Count nodes with the given label."""
    result = graph._execute_query(f"MATCH (n:{label}) RETURN count(n) AS n")
    return result[0]['n'] if result else 0


@requires_neo4j
class TestNeo4jGraph:
    """Same expectations as TestNetworkXGraph in test_graph.py."""

    def test_build_creates_nodes(self, graph):
        """Should create nodes for all entity types."""
        assert count_nodes(graph, 'Story') == 48
        assert count_nodes(graph, 'PR') == 43
        assert count_nodes(graph, 'Engineer') == 9
        assert count_nodes(graph, 'Blocker') == 12

    def test_dependency_risk_includes_dependencies(self, graph):
        """dependency_risk should include stories this one depends on."""
        risk = graph.dependency_risk('story-125')
        assert 'depends_on' in risk
        assert isinstance(risk['depends_on'], list)

    def test_dependency_risk_includes_blockers(self, graph):
        """dependency_risk should include blockers for dependencies."""
        risk = graph.dependency_risk('story-125')
        assert 'blockers' in risk
        assert isinstance(risk['blockers'], list)

    def test_dependency_risk_external_dependency_flag(self, graph):
        """dependency_risk should flag external_dependency."""
        risk = graph.dependency_risk('story-125')
        assert 'has_external_dependency' in risk

    def test_blocker_history_returns_stats(self, graph):
        """blocker_history should return statistics for given labels."""
        result = graph.blocker_history(labels=['geocoding-api'], components=[])
        for key in ('n_stories', 'n_with_blockers', 'avg_blocked_hours',
                    'categories', 'example_story_ids'):
            assert key in result
        assert result['n_stories'] > 0

    def test_blocker_history_external_dependency(self, graph):
        """blocker_history for geocoding-api should report external_dependency."""
        result = graph.blocker_history(labels=['geocoding-api'], components=[])
        assert 'external_dependency' in result.get('categories', {})

    def test_likely_files_returns_files(self, graph):
        """likely_files should return files touched by story PRs."""
        files = graph.likely_files(['story-109', 'story-105', 'story-113'], top_n=5)
        assert isinstance(files, list)
        assert len(files) <= 5
        if files:
            path, n = files[0]
            assert isinstance(path, str)
            assert isinstance(n, int)

    def test_experts_returns_engineers(self, graph):
        """experts should return engineers ranked by hours."""
        experts = graph.experts(['story-109', 'story-105', 'story-113'], top_n=3)
        assert isinstance(experts, list)
        for e in experts:
            for key in ('engineer_id', 'name', 'hours', 'prs_authored'):
                assert key in e

    def test_add_completed_story(self, graph):
        """add_completed_story should add the story and its relationships."""
        # Get the scenario-learning complete_story structure
        samples = load_json('samples.json')
        learning = None
        for s in samples:
            if s['id'] == 'scenario-learning':
                learning = s['complete_story']
                break
        assert learning is not None

        # story-127 is PROP-127; give it the actual hours from the scenario
        story = None
        for s in load_all_data()['stories']:
            if s['id'] == 'story-127':
                story = s.copy()
                story['actual_effort_hours'] = learning['actual_hours']
                break
        assert story is not None

        prs = [
            {
                'pr_number': pr['pr_number'],
                'title': pr['title'],
                'author_id': pr['author_id'],
                'commit_count': pr['commit_count'],
                'review_comment_count': pr['review_comment_count'],
                'files': [
                    {
                        'file_path': f['file_path'],
                        'change_type': f['change_type'],
                        'additions': f['additions'],
                        'deletions': f['deletions'],
                    }
                    for f in pr['files']
                ],
            }
            for pr in learning['pull_requests']
        ]

        blockers = [
            {
                'id': 'new-blocker-1',
                'category': b['category'],
                'description': b['description'],
                'blocked_hours': b['blocked_hours'],
            }
            for b in learning['blockers']
        ]

        worklogs = [
            {'engineer_id': c['engineer_id'], 'hours': c['hours']}
            for c in learning['contributions']
        ]

        graph.add_completed_story(story, prs, blockers, worklogs)

        # Story node should now exist as completed with the actual hours
        result = graph._execute_query(
            "MATCH (s:Story {id: 'story-127'}) "
            "RETURN s.status AS status, s.actual_effort_hours AS actual"
        )
        assert result, "story-127 was not added"
        assert result[0]['status'] == 'completed'
        assert result[0]['actual'] == learning['actual_hours']

        # PR 44 should IMPLEMENT the story
        result = graph._execute_query(
            "MATCH (p:PR {pr_number: 44})-[:IMPLEMENTS]->(s:Story {id: 'story-127'}) "
            "RETURN count(p) AS n"
        )
        assert result[0]['n'] == 1

        # The new blocker should be linked to the story
        result = graph._execute_query(
            "MATCH (s:Story {id: 'story-127'})-[:HAS_BLOCKER]->(b:Blocker {id: 'blk-new-blocker-1'}) "
            "RETURN count(b) AS n"
        )
        assert result[0]['n'] == 1

        # Worklog hours should be linked to the story
        result = graph._execute_query(
            "MATCH (e:Engineer)-[l:LOGGED]->(s:Story {id: 'story-127'}) "
            "RETURN e.id AS engineer_id, l.hours AS hours"
        )
        logged = {row['engineer_id']: row['hours'] for row in result}
        assert logged.get('eng-001') == 6
        assert logged.get('eng-003') == 2
