"""Tests for similarity module."""

import sys
sys.path.insert(0, 'src')

import pytest
import numpy as np

from similarity import (
    build_story_text,
    clean_text,
    SimilaritySearch,
    find_similar,
    find_similar_by_id,
    load_history_set,
)
from load_data import load_json
from load_data import load_all_data


class TestBuildStoryText:
    """Tests for build_story_text function."""

    def test_combines_all_fields(self):
        """Should combine title, description, labels, components, acceptance criteria."""
        story = {
            'title': 'Add search feature',
            'description': 'Implement full-text search',
            'labels': ['python', 'fastapi'],
            'components': ['search'],
            'acceptance_criteria': ['Search works', 'Search is fast'],
        }
        text = build_story_text(story)
        assert 'add search feature' in text.lower()
        assert 'implement full-text search' in text.lower()
        assert 'python' in text.lower()
        assert 'fastapi' in text.lower()
        assert 'search' in text.lower()

    def test_handles_missing_fields(self):
        """Should handle missing fields gracefully."""
        story = {'title': 'Test'}
        text = build_story_text(story)
        assert 'test' in text.lower()


class TestCleanText:
    """Tests for clean_text function."""

    def test_lowercases_text(self):
        """Should convert to lowercase."""
        assert clean_text('HELLO WORLD') == 'hello world'

    def test_removes_special_chars(self):
        """Should remove special characters."""
        assert clean_text('Hello, World!') == 'hello world'

    def test_removes_extra_whitespace(self):
        """Should collapse multiple spaces."""
        assert clean_text('hello   world') == 'hello world'


class TestSimilaritySearch:
    """Tests for SimilaritySearch class."""

    def test_fits_on_history(self):
        """Should fit TF-IDF on history stories."""
        history = load_history_set()
        assert len(history) == 45  # 45 completed stories with actual hours

        search = SimilaritySearch()
        search.fit(history)
        assert search._fitted is True
        assert search.tfidf_matrix is not None

    def test_finds_similar_caching_story(self):
        """Should find story-109 as most similar to caching story."""
        history = load_history_set()
        search = SimilaritySearch()
        search.fit(history)

        # Get the caching story from samples
        samples = load_json('samples.json')
        caching_story = samples[0]['input']

        similar = search.find_similar(caching_story, k=5)
        
        # story-109 should be in results
        story_ids = [s['story_id'] for s in similar]
        assert 'story-109' in story_ids

    def test_excludes_story_127(self):
        """Should exclude story-127 from results."""
        history = load_history_set()
        search = SimilaritySearch()
        search.fit(history)

        # Get the caching story from samples
        samples = load_json('samples.json')
        caching_story = samples[0]['input']

        similar = search.find_similar(caching_story, k=5)
        
        # story-127 should NOT be in results
        story_ids = [s['story_id'] for s in similar]
        assert 'story-127' not in story_ids

    def test_returns_correct_fields(self):
        """Should return expected fields in results."""
        history = load_history_set()
        search = SimilaritySearch()
        search.fit(history)

        samples = load_json('samples.json')
        caching_story = samples[0]['input']

        similar = search.find_similar(caching_story, k=3)
        
        # Check fields
        for s in similar:
            assert 'story_id' in s
            assert 'jira_key' in s
            assert 'title' in s
            assert 'similarity' in s
            assert 'story_points' in s
            assert 'original_estimate_hours' in s
            assert 'actual_effort_hours' in s
            assert 'files_changed' in s
            assert 'blocker_hours' in s

    def test_sorts_by_similarity(self):
        """Results should be sorted by similarity descending."""
        history = load_history_set()
        search = SimilaritySearch()
        search.fit(history)

        samples = load_json('samples.json')
        caching_story = samples[0]['input']

        similar = search.find_similar(caching_story, k=5)
        
        # Check sorted
        similarities = [s['similarity'] for s in similar]
        assert similarities == sorted(similarities, reverse=True)


class TestFindSimilar:
    """Tests for find_similar convenience function."""

    def test_finds_similar_stories(self):
        """Should find similar stories."""
        samples = load_json('samples.json')
        caching_story = samples[0]['input']

        similar = find_similar(caching_story, k=5)
        
        assert len(similar) <= 5
        assert 'story-109' in [s['story_id'] for s in similar]


class TestLoadHistorySet:
    """Tests for load_history_set function."""

    def test_returns_completed_with_actual_hours(self):
        """Should return only completed stories with actual_effort_hours."""
        history = load_history_set()
        
        for story in history:
            assert story['status'] == 'completed'
            assert story['actual_effort_hours'] is not None
        
        assert len(history) == 45
