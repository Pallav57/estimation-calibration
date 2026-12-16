"""Sprint-level analysis and commitment check."""

from typing import Dict, List, Any
import pandas as pd

from config import DATA_RAW, DATA_PROCESSED
from load_data import load_and_enrich_data, load_all_data
from estimator import estimate_story


def get_sprint_stories(sprint_id: str) -> pd.DataFrame:
    """Get all stories for a sprint."""
    df = load_and_enrich_data()
    return df[df['sprint_id'] == sprint_id].copy()


def get_team_sprint_history(team_id: str) -> Dict[str, float]:
    """
    Get total actual hours per completed sprint for a team.
    
    Returns: {sprint_id: total_hours, ...}
    """
    df = load_and_enrich_data()
    history = {}
    
    # Get completed sprints for this team
    sprints = load_all_data()['sprints']
    team_sprints = [s for s in sprints if s['team_id'] == team_id]
    
    for sprint in team_sprints:
        sprint_id = sprint['id']
        sprint_stories = df[df['sprint_id'] == sprint_id]
        
        # Sum actual hours for completed stories
        total = sprint_stories[sprint_stories['status'] == 'completed']['actual_effort_hours'].sum()
        
        if total > 0:
            history[sprint_id] = float(total)
    
    return history


def analyze_sprint(sprint_id: str, exclude_from_history: set = None) -> Dict[str, Any]:
    """
    Analyze a sprint's commitment and provide risk signal.
    
    Args:
        sprint_id: The sprint to analyze
        exclude_from_history: Story IDs to exclude from their own history
    
    Returns:
        Dict with sprint analysis results
    """
    if exclude_from_history is None:
        exclude_from_history = set()
    
    # Get stories for this sprint
    df = get_sprint_stories(sprint_id)
    
    if df.empty:
        return {
            'sprint_id': sprint_id,
            'story_count': 0,
            'committed_hours': 0,
            'evidence_adjusted_hours': 0,
            'flag_counts': {},
            'signal': 'no_stories',
            'confidence': 'low',
            'message': 'No stories found for this sprint',
        }
    
    # Run estimate_story for each planned story
    results = []
    for _, story in df.iterrows():
        story_dict = story.to_dict()
        
        # Exclude this story from its own history
        exclude = exclude_from_history.copy()
        exclude.add(story['id'])
        
        try:
            result = estimate_story(story_dict, k=5, exclude_ids=exclude)
            results.append(result)
        except Exception as e:
            # If estimation fails, use original estimate
            results.append({
                'story_title': story_dict['title'],
                'proposed_hours': story_dict.get('original_estimate_hours', 0),
                'flag': 'insufficient_history',
                'confidence': 'low',
                'neighbour_stats': {'median': 0},
            })
    
    # Count flags
    flag_counts = {}
    for r in results:
        flag = r['flag']
        flag_counts[flag] = flag_counts.get(flag, 0) + 1
    
    # Calculate committed hours (sum of original estimates)
    committed_hours = df['original_estimate_hours'].sum()
    
    # Calculate evidence-adjusted hours
    # For likely_under: use neighbour median
    # Otherwise: use original estimate
    evidence_adjusted = 0.0
    for result in results:
        if result['flag'] == 'likely_under':
            median = result['neighbour_stats'].get('median', result['proposed_hours'])
            evidence_adjusted += median
        else:
            evidence_adjusted += result['proposed_hours']
    
    evidence_adjusted = float(evidence_adjusted)
    
    # Get team history for this sprint
    # Find team from first story
    team_id = df.iloc[0]['team_id'] if not df.empty else 'team-backend'
    
    team_history = get_team_sprint_history(team_id)
    
    # Calculate p25 and p75 of team's historical sprint totals
    if team_history:
        historic_totals = list(team_history.values())
        import numpy as np
        p25 = float(np.percentile(historic_totals, 25))
        p75 = float(np.percentile(historic_totals, 75))
    else:
        p25 = 0
        p75 = 0
    
    # Determine signal and reason
    # Risk if: evidence_adjusted > p75 OR at least 1/3 stories are likely_under (with min 3 stories)
    likely_under_count = flag_counts.get('likely_under', 0)
    third_of_stories = len(results) / 3
    
    # Only flag risky if evidence_adjusted > p75 OR (1/3+ stories are likely_under AND we have >= 3 stories)
    if evidence_adjusted > p75 or (likely_under_count >= third_of_stories and len(results) >= 3):
        signal = 'risky'
        # Determine the specific reason
        if evidence_adjusted > p75:
            reason = "evidence-adjusted hours exceed team's p75"
        else:
            reason = f"{likely_under_count} of {len(results)} stories are likely under-estimated"
    elif evidence_adjusted < p25:
        signal = 'under_committed'
        reason = "evidence-adjusted hours below team's p25"
    else:
        signal = 'realistic'
        reason = "Commitment matches historical performance"
    
    return {
        'sprint_id': sprint_id,
        'team_id': team_id,
        'story_count': len(results),
        'committed_hours': float(committed_hours),
        'evidence_adjusted_hours': evidence_adjusted,
        'flag_counts': flag_counts,
        'signal': signal,
        'reason': reason,  # NEW: specific reason for the signal
        'confidence': 'low',  # Only 6-7 sprints per team
        'historic_p25': p25,
        'historic_p75': p75,
    }


def get_sprints_for_team(team_id: str) -> List[Dict[str, Any]]:
    """Get all sprints for a team."""
    data = load_all_data()
    return [s for s in data['sprints'] if s['team_id'] == team_id]
