"""Tests for flagging module."""

import sys
sys.path.insert(0, 'src')

import pytest
import numpy as np

from flagging import (
    calculate_percentiles,
    determine_flag,
    calculate_spread,
    calculate_similarity_threshold,
    determine_confidence,
    determine_flag_with_confidence,
    generate_explanation,
    flag_estimate,
)


class TestCalculatePercentiles:
    """Tests for calculate_percentiles function."""

    def test_basic_percentiles(self):
        """Should calculate p25, median, p75 correctly."""
        hours = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
        p25, median, p75 = calculate_percentiles(hours)
        
        assert p25 == 3.25  # 25th percentile
        assert median == 5.5  # 50th percentile
        assert p75 == 7.75  # 75th percentile

    def test_single_value(self):
        """Should return same value for all percentiles for single item."""
        hours = [5]
        p25, median, p75 = calculate_percentiles(hours)
        assert p25 == 5.0
        assert median == 5.0
        assert p75 == 5.0

    def test_empty_list(self):
        """Should return zeros for empty list."""
        hours = []
        p25, median, p75 = calculate_percentiles(hours)
        assert p25 == 0.0
        assert median == 0.0
        assert p75 == 0.0


class TestDetermineFlag:
    """Tests for determine_flag function."""

    def test_likely_under(self):
        """Should flag as likely_under when below p25."""
        assert determine_flag(2, p25=5, median=7, p75=10) == 'likely_under'

    def test_likely_over(self):
        """Should flag as likely_over when above p75."""
        assert determine_flag(15, p25=5, median=7, p75=10) == 'likely_over'

    def test_consistent(self):
        """Should be consistent when between p25 and p75."""
        assert determine_flag(6, p25=5, median=7, p75=10) == 'consistent'
        assert determine_flag(10, p25=5, median=7, p75=10) == 'consistent'

    def test_boundary_values(self):
        """Should flag correctly at boundary values."""
        # Exactly at p25 -> consistent
        assert determine_flag(5, p25=5, median=7, p75=10) == 'consistent'
        # Exactly at p75 -> consistent
        assert determine_flag(10, p25=5, median=7, p75=10) == 'consistent'


class TestCalculateSpread:
    """Tests for calculate_spread function."""

    def test_normal_spread(self):
        """Should calculate spread correctly."""
        spread = calculate_spread(p25=4, median=6, p75=8)
        assert spread == pytest.approx((8 - 4) / 6, 0.001)  # 4/6 = 0.667

    def test_zero_median(self):
        """Should return infinity for zero median."""
        spread = calculate_spread(p25=0, median=0, p75=10)
        assert spread == float('inf')


class TestDetermineConfidence:
    """Tests for determine_confidence function."""

    def test_high_confidence(self):
        """Should be high with 4+ neighbors, high top similarity, low spread."""
        neighbors = [
            {'similarity': 0.5, 'actual_effort_hours': 5},
            {'similarity': 0.4, 'actual_effort_hours': 6},
            {'similarity': 0.3, 'actual_effort_hours': 7},
            {'similarity': 0.35, 'actual_effort_hours': 8},
            {'similarity': 0.38, 'actual_effort_hours': 9},
        ]
        # This should be high confidence (4+ neighbors >= 0.25, top >= 0.45)
        confidence = determine_confidence(neighbors)
        assert confidence == 'high'

    def test_medium_confidence(self):
        """Should be medium with 2+ neighbors and decent top similarity."""
        neighbors = [
            {'similarity': 0.35, 'actual_effort_hours': 5},
            {'similarity': 0.3, 'actual_effort_hours': 6},
        ]
        confidence = determine_confidence(neighbors)
        assert confidence == 'medium'

    def test_low_confidence_few_neighbors(self):
        """Should be low with fewer than 2 good neighbors."""
        neighbors = [
            {'similarity': 0.2, 'actual_effort_hours': 5},
        ]
        confidence = determine_confidence(neighbors)
        assert confidence == 'low'

    def test_low_confidence_low_top_similarity(self):
        """Should be low even with 2+ neighbors if top similarity is too low."""
        neighbors = [
            {'similarity': 0.28, 'actual_effort_hours': 5},
            {'similarity': 0.25, 'actual_effort_hours': 6},
        ]
        confidence = determine_confidence(neighbors)
        # Top similarity 0.28 < 0.30, so medium threshold not met
        assert confidence == 'low'

    def test_empty_neighbors(self):
        """Should be low confidence with no neighbors."""
        confidence = determine_confidence([])
        assert confidence == 'low'


