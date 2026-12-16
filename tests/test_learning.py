"""Tests for learning module."""

import sys
sys.path.insert(0, 'src')

import pytest
import json
import os
from pathlib import Path

from learning import learn_from_completed, get_learned_stories, add_learned_stories_to_history
from config import DATA_PROCESSED


def cleanup_learned_stories():
    """Clean up learned_stories.json if it exists."""
    path = Path('data/processed/learned_stories.json')
    if path.exists():
        path.unlink()


class TestLearnFromCompleted:
    """Tests for learn_from_completed function."""

    def test_saves_to_processed(self):
        """Should save to data/processed/learned_stories.json."""
        # Clean up first
        cleanup_learned_stories()
        
        # Get scenario-learning structure
        samples = json.load(open('data/raw/samples.json', 'r'))
        learning = samples[8]['complete_story']
        
        # First call creates the file
        result = learn_from_completed(learning)
        
        assert result['learned_stories_count'] == 1
        assert Path('data/processed/learned_stories.json').exists()
        
        # Clean up
        cleanup_learned_stories()

    def test_does_not_write_to_raw(self):
        """Should never write to data/raw directory."""
        cleanup_learned_stories()
        
        samples = json.load(open('data/raw/samples.json', 'r'))
        learning = samples[8]['complete_story']
        
        # Get original file count in data/raw
        raw_count = len(list(Path('data/raw').glob('*.json')))
        
        result = learn_from_completed(learning)
        
        # Check no new files in raw
        new_raw_count = len(list(Path('data/raw').glob('*.json')))
        assert new_raw_count == raw_count
        
        # Clean up
        cleanup_learned_stories()

    def test_adds_completed_story_to_graph(self):
        """Should add story to graph via add_completed_story."""
        cleanup_learned_stories()
        
        samples = json.load(open('data/raw/samples.json', 'r'))
        learning = samples[8]['complete_story']
        
        result = learn_from_completed(learning)
        
        assert result['graph_updated'] is True
        
        # Clean up
        cleanup_learned_stories()


class TestGetLearnedStories:
    """Tests for get_learned_stories function."""

    def test_returns_empty_when_no_file(self):
        """Should return empty list when no learned_stories.json exists."""
        # Remove file if exists
        path = Path('data/processed/learned_stories.json')
        if path.exists():
            path.unlink()
        
        stories = get_learned_stories()
        assert stories == []

    def test_returns_stored_stories(self):
        """Should return stories from file."""
        # Create a test file
        path = Path('data/processed/learned_stories.json')
        test_data = [{'story_id': 'test-1', 'actual_hours': 5}]
        with open(path, 'w') as f:
            json.dump(test_data, f)
        
        stories = get_learned_stories()
        assert len(stories) == 1
        assert stories[0]['story_id'] == 'test-1'
        
        # Clean up
        path.unlink()


class TestLearningLoopAcceptance:
    """Acceptance test from the spec (section 7.6): after learning
    PROP-127 (actual 8h), running scenario-followup (3h estimate) lists
    PROP-127 among the nearest neighbours and the neighbour median does
    not decrease."""

    def test_learned_story_appears_in_followup(self):
        cleanup_learned_stories()
        try:
            import numpy as np
            from similarity import find_similar

            samples = json.load(open('data/raw/samples.json', 'r'))
            learning = next(s for s in samples if s['id'] == 'scenario-learning')['complete_story']
            followup = next(s for s in samples if s['id'] == 'scenario-followup')['input']

            # Baseline before learning
            before = find_similar(followup, k=5)
            before_actuals = [n['actual_effort_hours'] for n in before if n['actual_effort_hours'] is not None]
            median_before = float(np.median(before_actuals))

            # Learn the completed story
            learn_from_completed(learning)

            # The follow-up estimate must now see PROP-127 (story-127)
            after = find_similar(followup, k=5)
            after_ids = [n['story_id'] for n in after]
            assert 'story-127' in after_ids, (
                f"Learned story-127 should be among follow-up neighbours, got {after_ids}"
            )

            # The neighbour median must not decrease
            after_actuals = [n['actual_effort_hours'] for n in after if n['actual_effort_hours'] is not None]
            median_after = float(np.median(after_actuals))
            assert median_after >= median_before, (
                f"Neighbour median decreased after learning: {median_before} -> {median_after}"
            )
        finally:
            cleanup_learned_stories()


class TestAddLearnedStoriesToHistory:
    """Tests for add_learned_stories_to_history function."""

    def test_adds_learned_stories(self):
        """Should add learned stories to history."""
        cleanup_learned_stories()
        
        samples = json.load(open('data/raw/samples.json', 'r'))
        learning = samples[8]['complete_story']
        
        # Learn a story
        learn_from_completed(learning)
        
        # Get initial history count
        from load_data import load_all_data
        initial_count = len(load_all_data()['stories'])
        
        # Add learned stories to history
        history = add_learned_stories_to_history([])
        assert len(history) >= 1
        
        # Clean up
        cleanup_learned_stories()
