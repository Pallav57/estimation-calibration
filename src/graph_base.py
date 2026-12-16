"""Graph database interface definition.

This module defines the interface that all graph backends must implement.
"""

from typing import Dict, List, Any


class GraphInterface:
    """Base class for graph database implementations.
    
    All backend implementations (NetworkX, Neo4j) must implement these methods:
    - build(data)
    - dependency_risk(story_id)
    - blocker_history(labels, components)
    - likely_files(story_ids, top_n)
    - experts(story_ids, top_n)
    - add_completed_story(story, prs, blockers, worklogs)
    """
    
    def build(self, data: Dict[str, Any]) -> None:
        """Load all nodes and relationships. Must be idempotent."""
        raise NotImplementedError
    
    def dependency_risk(self, story_id: str) -> Dict[str, Any]:
        """Get dependency risk for a story.
        
        Returns:
            {
                "depends_on": [story ids, up to 2 hops],
                "blockers": [{"story_id", "category", "blocked_hours"}],
                "total_blocked_hours": float,
                "has_external_dependency": bool
            }
        """
        raise NotImplementedError
    
    def blocker_history(self, labels: List[str], components: List[str]) -> Dict[str, Any]:
        """Get blocker history for stories with given labels/components.
        
        Returns:
            {
                "n_stories": int,
                "n_with_blockers": int,
                "avg_blocked_hours": float,
                "categories": {"category_name": count, ...},
                "example_story_ids": [...]
            }
        """
        raise NotImplementedError
    
    def likely_files(self, story_ids: List[str], top_n: int = 5) -> List[Any]:
        """Get files most often touched by PRs of given stories.
        
        Returns:
            [(path, count), ...]
        """
        raise NotImplementedError
    
    def experts(self, story_ids: List[str], top_n: int = 3) -> List[Dict[str, Any]]:
        """Get engineers ranked by hours logged on given stories.
        
        Returns:
            [{"engineer_id", "name", "hours", "prs_authored"}, ...]
        """
        raise NotImplementedError
    
    def add_completed_story(self, story: Dict[str, Any], prs: List[Dict[str, Any]], 
                           blockers: List[Dict[str, Any]], worklogs: List[Dict[str, Any]]) -> None:
        """Add a newly completed story to the graph."""
        raise NotImplementedError
