"""Tests for backtest module."""

import sys
sys.path.insert(0, 'src')

import pytest

from backtest import (
    leave_one_out_evaluation,
    compare_baselines,
    get_baseline_predictions,
)


class TestLeaveOneOutEvaluation:
    """Tests for leave_one_out_evaluation function."""

    def test_returns_valid_structure(self):
        """Should return properly structured results."""
        results = leave_one_out_evaluation()
        
        assert 'total_stories' in results
        assert 'predictors' in results
        assert 'flag_statistics' in results
        
        # Check predictors structure
        for name, data in results['predictors'].items():
            assert 'mae' in data
            assert 'n' in data

    def test_has_minimum_stories(self):
        """Should evaluate a reasonable number of stories."""
        results = leave_one_out_evaluation()
        
        # Should have evaluated most of the 45 history stories
        assert results['total_stories'] >= 40

    def test_mae_values_are_reasonable(self):
        """MAE values should be positive numbers."""
        results = leave_one_out_evaluation()
        
        for name, data in results['predictors'].items():
            if data['n'] > 0:
                assert data['mae'] >= 0, f"{name} should have non-negative MAE"

    def test_predictors_have_data(self):
        """At least some predictors should have valid data."""
        results = leave_one_out_evaluation()
        
        valid_predictors = sum(1 for d in results['predictors'].values() if d['n'] > 0)
        assert valid_predictors >= 2, "Should have data for at least 2 predictors"


class TestCompareBaselines:
    """Tests for compare_baselines function."""

    def test_returns_formatted_string(self):
        """Should return a formatted string with results."""
        output = compare_baselines()
        
        assert isinstance(output, str)
        assert "Leave-One-Out Cross-Validation Results" in output
        assert "Mean Absolute Error" in output
        assert "Winner" in output


class TestGetBaselinePredictions:
    """Tests for get_baseline_predictions function."""

    def test_returns_median_overrun(self):
        """Should return median overrun ratio."""
        results = get_baseline_predictions()
        
        assert 'median_overrun' in results
        assert 'mean_overrun' in results
        
        # Overrun should be >= 1 (actual >= estimate in this dataset)
        assert results['median_overrun'] >= 1.0

    def test_returns_ratio_range(self):
        """Should return min and max ratios."""
        results = get_baseline_predictions()
        
        assert 'min_ratio' in results
        assert 'max_ratio' in results
        assert results['min_ratio'] <= results['max_ratio']
