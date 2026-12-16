"""Combine similarity, flagging, and graph signals into estimate_story function."""

from typing import Dict, List, Any, Optional

from load_data import load_json, load_and_enrich_data
from similarity import find_similar, load_history_set
from flagging import flag_estimate, generate_explanation


# Global graph instance (lazy-loaded)
_graph_instance = None


def get_graph():
    """Get or create the graph instance (backend chosen by graph_factory).

    Learned stories (from the learning loop) are applied on every call;
    add_completed_story merges into existing nodes, so this is idempotent.
    """
    global _graph_instance
    
    if _graph_instance is None:
        from graph_factory import get_graph as factory_get_graph
        _graph_instance = factory_get_graph()
        
        # Build the graph with data
        from load_data import load_all_data
        _graph_instance.build(load_all_data())
    
    # Keep the graph in sync with the learning loop
    from learning import apply_learned_stories_to_graph
    apply_learned_stories_to_graph(_graph_instance)
    
    return _graph_instance


def determine_risk_level(labels: List[str], components: List[str], 
                        blocker_history_result: Dict[str, Any],
                        dependency_risk_result: Optional[Dict[str, Any]]) -> tuple:
    """
    Determine risk level based on graph signals.
    
    Returns: (risk_level, reasons)
    """
    reasons = []
    
    # Check for external_dependency in blocker history
    categories = blocker_history_result.get('categories', {})
    if 'external_dependency' in categories:
        reasons.append("Stories with these labels/components have external dependency blockers")
    
    # Check average blocked hours
    avg_blocked = blocker_history_result.get('avg_blocked_hours', 0)
    if avg_blocked >= 2:
        reasons.append(f"Average blocked hours ({avg_blocked:.1f}h) is high")
    
    # Check dependency risk if story exists in graph
    if dependency_risk_result:
        total_blocked = dependency_risk_result.get('total_blocked_hours', 0)
        if total_blocked > 0:
            reasons.append(f"Story has {total_blocked:.1f}h of blocked time from dependencies")
        
        has_external = dependency_risk_result.get('has_external_dependency', False)
        if has_external:
            reasons.append("Dependencies include external dependency blockers")
    
    if not reasons:
        return ('low', [])
    
    if any('external' in r for r in reasons) or avg_blocked >= 2:
        return ('high', reasons)
    elif len(reasons) > 1:
        return ('medium', reasons)
    else:
        return ('low', reasons)


def estimate_story(story: Dict[str, Any], k: int = 5, exclude_ids: set = None) -> Dict[str, Any]:
    """
    Estimate a story by comparing to similar past stories with graph signals.
    
    Args:
        story: Story dict with title, description, labels, components, etc.
        k: Number of similar stories to find
        exclude_ids: Set of story IDs to exclude from results
    
    Returns:
        Dict with all estimation results as specified in section 7.5
    """
    # Get similar stories
    if exclude_ids is None:
        exclude_ids = set()
    
    # Add story ID if available
    story_id = story.get('story_id') or story.get('id')
    if story_id:
        exclude_ids.add(story_id)
    
    similar = find_similar(story, k=k, exclude_ids=exclude_ids)
    
    if not similar:
        return {
            'story_title': story.get('title', ''),
            'proposed_hours': story.get('existing_estimate_hours', story.get('original_estimate_hours', 0)),
            'flag': 'insufficient_history',
            'confidence': 'low',
            'neighbour_stats': {'p25': 0.0, 'median': 0.0, 'p75': 0.0, 'n': 0},
            'neighbours': [],
            'risk': {'level': 'low', 'reasons': ['Insufficient history']},
            'likely_files': [],
            'experts': [],
            'explanation': 'Insufficient similar stories to make a recommendation.'
        }
    
    # Get proposed hours
    proposed_hours = story.get('existing_estimate_hours', story.get('original_estimate_hours', 0))
    
    # Get labels and components
    labels = story.get('labels', [])
    components = story.get('components', [])
    
    # Get graph signals
    graph = get_graph()
    blocker_result = graph.blocker_history(labels, components)
    
    # Get dependency risk if the story already exists in the graph
    dependency_result = None
    if story_id:
        try:
            dependency_result = graph.dependency_risk(story_id)
        except Exception:
            dependency_result = None
    
    # Get likely files
    story_ids = [s['story_id'] for s in similar]
    likely_files = graph.likely_files(story_ids, top_n=5)
    
    # Get experts
    experts = graph.experts(story_ids, top_n=3)
    
    # Run flagging
    result = flag_estimate(proposed_hours, similar)
    
    # Determine risk level from graph signals
    risk_level, risk_reasons = determine_risk_level(
        labels, components, blocker_result, dependency_result
    )
    
    # Build scope creep note (scope_revisions comes from the enriched table)
    enriched = load_and_enrich_data()
    scope_revisions_by_id = dict(zip(enriched['id'], enriched['scope_revisions']))
    scope_revisions_count = sum(
        1 for s in similar if scope_revisions_by_id.get(s['story_id'], 0) > 0
    )
    half_count = len(similar) // 2
    scope_creep_note = ""
    if scope_revisions_count >= half_count and half_count > 0:
        scope_creep_note = "Note: similar stories often changed scope mid-sprint. "
    
    # Generate explanation from the template with graph signals
    base_explanation = generate_explanation(
        proposed_hours, similar,
        result['flag'], result['confidence'],
        result['neighbour_stats']
    )
    
    if risk_reasons:
        explanation = f"{base_explanation} {scope_creep_note}Risk: {risk_level}. {'; '.join(risk_reasons)}"
    else:
        explanation = f"{base_explanation} {scope_creep_note}Risk: low. No significant risk factors detected."
    
    return {
        'story_title': story.get('title', ''),
        'proposed_hours': proposed_hours,
        'flag': result['flag'],
        'confidence': result['confidence'],
        'neighbour_stats': result['neighbour_stats'],
        'neighbours': result['neighbours'],
        'risk': {'level': risk_level, 'reasons': risk_reasons},
        'likely_files': likely_files,
        'experts': experts,
        'explanation': explanation,
    }


def estimate_story_by_id(story_id: str, k: int = 5) -> Dict[str, Any]:
    """Estimate a story by its ID."""
    # Load story from enriched data
    df = load_and_enrich_data()
    story = df[df['id'] == story_id]
    
    if story.empty:
        raise ValueError(f"Story {story_id} not found")
    
    # Convert to dict
    story_dict = story.iloc[0].to_dict()
    
    return estimate_story(story_dict, k=k)
