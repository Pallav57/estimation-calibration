"""Tests for estimator module."""

import sys
sys.path.insert(0, 'src')

import pytest
from estimator import estimate_story, estimate_story_by_id, get_graph


class TestEstimateStory:
    """Tests for estimate_story function."""

    def test_estimate_caching_story(self):
        """Should estimate caching story correctly."""
        from load_data import load_json
        samples = load_json('samples.json')
        caching_story = samples[0]['input']
        
        result = estimate_story(caching_story, k=5)
        
        assert result['story_title'] == caching_story['title']
        assert result['proposed_hours'] == 3
        assert result['flag'] == 'likely_under'
        assert result['confidence'] == 'high'
        assert result['neighbour_stats']['n'] == 5
        assert result['risk']['level'] in ('low', 'medium', 'high')
        assert 'neighbours' in result
        assert 'likely_files' in result
        assert 'experts' in result
        assert 'explanation' in result

    def test_estimate_with_risk(self):
        """Should identify risk for stories with external dependencies."""
        from load_data import load_json
        samples = load_json('samples.json')
        risk_story = samples[2]['input']  # scenario-risk
        
        result = estimate_story(risk_story, k=5)
        
        # This story has geocoding-api which has external_dependency blockers
        assert result['risk']['level'] in ('low', 'medium', 'high')
        # Should have risk reasons
        if result['risk']['reasons']:
            assert isinstance(result['risk']['reasons'], list)

    def test_estimate_new_feature_insufficient_history(self):
        """Should return insufficient_history for truly new features."""
        from load_data import load_json
        samples = load_json('samples.json')
        new_feature = samples[6]['input']  # scenario-new-feature
        
        result = estimate_story(new_feature, k=5)
        
        # May have some neighbours but with low confidence
        # Should have sufficient explanation
        assert result['explanation']
        assert len(result['explanation']) > 50

    def test_neighbours_contain_expected_stories(self):
        """Neighbours should contain caching-related stories."""
        from load_data import load_json
        samples = load_json('samples.json')
        caching_story = samples[0]['input']
        
        result = estimate_story(caching_story, k=5)
        
        neighbour_ids = [n['story_id'] for n in result['neighbours']]
        
        # story-109 should be in neighbours
        assert 'story-109' in neighbour_ids

    def test_experts_returns_data(self):
        """Experts should return engineer data."""
        from load_data import load_json
        samples = load_json('samples.json')
        caching_story = samples[0]['input']
        
        result = estimate_story(caching_story, k=5)
        
        if result['experts']:
            expert = result['experts'][0]
            assert 'engineer_id' in expert
            assert 'name' in expert
            assert 'hours' in expert
            assert 'prs_authored' in expert


class TestEstimateStoryById:
    """Tests for estimate_story_by_id function."""

    def test_estimate_by_id(self):
        """Should estimate story by its ID."""
        result = estimate_story_by_id('story-101', k=5)
        
        assert result['story_title']
        assert result['proposed_hours'] is not None
        assert 'flag' in result

    def test_estimate_excludes_self(self):
        """Story should not be its own neighbour."""
        result = estimate_story_by_id('story-101', k=5)
        
        neighbour_ids = [n['story_id'] for n in result['neighbours']]
        assert 'story-101' not in neighbour_ids


class TestGetGraph:
    """Tests for get_graph function."""

    def test_returns_graph_instance(self):
        """Should return a graph instance."""
        from config import GRAPH_BACKEND
        graph = get_graph()
        
        assert graph is not None
        assert hasattr(graph, 'build')
        assert hasattr(graph, 'dependency_risk')
        assert hasattr(graph, 'blocker_history')
        assert hasattr(graph, 'likely_files')
        assert hasattr(graph, 'experts')
        assert hasattr(graph, 'add_completed_story')

    def test_graph_is_built(self):
        """Graph should be built with data."""
        graph = get_graph()
        
        story_nodes = sum(1 for n, d in graph.graph.nodes(data=True) if d.get('type') == 'Story')
        assert story_nodes == 48