class TestDetermineFlagWithConfidence:
    """Tests for determine_flag_with_confidence function."""

    def test_high_confidence_flag(self):
        """Should return flag and confidence together."""
        neighbors = [
            {'story_id': 'story-1', 'similarity': 0.5, 'actual_effort_hours': 5},
            {'story_id': 'story-2', 'similarity': 0.45, 'actual_effort_hours': 6},
            {'story_id': 'story-3', 'similarity': 0.4, 'actual_effort_hours': 7},
            {'story_id': 'story-4', 'similarity': 0.35, 'actual_effort_hours': 8},
        ]
        
        flag, confidence, stats = determine_flag_with_confidence(3, neighbors)
        
        assert flag == 'likely_under'  # 3 < p25 (5.75)
        assert confidence == 'high'
        assert stats['n'] == 4
        assert stats['median'] == 6.5

    def test_insufficient_history_low_confidence(self):
        """Should return insufficient_history when confidence is low."""
        neighbors = [
            {'story_id': 'story-1', 'similarity': 0.2, 'actual_effort_hours': 5},
            {'story_id': 'story-2', 'similarity': 0.15, 'actual_effort_hours': 6},
        ]
        
        flag, confidence, stats = determine_flag_with_confidence(3, neighbors)
        
        assert flag == 'insufficient_history'
        assert confidence == 'low'

    def test_no_neighbors(self):
        """Should return insufficient_history for empty neighbors."""
        flag, confidence, stats = determine_flag_with_confidence(3, [])
        
        assert flag == 'insufficient_history'
        assert confidence == 'low'
        assert stats['n'] == 0


class TestGenerateExplanation:
    """Tests for generate_explanation function."""

    def test_high_confidence_under(self):
        """Should generate explanation for high confidence under."""
        neighbors = [
            {'story_id': 'story-1', 'jira_key': 'PROP-109', 'similarity': 0.45, 'actual_effort_hours': 5},
            {'story_id': 'story-2', 'jira_key': 'PROP-110', 'similarity': 0.35, 'actual_effort_hours': 6},
            {'story_id': 'story-3', 'jira_key': 'PROP-111', 'similarity': 0.3, 'actual_effort_hours': 7},
            {'story_id': 'story-4', 'jira_key': 'PROP-112', 'similarity': 0.28, 'actual_effort_hours': 8},
        ]
        
        explanation = generate_explanation(
            proposed_hours=3,
            neighbors=neighbors,
            flag='likely_under',
            confidence='high',
            stats={'p25': 5.5, 'median': 6.5, 'p75': 7.5, 'n': 4}
        )
        
        assert 'looks low' in explanation.lower()
        assert 'median' in explanation.lower()
        assert 'prop-109' in explanation.lower()
        assert 'high' in explanation.lower()

    def test_insufficient_history(self):
        """Should return simple message for insufficient history."""
        explanation = generate_explanation(
            proposed_hours=3,
            neighbors=[],
            flag='insufficient_history',
            confidence='low',
            stats={'p25': 0, 'median': 0, 'p75': 0, 'n': 0}
        )
        
        assert 'insufficient' in explanation.lower()


class TestFlagEstimate:
    """Tests for flag_estimate function."""

    def test_full_flow(self):
        """Should run full flagging pipeline."""
        neighbors = [
            {'story_id': 'story-1', 'jira_key': 'PROP-109', 'similarity': 0.5, 'actual_effort_hours': 5},
            {'story_id': 'story-2', 'jira_key': 'PROP-110', 'similarity': 0.45, 'actual_effort_hours': 6},
            {'story_id': 'story-3', 'jira_key': 'PROP-111', 'similarity': 0.4, 'actual_effort_hours': 7},
            {'story_id': 'story-4', 'jira_key': 'PROP-112', 'similarity': 0.35, 'actual_effort_hours': 8},
        ]
        
        result = flag_estimate(3, neighbors)
        
        assert result['flag'] == 'likely_under'
        assert result['confidence'] == 'high'
        assert 'neighbours' in result
        assert 'explanation' in result
        assert len(result['explanation']) > 0

    def test_result_structure(self):
        """Should return correct result structure."""
        neighbors = [
            {'story_id': 'story-1', 'jira_key': 'PROP-109', 'similarity': 0.5, 'actual_effort_hours': 5},
            {'story_id': 'story-2', 'jira_key': 'PROP-110', 'similarity': 0.45, 'actual_effort_hours': 6},
        ]
        
        result = flag_estimate(3, neighbors)
        
        assert 'flag' in result
        assert 'confidence' in result
        assert 'neighbour_stats' in result
        assert 'neighbours' in result
        assert 'explanation' in result
