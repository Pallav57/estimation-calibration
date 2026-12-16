"""Tests for load_data module."""

import sys
sys.path.insert(0, 'src')

import pandas as pd
import pytest

from load_data import (
    load_all_data,
    load_and_enrich_data,
    prepare_pr_stats,
    prepare_blocker_stats,
    prepare_revision_stats,
    prepare_worklog_stats,
)


class TestLoadAllData:
    """Tests for load_all_data function."""

    def test_loads_all_files(self):
        """Should load all 10 JSON files."""
        data = load_all_data()
        expected_keys = {
            'stories', 'pull_requests', 'worklogs', 'story_links',
            'story_blockers', 'story_revisions', 'sprints', 'teams',
            'engineers', 'pr_reviews'
        }
        assert set(data.keys()) == expected_keys

    def test_has_correct_counts(self):
        """Should have correct number of records per file."""
        data = load_all_data()
        assert len(data['stories']) == 48
        assert len(data['pull_requests']) == 43
        # worklogs count may vary; let's just check it's reasonable
        assert 100 <= len(data['worklogs']) <= 120
        assert len(data['story_links']) == 12
        assert len(data['story_blockers']) == 12
        assert len(data['story_revisions']) == 19
        assert len(data['sprints']) == 14
        assert len(data['teams']) == 2
        assert len(data['engineers']) == 9
        assert len(data['pr_reviews']) == 57


class TestLoadAndEnrichData:
    """Tests for load_and_enrich_data function."""

    def test_returns_dataframe(self):
        """Should return a pandas DataFrame."""
        df = load_and_enrich_data()
        assert isinstance(df, pd.DataFrame)

    def test_has_correct_shape(self):
        """Should have 48 rows and expected columns."""
        df = load_and_enrich_data()
        assert df.shape[0] == 48
        assert df.shape[1] >= 30  # At least all original + enriched columns

    def test_enriched_columns_exist(self):
        """Should have all enriched columns."""
        df = load_and_enrich_data()
        expected_cols = [
            'pr_count', 'files_changed', 'lines_changed', 'commit_count',
            'review_comments', 'blocker_hours', 'blocker_count', 'scope_revisions',
            'estimate_revisions', 'worklog_hours', 'engineer_count', 'estimate_ratio'
        ]
        for col in expected_cols:
            assert col in df.columns, f"Missing column: {col}"

    def test_worklog_hours_equals_actual(self):
        """worklog_hours should equal actual_effort_hours for completed stories."""
        df = load_and_enrich_data()
        completed = df[df['status'] == 'completed']
        with_actuals = completed[completed['actual_effort_hours'].notna()]
        diffs = abs(with_actuals['worklog_hours'] - with_actuals['actual_effort_hours'])
        assert (diffs < 0.001).all(), "worklog_hours should equal actual_effort_hours"

    def test_pr_count_is_42(self):
        """42 stories should have PRs."""
        df = load_and_enrich_data()
        assert (df['pr_count'] > 0).sum() == 42

    def test_story_126_no_actual_hours(self):
        """story-126 should have no actual_effort_hours."""
        df = load_and_enrich_data()
        story_126 = df[df['id'] == 'story-126']
        assert len(story_126) == 1
        actual = story_126.iloc[0]['actual_effort_hours']
        assert actual is None or pd.isna(actual)

    def test_story_127_in_progress(self):
        """story-127 should have status 'in_progress'."""
        df = load_and_enrich_data()
        story_127 = df[df['id'] == 'story-127']
        assert story_127.iloc[0]['status'] == 'in_progress'

    def test_story_221_todo(self):
        """story-221 should have status 'todo'."""
        df = load_and_enrich_data()
        story_221 = df[df['id'] == 'story-221']
        assert story_221.iloc[0]['status'] == 'todo'


class TestPreparePRStats:
    """Tests for prepare_pr_stats function."""

    def test_counts_prs_per_story(self):
        """Should count PRs per story correctly."""
        # Mock PR data
        prs = [
            {'story_links': [{'story_id': 'story-1', 'link_source': 'pr_title'}], 'commit_count': 3, 'review_comment_count': 2, 'files': [{'additions': 10, 'deletions': 5}]},
            {'story_links': [{'story_id': 'story-1', 'link_source': 'pr_title'}], 'commit_count': 2, 'review_comment_count': 1, 'files': [{'additions': 5, 'deletions': 2}]},
        ]
        stats = prepare_pr_stats(prs)
        assert stats['story-1']['pr_count'] == 2
        assert stats['story-1']['commit_count'] == 5
        assert stats['story-1']['review_comments'] == 3
        assert stats['story-1']['files_changed'] == 2
        assert stats['story-1']['lines_changed'] == 22  # (10+5) + (5+2) = 22


class TestPrepareWorklogStats:
    """Tests for prepare_worklog_stats function."""

    def test_counts_hours_and_engineers(self):
        """Should count hours and unique engineers per story."""
        worklogs = [
            {'story_id': 'story-1', 'engineer_id': 'eng-1', 'hours': 4},
            {'story_id': 'story-1', 'engineer_id': 'eng-2', 'hours': 2},
            {'story_id': 'story-1', 'engineer_id': 'eng-1', 'hours': 1},  # Same engineer
            {'story_id': 'story-2', 'engineer_id': 'eng-1', 'hours': 3},
        ]
        stats = prepare_worklog_stats(worklogs)
        assert stats['story-1']['total_hours'] == 7
        assert stats['story-1']['engineer_count'] == 2
        assert stats['story-2']['total_hours'] == 3
        assert stats['story-2']['engineer_count'] == 1


class TestPrepareBlockerStats:
    """Tests for prepare_blocker_stats function."""

    def test_counts_blockers_per_story(self):
        """Should count blockers and track categories."""
        blockers = [
            {'story_id': 'story-1', 'category': 'external_dependency', 'blocked_hours': 4},
            {'story_id': 'story-1', 'category': 'external_dependency', 'blocked_hours': 2},
            {'story_id': 'story-1', 'category': 'technical', 'blocked_hours': 3},
            {'story_id': 'story-2', 'category': 'environment', 'blocked_hours': 1},
        ]
        stats = prepare_blocker_stats(blockers)
        assert stats['story-1']['total_hours'] == 9
        assert stats['story-1']['count'] == 3
        assert stats['story-1']['categories']['external_dependency'] == 2
        assert stats['story-1']['categories']['technical'] == 1


class TestPrepareRevisionStats:
    """Tests for prepare_revision_stats function."""

    def test_counts_revisions_by_type(self):
        """Should count scope and estimate revisions separately."""
        revisions = [
            {'story_id': 'story-1', 'field_name': 'acceptance_criteria'},
            {'story_id': 'story-1', 'field_name': 'acceptance_criteria'},
            {'story_id': 'story-1', 'field_name': 'original_estimate_hours'},
            {'story_id': 'story-1', 'field_name': 'story_points'},
            {'story_id': 'story-2', 'field_name': 'acceptance_criteria'},
        ]
        stats = prepare_revision_stats(revisions)
        assert stats['story-1']['scope_revisions'] == 2
        assert stats['story-1']['estimate_revisions'] == 2
        assert stats['story-2']['scope_revisions'] == 1
