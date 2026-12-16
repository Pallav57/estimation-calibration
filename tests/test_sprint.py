"""Tests for sprint module."""

import sys
sys.path.insert(0, 'src')

import pytest
import numpy as np

from sprint import (
    analyze_sprint,
    get_sprint_stories,
    get_team_sprint_history,
    get_sprints_for_team,
)


class TestGetSprintStories:
    """Tests for get_sprint_stories function."""

    def test_returns_stories_for_sprint(self):
        """Should return stories for given sprint ID."""
        stories = get_sprint_stories('team-backend-sprint-1')
        
        assert len(stories) > 0
        assert all(stories['sprint_id'] == 'team-backend-sprint-1')


class TestGetTeamSprintHistory:
    """Tests for get_team_sprint_history function."""

    def test_returns_history_for_team(self):
        """Should return sprint totals for team."""
        history = get_team_sprint_history('team-backend')
        
        # Should have multiple sprints
        assert len(history) >= 1
        for sprint_id, total in history.items():
            assert isinstance(sprint_id, str)
            assert isinstance(total, float)
            assert total >= 0


class TestAnalyzeSprint:
    """Tests for analyze_sprint function."""

    def test_analyzes_existing_sprint(self):
        """Should analyze a sprint with stories."""
        # Use a sprint that exists
        result = analyze_sprint('team-backend-sprint-3')
        
        assert 'sprint_id' in result
        assert 'story_count' in result
        assert 'committed_hours' in result
        assert 'evidence_adjusted_hours' in result
        assert 'flag_counts' in result
        assert 'signal' in result
        assert 'confidence' in result
        assert result['confidence'] == 'low'

    def test_handles_sprint_with_no_stories(self):
        """Should handle sprint that doesn't exist."""
        result = analyze_sprint('nonexistent-sprint')
        
        assert result['story_count'] == 0
        assert result['signal'] == 'no_stories'

    def test_signal_calculation(self):
        """Signal should be based on evidence-adjusted vs historic."""
        result = analyze_sprint('team-backend-sprint-3')
        
        # Signal should be one of the valid values
        assert result['signal'] in ('risky', 'under_committed', 'realistic', 'no_stories')
        # Reason should be present
        assert 'reason' in result

    def test_single_story_under_committed_not_risky(self):
        """Regression test: 1 story with likely_under should be under_committed if evidence_adjusted < p25."""
        result = analyze_sprint('team-backend-sprint-7')
        
        # If there's 1 story with likely_under, verify the signal is correct
        if result['story_count'] == 1 and result['flag_counts'].get('likely_under', 0) == 1:
            # With evidence_adjusted < p25, signal should be under_committed
            assert result['signal'] == 'under_committed', (
                f"Expected 'under_committed' but got '{result['signal']}'. "
                f"evidence_adjusted={result['evidence_adjusted_hours']}, "
                f"historic_p25={result.get('historic_p25', 'N/A')}, "
                f"historic_p75={result.get('historic_p75', 'N/A')}, "
                f"likely_under_count={result['flag_counts'].get('likely_under', 0)}"
            )

    def test_sprint_reason_reflects_actual_condition(self):
        """Test that sprint reason correctly reflects the condition that triggered the signal."""
        result = analyze_sprint('team-backend-sprint-3')
        
        signal = result['signal']
        evidence = result['evidence_adjusted_hours']
        p25 = result.get('historic_p25', 0)
        p75 = result.get('historic_p75', 0)
        
        if signal == 'under_committed':
            # Should mention below p25
            assert 'p25' in result['reason'].lower(), (
                f"under_committed should mention p25, got: {result['reason']}"
            )
            assert evidence < p25, "Signal should only be under_committed if evidence < p25"
        elif signal == 'realistic':
            # Should be neither risky nor under_committed
            assert evidence >= p25, "Realistic sprint should have evidence >= p25"
            assert evidence <= p75, "Realistic sprint should have evidence <= p75"
        elif signal == 'risky':
            # Should be either evidence > p75 OR likely_under threshold met
            if evidence > p75:
                # Should mention p75
                assert 'p75' in result['reason'].lower(), (
                    f"risky due to p75 should mention p75, got: {result['reason']}"
                )
            else:
                # Should mention likely_under stories
                assert 'under' in result['reason'].lower() or 'likely' in result['reason'].lower(), (
                    f"risky due to likely_under should mention it, got: {result['reason']}"
                )

    def test_single_story_under_committed_not_risky(self):
        """Regression test: 1 story with likely_under should be under_committed if evidence_adjusted < p25."""
        result = analyze_sprint('team-backend-sprint-7')
        
        # If there's 1 story with likely_under, verify the signal is correct
        if result['story_count'] == 1 and result['flag_counts'].get('likely_under', 0) == 1:
            # With evidence_adjusted < p25, signal should be under_committed
            assert result['signal'] == 'under_committed', (
                f"Expected 'under_committed' but got '{result['signal']}'. "
                f"evidence_adjusted={result['evidence_adjusted_hours']}, "
                f"historic_p25={result.get('historic_p25', 'N/A')}, "
                f"historic_p75={result.get('historic_p75', 'N/A')}, "
                f"likely_under_count={result['flag_counts'].get('likely_under', 0)}"
            )


class TestGetSprintsForTeam:
    """Tests for get_sprints_for_team function."""

    def test_returns_sprints_for_team(self):
        """Should return sprints for given team."""
        sprints = get_sprints_for_team('team-backend')
        
        assert len(sprints) > 0
        assert all(s['team_id'] == 'team-backend' for s in sprints)

    def test_returns_correct_sprint_count(self):
        """Should return 7 sprints for each team."""
        backend_sprints = get_sprints_for_team('team-backend')
        integrations_sprints = get_sprints_for_team('team-integrations')
        
        assert len(backend_sprints) == 7
        assert len(integrations_sprints) == 7
