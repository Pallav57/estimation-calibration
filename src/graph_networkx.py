"""NetworkX-based graph implementation.

Implements the GraphInterface using NetworkX for in-memory graph storage.
"""

from collections import defaultdict
from typing import Dict, List, Any, Set, Tuple

import networkx as nx

from config import DATA_RAW
from load_data import load_all_data


class NetworkXGraph:
    """NetworkX-based graph implementation for story relationships."""
    
    def __init__(self):
        self.graph = nx.DiGraph()
        self._built = False
    
    def build(self, data: Dict[str, Any] = None) -> None:
        """Load all nodes and relationships. Must be idempotent (uses MERGE pattern)."""
        if self._built:
            return
        
        if data is None:
            data = load_all_data()
        
        stories = data['stories']
        pull_requests = data['pull_requests']
        worklogs = data['worklogs']
        story_links = data['story_links']
        story_blockers = data['story_blockers']
        story_revisions = data['story_revisions']
        sprints = data['sprints']
        teams = data['teams']
        engineers = data['engineers']
        
        # Pre-compute enriched story data
        story_data = {s['id']: s for s in stories}
        
        # Calculate scope revisions (acceptance_criteria changes)
        scope_revisions = defaultdict(int)
        estimate_revisions = defaultdict(int)
        for rev in story_revisions:
            field = rev.get('field_name', '')
            story_id = rev.get('story_id')
            if field == 'acceptance_criteria':
                scope_revisions[story_id] += 1
            elif field in ('original_estimate_hours', 'story_points'):
                estimate_revisions[story_id] += 1
        
        # Build Story nodes
        for story in stories:
            self.graph.add_node(
                story['id'],
                type='Story',
                jira_key=story.get('jira_key', ''),
                title=story.get('title', ''),
                issue_type=story.get('issue_type', ''),
                category=story.get('category', ''),
                story_points=story.get('story_points'),
                original_estimate_hours=story.get('original_estimate_hours'),
                actual_effort_hours=story.get('actual_effort_hours'),
                status=story.get('status', ''),
                scope_revisions=scope_revisions[story['id']],
                estimate_revisions=estimate_revisions[story['id']],
            )
        
        # Build PR nodes
        for pr in pull_requests:
            pr_id = f"pr-{pr['pr_number']}"
            self.graph.add_node(
                pr_id,
                type='PR',
                pr_number=pr['pr_number'],
                title=pr.get('title', ''),
                commit_count=pr.get('commit_count', 0),
                review_comment_count=pr.get('review_comment_count', 0),
            )
            
            # PR -> Story relationship
            for link in pr.get('story_links', []):
                story_id = link.get('story_id')
                if story_id and self.graph.has_node(story_id):
                    self.graph.add_edge(pr_id, story_id, type='IMPLEMENTS')
            
            # PR -> Files relationships
            for f in pr.get('files', []):
                file_path = f.get('file_path', '')
                if file_path:
                    file_node = f"file-{file_path.replace('/', '-')}"
                    self.graph.add_node(
                        file_node,
                        type='File',
                        path=file_path
                    )
                    self.graph.add_edge(
                        pr_id, file_node,
                        type='TOUCHES',
                        additions=f.get('additions', 0),
                        deletions=f.get('deletions', 0),
                        change_type=f.get('change_type', ''),
                    )
        
        # Build Engineer nodes
        for eng in engineers:
            self.graph.add_node(
                eng['id'],
                type='Engineer',
                name=eng.get('name', ''),
            )
        
        # Build Team nodes
        for team in teams:
            self.graph.add_node(
                team['id'],
                type='Team',
                name=team.get('name', ''),
            )
        
        # Build Sprint nodes
        for sprint in sprints:
            self.graph.add_node(
                sprint['id'],
                type='Sprint',
                name=sprint.get('name', ''),
            )
        
        # Build Component nodes
        components = set()
        for story in stories:
            components.update(story.get('components', []))
        for comp in components:
            self.graph.add_node(comp, type='Component', name=comp)
        
        # Build Label nodes
        labels = set()
        for story in stories:
            labels.update(story.get('labels', []))
        for label in labels:
            self.graph.add_node(label, type='Label', name=label)
        
        # Build Blocker nodes
        for blocker in story_blockers:
            blocker_id = f"blk-{blocker['id']}"
            self.graph.add_node(
                blocker_id,
                type='Blocker',
                category=blocker.get('category', ''),
                blocked_hours=blocker.get('blocked_hours', 0),
                description=blocker.get('description', ''),
            )
        
        # PR -> Engineer relationships (AUTHORED)
        for pr in pull_requests:
            pr_id = f"pr-{pr['pr_number']}"
            author_id = pr.get('author_id')
            if author_id and self.graph.has_node(author_id):
                self.graph.add_edge(author_id, pr_id, type='AUTHORED')
        
        # Engineer -> PR relationships (REVIEWED) from pr_reviews.json
        for review in data.get('pr_reviews', []):
            reviewer_id = review.get('reviewer_id')
            pr_id = review.get('pr_id')  # PR node ids are the PR ids (e.g. 'pr-1')
            if (reviewer_id and pr_id and self.graph.has_node(reviewer_id)
                    and self.graph.has_node(pr_id)
                    and self.graph.nodes[pr_id].get('type') == 'PR'):
                self.graph.add_edge(
                    reviewer_id, pr_id,
                    type='REVIEWED',
                    state=review.get('state', ''),
                )
        
        # Engineer -> Team relationship
        for eng in engineers:
            team_id = eng.get('team_id')
            if team_id and self.graph.has_node(team_id):
                self.graph.add_edge(eng['id'], team_id, type='MEMBER_OF')
        
        # Story -> Team relationship
        for story in stories:
            team_id = story.get('team_id')
            if team_id and self.graph.has_node(team_id):
                self.graph.add_edge(story['id'], team_id, type='OWNED_BY')
        
        # Story -> Sprint relationship
        for story in stories:
            sprint_id = story.get('sprint_id')
            if sprint_id and self.graph.has_node(sprint_id):
                self.graph.add_edge(story['id'], sprint_id, type='IN_SPRINT')
        
        # Story -> Component relationships
        for story in stories:
            story_id = story['id']
            for comp in story.get('components', []):
                if self.graph.has_node(comp):
                    self.graph.add_edge(story_id, comp, type='HAS_COMPONENT')
        
        # Story -> Label relationships
        for story in stories:
            story_id = story['id']
            for label in story.get('labels', []):
                if self.graph.has_node(label):
                    self.graph.add_edge(story_id, label, type='HAS_LABEL')
        
        # Story -> Story relationships (DEPENDS_ON, RELATES_TO)
        for link in story_links:
            source = link.get('source_story_id')
            target = link.get('target_story_id')
            link_type = link.get('link_type', '')
            
            if source and target and self.graph.has_node(source) and self.graph.has_node(target):
                if link_type == 'depends_on':
                    self.graph.add_edge(source, target, type='DEPENDS_ON')
                elif link_type == 'relates_to':
                    self.graph.add_edge(source, target, type='RELATES_TO')
        
        # Story -> Blocker relationships
        for blocker in story_blockers:
            story_id = blocker.get('story_id')
            blocker_id = f"blk-{blocker['id']}"
            if story_id and self.graph.has_node(story_id) and self.graph.has_node(blocker_id):
                self.graph.add_edge(story_id, blocker_id, type='HAS_BLOCKER')
        
        # Engineer -> Story relationships (LOGGED)
        for worklog in worklogs:
            story_id = worklog.get('story_id')
            engineer_id = worklog.get('engineer_id')
            hours = worklog.get('hours', 0)
            
            if story_id and engineer_id:
                # Create edge if it doesn't exist, update hours
                if self.graph.has_edge(engineer_id, story_id):
                    existing_hours = self.graph[engineer_id][story_id].get('hours', 0)
                    self.graph[engineer_id][story_id]['hours'] = existing_hours + hours
                else:
                    self.graph.add_edge(
                        engineer_id, story_id,
                        type='LOGGED',
                        hours=hours
                    )
        
        self._built = True
    
    def dependency_risk(self, story_id: str) -> Dict[str, Any]:
        """Get dependency risk for a story."""
        if not self.graph.has_node(story_id):
            return {
                'depends_on': [],
                'blockers': [],
                'total_blocked_hours': 0.0,
                'has_external_dependency': False,
            }
        
        # Find stories this one depends on, following DEPENDS_ON edges
        # for at most 2 hops (spec section 6.4).
        depends_on = []
        current_level = [story_id]
        for _ in range(2):
            next_level = []
            for source in current_level:
                for target in self.graph.successors(source):
                    if self.graph.nodes[target].get('type') != 'Story':
                        continue
                    edge_type = self.graph.get_edge_data(source, target, {}).get('type')
                    if edge_type != 'DEPENDS_ON':
                        continue
                    if target not in depends_on:
                        depends_on.append(target)
                        next_level.append(target)
            current_level = next_level
        
        # Get blockers for this story and its dependencies
        all_blockers = []
        total_blocked = 0.0
        has_external = False
        
        # Check this story's blockers
        for neighbor in self.graph.successors(story_id):
            if self.graph.nodes[neighbor].get('type') == 'Blocker':
                blocker = self.graph.nodes[neighbor]
                all_blockers.append({
                    'story_id': story_id,
                    'category': blocker.get('category', ''),
                    'blocked_hours': blocker.get('blocked_hours', 0),
                })
                total_blocked += blocker.get('blocked_hours', 0)
                if blocker.get('category') == 'external_dependency':
                    has_external = True
        
        # Check dependency blockers
        for dep_id in depends_on:
            for neighbor in self.graph.successors(dep_id):
                if self.graph.nodes[neighbor].get('type') == 'Blocker':
                    blocker = self.graph.nodes[neighbor]
                    all_blockers.append({
                        'story_id': dep_id,
                        'category': blocker.get('category', ''),
                        'blocked_hours': blocker.get('blocked_hours', 0),
                    })
                    total_blocked += blocker.get('blocked_hours', 0)
                    if blocker.get('category') == 'external_dependency':
                        has_external = True
        
        return {
            'depends_on': depends_on,
            'blockers': all_blockers,
            'total_blocked_hours': total_blocked,
            'has_external_dependency': has_external,
        }
    
    def blocker_history(self, labels: List[str], components: List[str]) -> Dict[str, Any]:
        """Get blocker history for stories sharing labels or components."""
        # Find stories with these labels or components
        matching_stories = set()
        
        for node, data in self.graph.nodes(data=True):
            if data.get('type') != 'Story':
                continue
            
            # Check successors (nodes this story points TO for labels/components)
            story_labels = set()
            story_components = set()
            
            for neighbor in self.graph.successors(node):
                neighbor_data = self.graph.nodes[neighbor]
                if neighbor_data.get('type') == 'Label':
                    story_labels.add(neighbor)
                elif neighbor_data.get('type') == 'Component':
                    story_components.add(neighbor)
            
            # Check if story has any matching label or component
            if story_labels & set(labels) or story_components & set(components):
                matching_stories.add(node)
        
        n_stories = len(matching_stories)
        if n_stories == 0:
            return {
                'n_stories': 0,
                'n_with_blockers': 0,
                'avg_blocked_hours': 0.0,
                'categories': {},
                'example_story_ids': [],
            }
        
        # Count blockers
        n_with_blockers = 0
        total_blocked = 0.0
        categories = defaultdict(int)
        example_ids = []
        
        for story_id in matching_stories:
            has_blocker = False
            for neighbor in self.graph.successors(story_id):
                if self.graph.nodes[neighbor].get('type') == 'Blocker':
                    has_blocker = True
                    total_blocked += self.graph.nodes[neighbor].get('blocked_hours', 0)
                    cat = self.graph.nodes[neighbor].get('category', 'unknown')
                    categories[cat] += 1
            
            if has_blocker:
                n_with_blockers += 1
                if len(example_ids) < 3:
                    example_ids.append(story_id)
        
        return {
            'n_stories': n_stories,
            'n_with_blockers': n_with_blockers,
            'avg_blocked_hours': total_blocked / n_with_blockers if n_with_blockers > 0 else 0.0,
            'categories': dict(categories),
            'example_story_ids': example_ids,
        }
    
    def likely_files(self, story_ids: List[str], top_n: int = 5) -> List[Tuple[str, int]]:
        """Get files most often touched by PRs of given stories."""
        file_counts = defaultdict(int)
        
        for story_id in story_ids:
            if not self.graph.has_node(story_id):
                continue
            
            # Find PRs that implement this story
            for pr_id in self.graph.predecessors(story_id):
                if self.graph.nodes[pr_id].get('type') != 'PR':
                    continue
                
                # Find files touched by this PR
                for file_id in self.graph.successors(pr_id):
                    if self.graph.nodes[file_id].get('type') == 'File':
                        file_path = self.graph.nodes[file_id].get('path', '')
                        file_counts[file_path] += 1
        
        # Sort by count and return top_n
        sorted_files = sorted(file_counts.items(), key=lambda x: x[1], reverse=True)
        return sorted_files[:top_n]
    
    def experts(self, story_ids: List[str], top_n: int = 3) -> List[Dict[str, Any]]:
        """Get engineers ranked by hours logged on given stories."""
        engineer_hours = defaultdict(lambda: {'hours': 0, 'prs_authored': 0})
        
        for story_id in story_ids:
            if not self.graph.has_node(story_id):
                continue
            
            # Find engineers who logged work on this story
            for engineer_id in self.graph.predecessors(story_id):
                if self.graph.nodes[engineer_id].get('type') != 'Engineer':
                    continue
                
                edge_data = self.graph[engineer_id][story_id]
                engineer_hours[engineer_id]['hours'] += edge_data.get('hours', 0)
        
        # Get PR authorships
        for engineer_id in engineer_hours.keys():
            if not self.graph.has_node(engineer_id):
                continue
            
            # Find PRs authored by this engineer
            for pr_id in self.graph.successors(engineer_id):
                if self.graph.nodes[pr_id].get('type') == 'PR':
                    engineer_hours[engineer_id]['prs_authored'] += 1
        
        # Sort by hours and return top_n
        sorted_engineers = sorted(
            engineer_hours.items(),
            key=lambda x: x[1]['hours'],
            reverse=True
        )
        
        result = []
        for engineer_id, data in sorted_engineers[:top_n]:
            result.append({
                'engineer_id': engineer_id,
                'name': self.graph.nodes[engineer_id].get('name', ''),
                'hours': data['hours'],
                'prs_authored': data['prs_authored'],
            })
        
        return result
    
    def add_completed_story(self, story: Dict[str, Any], prs: List[Dict[str, Any]], 
                           blockers: List[Dict[str, Any]], worklogs: List[Dict[str, Any]]) -> None:
        """Add a newly completed story to the graph."""
        story_id = story['id']
        
        # Add Story node
        self.graph.add_node(
            story_id,
            type='Story',
            jira_key=story.get('jira_key', ''),
            title=story.get('title', ''),
            issue_type=story.get('issue_type', ''),
            category=story.get('category', ''),
            story_points=story.get('story_points'),
            original_estimate_hours=story.get('original_estimate_hours'),
            actual_effort_hours=story.get('actual_effort_hours'),
            status='completed',
            scope_revisions=0,
            estimate_revisions=0,
        )
        
        # Add Team relationship
        team_id = story.get('team_id')
        if team_id and self.graph.has_node(team_id):
            self.graph.add_edge(story_id, team_id, type='OWNED_BY')
        
        # Add Sprint relationship
        sprint_id = story.get('sprint_id')
        if sprint_id and self.graph.has_node(sprint_id):
            self.graph.add_edge(story_id, sprint_id, type='IN_SPRINT')
        
        # Add Component relationships
        for comp in story.get('components', []):
            if not self.graph.has_node(comp):
                self.graph.add_node(comp, type='Component', name=comp)
            self.graph.add_edge(story_id, comp, type='HAS_COMPONENT')
        
        # Add Label relationships
        for label in story.get('labels', []):
            if not self.graph.has_node(label):
                self.graph.add_node(label, type='Label', name=label)
            self.graph.add_edge(story_id, label, type='HAS_LABEL')
        
        # Add Blocker relationships
        for blocker in blockers:
            blocker_id = f"blk-{blocker.get('id', 'new')}"
            if not self.graph.has_node(blocker_id):
                self.graph.add_node(
                    blocker_id,
                    type='Blocker',
                    category=blocker.get('category', ''),
                    blocked_hours=blocker.get('blocked_hours', 0),
                    description=blocker.get('description', ''),
                )
            self.graph.add_edge(story_id, blocker_id, type='HAS_BLOCKER')
        
        # Add PR nodes and relationships
        for pr in prs:
            pr_id = f"pr-{pr.get('pr_number', 'new')}"
            if not self.graph.has_node(pr_id):
                self.graph.add_node(
                    pr_id,
                    type='PR',
                    pr_number=pr.get('pr_number', 0),
                    title=pr.get('title', ''),
                    commit_count=pr.get('commit_count', 0),
                    review_comment_count=pr.get('review_comment_count', 0),
                )
            
            self.graph.add_edge(pr_id, story_id, type='IMPLEMENTS')
            
            # Add files
            for f in pr.get('files', []):
                file_path = f.get('file_path', '')
                if file_path:
                    file_node = f"file-{file_path.replace('/', '-')}"
                    if not self.graph.has_node(file_node):
                        self.graph.add_node(file_node, type='File', path=file_path)
                    self.graph.add_edge(
                        pr_id, file_node,
                        type='TOUCHES',
                        additions=f.get('additions', 0),
                        deletions=f.get('deletions', 0),
                        change_type=f.get('change_type', ''),
                    )
            
            # Add author
            author_id = pr.get('author_id')
            if author_id and self.graph.has_node(author_id):
                self.graph.add_edge(author_id, pr_id, type='AUTHORED')
        
        # Add worklog relationships
        for worklog in worklogs:
            engineer_id = worklog.get('engineer_id')
            hours = worklog.get('hours', 0)
            
            if engineer_id and self.graph.has_node(engineer_id):
                self.graph.add_edge(engineer_id, story_id, type='LOGGED', hours=hours)
