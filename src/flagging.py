"""Flag estimates as under/over/consistent with confidence level."""

from typing import Dict, List, Any, Tuple

import numpy as np

from config import (
    HIGH_SIMILARITY_THRESHOLD,
    HIGH_NEIGHBOR_COUNT,
    HIGH_SPREAD_THRESHOLD,
)


def calculate_percentiles(actual_hours: List[float]) -> Tuple[float, float, float]:
    """Calculate p25, median, p75 of actual hours."""
    if not actual_hours:
        return (0.0, 0.0, 0.0)
    
    p25 = float(np.percentile(actual_hours, 25))
    median = float(np.percentile(actual_hours, 50))
    p75 = float(np.percentile(actual_hours, 75))
    
    return (p25, median, p75)


def determine_flag(proposed_hours: float, p25: float, median: float, p75: float) -> str:
    """Determine flag based on proposed vs percentile values."""
    if proposed_hours < p25:
        return 'likely_under'
    elif proposed_hours > p75:
        return 'likely_over'
    else:
        return 'consistent'


def calculate_spread(p25: float, median: float, p75: float) -> float:
    """Calculate spread ratio (p75 - p25) / median."""
    if median <= 0:
        return float('inf')
    return (p75 - p25) / median


def calculate_similarity_threshold(neighbors: List[Dict[str, Any]], min_similarity: float = 0.25) -> int:
    """Count neighbors with similarity >= min_similarity."""
    good_neighbors = [n for n in neighbors if n['similarity'] >= min_similarity]
    return len(good_neighbors)


def determine_confidence(neighbors: List[Dict[str, Any]]) -> str:
    """Determine confidence level based on neighbor count and similarity."""
    if not neighbors:
        return 'low'
    
    similarity_values = [n['similarity'] for n in neighbors]
    top_similarity = max(similarity_values)
    
    # Get good neighbors (similarity >= 0.25)
    good_neighbors = [n for n in neighbors if n['similarity'] >= 0.25]
    num_good_neighbors = len(good_neighbors)
    
    # Calculate spread for high confidence check
    actual_hours = [n['actual_effort_hours'] for n in neighbors if n['actual_effort_hours'] is not None]
    if len(actual_hours) >= 2:
        p25, median, p75 = calculate_percentiles(actual_hours)
        spread = calculate_spread(p25, median, p75)
    else:
        spread = float('inf')
    
    # Check high confidence: >= 4 good neighbors, top similarity >= 0.45, spread <= 0.5
    if num_good_neighbors >= HIGH_NEIGHBOR_COUNT and top_similarity >= HIGH_SIMILARITY_THRESHOLD:
        if spread <= HIGH_SPREAD_THRESHOLD:
            return 'high'
    
    # Check medium confidence: >= 2 good neighbors, top similarity >= 0.30
    if num_good_neighbors >= 2 and top_similarity >= 0.30:
        return 'medium'
    
    return 'low'


def determine_flag_with_confidence(
    proposed_hours: float,
    neighbors: List[Dict[str, Any]]
) -> Tuple[str, str, Dict[str, Any]]:
    """
    Determine flag, confidence, and statistics for an estimate.
    
    Returns:
        (flag, confidence, stats) where:
        - flag: 'likely_under', 'likely_over', 'consistent', or 'insufficient_history'
        - confidence: 'high', 'medium', or 'low'
        - stats: dict with p25, median, p75, n
    """
    if not neighbors:
        return ('insufficient_history', 'low', {'p25': 0.0, 'median': 0.0, 'p75': 0.0, 'n': 0})
    
    # Get actual hours from neighbors
    actual_hours = [n['actual_effort_hours'] for n in neighbors if n['actual_effort_hours'] is not None]
    
    if not actual_hours:
        return ('insufficient_history', 'low', {'p25': 0.0, 'median': 0.0, 'p75': 0.0, 'n': 0})
    
    # Calculate percentiles
    p25, median, p75 = calculate_percentiles(actual_hours)
    n = len(actual_hours)
    
    stats = {'p25': p25, 'median': median, 'p75': p75, 'n': n}
    
    # Determine confidence first
    confidence = determine_confidence(neighbors)
    
    # Determine flag
    flag = determine_flag(proposed_hours, p25, median, p75)
    
    # If confidence is low, return insufficient_history
    if confidence == 'low':
        flag = 'insufficient_history'
    
    return (flag, confidence, stats)


def generate_explanation(
    proposed_hours: float,
    neighbors: List[Dict[str, Any]],
    flag: str,
    confidence: str,
    stats: Dict[str, Any]
) -> str:
    """Generate explanation text for the estimate result."""
    n = stats['n']
    median = stats['median']
    p25 = stats['p25']
    p75 = stats['p75']
    
    if not neighbors or n == 0:
        return "Insufficient history to make a recommendation."
    
    # Find top match
    top_match = neighbors[0] if neighbors else None
    
    # Build range text
    if p25 == p75:
        range_text = f"{int(p25)}h"
    else:
        range_text = f"{int(p25)}h to {int(p75)}h"
    
    # Build flag-specific text
    if flag == 'likely_under':
        flag_text = f"Estimate of {proposed_hours}h looks low"
    elif flag == 'likely_over':
        flag_text = f"Estimate of {proposed_hours}h looks high"
    elif flag == 'consistent':
        flag_text = f"Estimate of {proposed_hours}h is consistent"
    else:  # insufficient_history
        return "Insufficient similar stories to make a confident recommendation."
    
    # Build median text
    median_text = f"{n} similar stories took a median of {int(median)}h"
    
    # Build range text
    range_text_full = f"(range {int(p25)} to {int(p75)}h)"
    
    # Build top match text
    if top_match:
        top_match_text = f"Closest match: {top_match['jira_key']} (similarity {top_match['similarity']:.2f})"
    else:
        top_match_text = ""
    
    # Build confidence text
    confidence_text = f"Confidence: {confidence}"
    
    # Combine all parts
    parts = [flag_text, f"{median_text} {range_text_full}.", top_match_text, confidence_text]
    parts = [p for p in parts if p]  # Remove empty strings
    
    return " ".join(parts)


def flag_estimate(
    proposed_hours: float,
    neighbors: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Main function to flag an estimate and generate explanation.
    
    Args:
        proposed_hours: The proposed estimate in hours
        neighbors: List of similar stories with their data
    
    Returns:
        Dict with flag, confidence, stats, neighbors, and explanation
    """
    flag, confidence, stats = determine_flag_with_confidence(proposed_hours, neighbors)
    explanation = generate_explanation(proposed_hours, neighbors, flag, confidence, stats)
    
    return {
        'flag': flag,
        'confidence': confidence,
        'neighbour_stats': stats,
        'neighbours': neighbors,
        'explanation': explanation,
    }
