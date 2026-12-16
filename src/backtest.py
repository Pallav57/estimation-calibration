"""Leave-one-out evaluation and baseline predictors."""

from typing import Dict, List, Any
import numpy as np

from load_data import load_and_enrich_data, load_all_data
from estimator import estimate_story
from similarity import find_similar


def leave_one_out_evaluation() -> Dict[str, Any]:
    """
    Perform leave-one-out cross-validation on the history set.
    
    For each story in history:
    1. Remove it from history
    2. Find similar stories
    3. Compare predictions to actual
    
    Returns evaluation metrics for multiple predictors.
    """
    df = load_and_enrich_data()
    
    # Get history set (completed stories with actual hours)
    history = df[df['status'] == 'completed'].copy()
    history = history[history['actual_effort_hours'].notna()]
    
    actual_hours = history['actual_effort_hours'].values
    original_estimates = history['original_estimate_hours'].values
    story_points = history['story_points'].values
    
    # Predictors' errors
    pred_median_errors = []
    pred_estimate_errors = []
    pred_points_errors = []
    
    # Flag statistics
    under_flag_count = 0
    over_flag_count = 0
    # True under-estimates: stories where actual > original estimate
    true_under_count = 0
    # How often the likely_under flag caught those
    under_flag_on_true_under = 0
    
    # For each story, do leave-one-out
    for idx, (_, story_row) in enumerate(history.iterrows()):
        story_id = story_row['id']
        actual = story_row['actual_effort_hours']
        original = story_row['original_estimate_hours']
        story_pts = story_row['story_points']
        
        # Get story as dict
        story_dict = story_row.to_dict()
        
        # Get similar stories (excluding this one)
        similar = find_similar(story_dict, k=5, exclude_ids={story_id})
        
        # Predictor 1: median of similar stories
        if similar:
            similar_actuals = [s['actual_effort_hours'] for s in similar if s['actual_effort_hours'] is not None]
            if similar_actuals:
                pred_median = np.median(similar_actuals)
                pred_median_errors.append(abs(pred_median - actual))
        
        # Predictor 2: original estimate * 1.5
        pred_estimate = original * 1.5
        pred_estimate_errors.append(abs(pred_estimate - actual))
        
        # Predictor 3: median of stories with same story_points
        same_points = history[history['story_points'] == story_pts]['actual_effort_hours']
        if len(same_points) >= 2:
            pred_points = same_points.median()
            pred_points_errors.append(abs(pred_points - actual))
        
        # Count flags for likely_under
        if similar:
            actuals = [s['actual_effort_hours'] for s in similar if s['actual_effort_hours'] is not None]
            if actuals:
                p25 = np.percentile(actuals, 25)
                p75 = np.percentile(actuals, 75)
                
                if original < p25:
                    under_flag_count += 1
                if original > p75:
                    over_flag_count += 1
                
                # Track how often the flag catches true under-estimates
                if actual > original:
                    true_under_count += 1
                    if original < p25:
                        under_flag_on_true_under += 1
    
    # Calculate MAE for each predictor
    def mean_absolute_error(errors):
        return np.mean(errors) if errors else float('inf')
    
    results = {
        'total_stories': len(history),
        'predictors': {
            'neighbour_median': {
                'mae': mean_absolute_error(pred_median_errors),
                'n': len(pred_median_errors),
            },
            'estimate_x_1_5': {
                'mae': mean_absolute_error(pred_estimate_errors),
                'n': len(pred_estimate_errors),
            },
            'same_points_median': {
                'mae': mean_absolute_error(pred_points_errors),
                'n': len(pred_points_errors),
            },
        },
        'flag_statistics': {
            'likely_under_count': under_flag_count,
            'likely_over_count': over_flag_count,
            'true_under_count': true_under_count,
            'under_flag_on_true_under': under_flag_on_true_under,
        },
    }
    
    return results


def compare_baselines() -> str:
    """
    Compare baseline predictors and return formatted results.
    
    Returns a formatted table string.
    """
    results = leave_one_out_evaluation()
    
    lines = []
    lines.append("Leave-One-Out Cross-Validation Results")
    lines.append("=" * 50)
    lines.append(f"Stories evaluated: {results['total_stories']}")
    lines.append("")
    lines.append("Mean Absolute Error (hours):")
    lines.append("-" * 30)
    
    for name, data in results['predictors'].items():
        if data['n'] > 0:
            lines.append(f"  {name:25} {data['mae']:.2f}h (n={data['n']})")
        else:
            lines.append(f"  {name:25} N/A (insufficient data)")
    
    lines.append("")
    lines.append("Flag Statistics:")
    lines.append("-" * 30)
    lines.append(f"  likely_under flags: {results['flag_statistics']['likely_under_count']}")
    lines.append(f"  likely_over flags: {results['flag_statistics']['likely_over_count']}")
    flag_stats = results['flag_statistics']
    if flag_stats['true_under_count'] > 0:
        lines.append(
            f"  likely_under flag caught "
            f"{flag_stats['under_flag_on_true_under']}/{flag_stats['true_under_count']} "
            "true under-estimates (actual > estimate)"
        )
    
    # Determine winner
    valid_predictors = {k: v for k, v in results['predictors'].items() if v['n'] > 0}
    winner = min(valid_predictors.items(), key=lambda x: x[1]['mae'])
    
    lines.append("")
    lines.append(f"Winner: {winner[0]} (MAE: {winner[1]['mae']:.2f}h)")
    
    return "\n".join(lines)


def get_baseline_predictions() -> Dict[str, float]:
    """Get team's typical overrun as baseline."""
    df = load_and_enrich_data()
    
    # Calculate median overrun ratio
    history = df[df['status'] == 'completed']
    history = history[history['actual_effort_hours'].notna()]
    
    history = history[history['original_estimate_hours'] > 0]
    
    history['ratio'] = history['actual_effort_hours'] / history['original_estimate_hours']
    
    return {
        'median_overrun': float(history['ratio'].median()),
        'mean_overrun': float(history['ratio'].mean()),
        'min_ratio': float(history['ratio'].min()),
        'max_ratio': float(history['ratio'].max()),
    }
