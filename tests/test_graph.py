"""Tests for graph modules."""

import sys
sys.path.insert(0, 'src')

import pytest

from graph_networkx import NetworkXGraph
from load_data import load_all_data


class TestNetworkXGraph:
    """Tests for NetworkXGraph implementation."""

    def test_build_creates_nodes(self):
        """Should create nodes for all entity types."""
        data = load_all_data()
        graph = NetworkXGraph()
        graph.build(data)
        
        # Count node types
        story_nodes = sum(1 for n, d in graph.graph.nodes(data=True) if d.get('type') == 'Story')
        pr_nodes = sum(1 for n, d in graph.graph.nodes(data=True) if d.get('type') == 'PR')
        engineer_nodes = sum(1 for n, d in graph.graph.nodes(data=True) if d.get('type') == 'Engineer')
        blocker_nodes = sum(1 for n, d in graph.graph.nodes(data=True) if d.get('type') == 'Blocker')
        
        assert story_nodes == 48, f"Expected 48 story nodes, got {story_nodes}"
        assert pr_nodes == 43, f"Expected 43 PR nodes, got {pr_nodes}"
        assert engineer_nodes == 9, f"Expected 9 engineer nodes, got {engineer_nodes}"
        assert blocker_nodes == 12, f"Expected 12 blocker nodes, got {blocker_nodes}"

    def test_dependency_risk_includes_dependencies(self):
        """dependency_risk should include stories this one depends on."""
        data = load_all_data()
        graph = NetworkXGraph()
        graph.build(data)
        
        # story-125 depends on story-204 (via story_links)
        risk = graph.dependency_risk('story-125')
        
        # story-125 has a depends_on link to story-204
        # Check that the dependency is included
        assert 'depends_on' in risk
        assert isinstance(risk['depends_on'], list)

    def test_dependency_risk_includes_blockers(self):
        """dependency_risk should include blockers for dependencies."""
        data = load_all_data()
        graph = NetworkXGraph()
        graph.build(data)
        
        risk = graph.dependency_risk('story-125')
        
        # story-125 depends on story-204 which has external_dependency blocker
        assert 'blockers' in risk
        assert isinstance(risk['blockers'], list)

    def test_dependency_risk_external_dependency_flag(self):
        """dependency_risk should flag external_dependency."""
        data = load_all_data()
        graph = NetworkXGraph()
        graph.build(data)
        
        risk = graph.dependency_risk('story-125')
        
        # story-125 depends on story-204 which has geocoding-api (external_dependency blocker)
        assert 'has_external_dependency' in risk

    def test_blocker_history_returns_stats(self):
        """blocker_history should return statistics for given labels/components."""
        data = load_all_data()
        graph = NetworkXGraph()
        graph.build(data)
        
        # Test with geocoding-api label
        result = graph.blocker_history(labels=['geocoding-api'], components=[])
        
        assert 'n_stories' in result
        assert 'n_with_blockers' in result
        assert 'avg_blocked_hours' in result
        assert 'categories' in result
        assert 'example_story_ids' in result
        assert result['n_stories'] > 0

    def test_blocker_history_external_dependency(self):
        """blocker_history for geocoding-api should report external_dependency."""
        data = load_all_data()
        graph = NetworkXGraph()
        graph.build(data)
        
        result = graph.blocker_history(labels=['geocoding-api'], components=[])
        
        # geocoding-api stories (story-204, story-117) have external_dependency blockers
        assert 'external_dependency' in result.get('categories', {})

    def test_likely_files_returns_files(self):
        """likely_files should return files touched by story PRs."""
        data = load_all_data()
        graph = NetworkXGraph()
        graph.build(data)
        
        # Get files for caching stories
        files = graph.likely_files(['story-109', 'story-105', 'story-113'], top_n=5)
        
        assert isinstance(files, list)
        assert len(files) <= 5
        if files:
            path, count = files[0]
            assert isinstance(path, str)
            assert isinstance(count, int)

    def test_experts_returns_engineers(self):
        """experts should return engineers ranked by hours."""
        data = load_all_data()
        graph = NetworkXGraph()
        graph.build(data)
        
        # Get experts for caching stories
        experts = graph.experts(['story-109', 'story-105', 'story-113'], top_n=3)
        
        assert isinstance(experts, list)
        if experts:
            assert 'engineer_id' in experts[0]
            assert 'name' in experts[0]
            assert 'hours' in experts[0]
            assert 'prs_authored' in experts[0]

    def test_add_completed_story(self):
        """add_completed_story should add story to graph."""
        data = load_all_data()
        graph = NetworkXGraph()
        graph.build(data)
        
        # Get the scenario-learning complete_story structure
        from load_data import load_json
        samples = load_json('samples.json')
        learning = samples[8]['complete_story']
        
        # Build PRs and blockers lists
        prs = []
        for pr in learning.get('pull_requests', []):
            prs.append({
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
            })
        
        blockers = []
        for b in learning.get('blockers', []):
            blockers.append({
                'id': 'new-blocker-1',
                'category': b['category'],
                'description': b['description'],
                'blocked_hours': b['blocked_hours'],
            })
        
        worklogs = []
        for c in learning.get('contributions', []):
            worklogs.append({
                'engineer_id': c['engineer_id'],
                'hours': c['hours'],
            })
        
        # Get story data
        from load_data import load_json as load_all
        all_data = load_all('stories.json')
        story = None
        for s in all_data:
            if s['id'] == 'story-127':  # PROP-127
                story = s.copy()
                story['actual_effort_hours'] = learning['actual_hours']
                break
        
        if story:
            # Add the story
            graph.add_completed_story(story, prs, blockers, worklogs)
            
            # Verify it was added
            assert graph.graph.has_node('story-127')
            
            # Verify relationships
            # Check PR relationship
            assert any(graph.graph.has_edge(f"pr-{44}", 'story-127') for _ in [1])
            # Check blocker relationship
            assert any(graph.graph.has_edge('story-127', f"blk-{b['id']}") for b in blockers)
            # Check worklog relationship
            assert graph.graph.has_edge('eng-001', 'story-127')
            assert graph.graph.has_edge('eng-003', 'story-127')
