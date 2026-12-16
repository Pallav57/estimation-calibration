"""Neo4j-based graph implementation.

Implements the GraphInterface using Neo4j for persistent graph storage.
"""

import os
from typing import Dict, List, Any, Tuple, Optional

from neo4j import GraphDatabase, basic_auth


class Neo4jGraph:
    """Neo4j-based graph implementation for story relationships."""
    
    def __init__(self, uri: str = None, user: str = None, password: str = None):
        """
        Initialize Neo4j connection.
        
        Credentials come from environment variables:
        - NEO4J_URI (default: bolt://localhost:7687)
        - NEO4J_USER (default: neo4j)
        - NEO4J_PASSWORD (default: password)
        """
        self.uri = uri or os.environ.get('NEO4J_URI', 'bolt://localhost:7687')
        self.user = user or os.environ.get('NEO4J_USER', 'neo4j')
        self.password = password or os.environ.get('NEO4J_PASSWORD', 'password')
        
        self.driver = None
        self._built = False
    
    def _connect(self):
        """Create Neo4j driver connection."""
        if self.driver is None:
            try:
                self.driver = GraphDatabase.driver(
                    self.uri,
                    auth=basic_auth(self.user, self.password)
                )
            except Exception as e:
                raise ConnectionError(
                    f"Failed to connect to Neo4j at {self.uri}. "
                    f"Check NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD env vars."
                ) from e
    
    def _close(self):
        """Close Neo4j driver connection."""
        if self.driver:
            self.driver.close()
            self.driver = None
    
    def _execute_query(self, query: str, parameters: dict = None):
        """Execute a Cypher query and return results."""
        self._connect()
        with self.driver.session() as session:
            result = session.run(query, parameters or {})
            return list(result)
    
    def build(self, data: Dict[str, Any] = None) -> None:
        """Load all nodes and relationships. Idempotent - uses MERGE."""
        if self._built:
            return
        
        if data is None:
            from load_data import load_all_data
            data = load_all_data()
        
        # Create uniqueness constraints
        self._create_constraints()
        
        # Build all data using bulk operations
        self._load_stories(data['stories'])
        self._load_revisions(data.get('story_revisions', []))
        self._update_revisions()
        self._load_prs(data['pull_requests'])
        self._load_engineers(data['engineers'])
        self._load_teams(data['teams'])
        self._load_sprints(data['sprints'])
        self._load_components_and_labels(data['stories'])
        self._load_blockers(data['story_blockers'])
        self._load_story_links(data['story_links'])
        self._load_worklogs(data['worklogs'])
        self._load_pr_reviews(data.get('pr_reviews', []))
        
        self._built = True
    
    def _create_constraints(self):
        """Create uniqueness constraints for idempotent loading."""
        constraints = [
            "CREATE CONSTRAINT story_id IF NOT EXISTS FOR (s:Story) REQUIRE s.id IS UNIQUE",
            "CREATE CONSTRAINT pr_id IF NOT EXISTS FOR (p:PR) REQUIRE p.pr_number IS UNIQUE",
            "CREATE CONSTRAINT file_path IF NOT EXISTS FOR (f:File) REQUIRE f.path IS UNIQUE",
            "CREATE CONSTRAINT engineer_id IF NOT EXISTS FOR (e:Engineer) REQUIRE e.id IS UNIQUE",
            "CREATE CONSTRAINT team_id IF NOT EXISTS FOR (t:Team) REQUIRE t.id IS UNIQUE",
            "CREATE CONSTRAINT sprint_id IF NOT EXISTS FOR (s:Sprint) REQUIRE s.id IS UNIQUE",
            "CREATE CONSTRAINT component_name IF NOT EXISTS FOR (c:Component) REQUIRE c.name IS UNIQUE",
            "CREATE CONSTRAINT label_name IF NOT EXISTS FOR (l:Label) REQUIRE l.name IS UNIQUE",
            "CREATE CONSTRAINT blocker_id IF NOT EXISTS FOR (b:Blocker) REQUIRE b.id IS UNIQUE",
        ]
        
        for constraint in constraints:
            try:
                self._execute_query(constraint)
            except Exception:
                pass  # Constraint may already exist
    
    def _load_stories(self, stories: List[Dict]):
        """Load stories with their metadata."""
        # Ensure labels/components are always lists so the property is never null
        stories = [
            {**s, 'labels': s.get('labels') or [], 'components': s.get('components') or []}
            for s in stories
        ]
        query = """
        UNWIND $stories AS story
        MERGE (s:Story {id: story.id})
        SET s.jira_key = story.jira_key,
            s.title = story.title,
            s.issue_type = story.issue_type,
            s.category = story.category,
            s.story_points = story.story_points,
            s.original_estimate_hours = story.original_estimate_hours,
            s.actual_effort_hours = story.actual_effort_hours,
            s.status = story.status,
            s.labels = story.labels,
            s.components = story.components,
            s.scope_revisions = 0,
            s.estimate_revisions = 0
        """
        self._execute_query(query, {'stories': stories})
    
    def _update_revisions(self):
        """Update scope and estimate revision counts."""
        # Scope revisions (acceptance_criteria changes)
        query = """
        MATCH (s:Story)
        OPTIONAL MATCH (s)<-[:REVISED]-(r:Revision {field_name: 'acceptance_criteria'})
        WITH s, count(r) AS scope_count
        SET s.scope_revisions = scope_count
        """
        self._execute_query(query)
        
        # Estimate revisions (original_estimate_hours or story_points)
        query = """
        MATCH (s:Story)
        OPTIONAL MATCH (s)<-[:REVISED]-(r:Revision {
            field_name: IN ['original_estimate_hours', 'story_points']
        })
        WITH s, count(r) AS estimate_count
        SET s.estimate_revisions = estimate_count
        """
        self._execute_query(query)
    
    def _load_revisions(self, revisions: List[Dict]):
        """Load revision nodes and REVISED relationships."""
        for rev in revisions:
            story_id = rev.get('story_id')
            if not story_id or not rev.get('id'):
                continue
            query = """
            MERGE (r:Revision {id: $id})
            SET r.field_name = $field_name
            WITH r
            MATCH (s:Story {id: $story_id})
            MERGE (r)-[:REVISED]->(s)
            """
            self._execute_query(query, {
                'id': rev.get('id', ''),
                'field_name': rev.get('field_name', ''),
                'story_id': story_id,
            })
    
    def _load_prs(self, prs: List[Dict]):
        """Load PRs and their relationships."""
        for pr in prs:
            # Create PR node
            query = """
            MERGE (p:PR {pr_number: $pr_number})
            SET p.id = $id,
                p.title = $title,
                p.commit_count = $commit_count,
                p.review_comment_count = $review_comment_count
            """
            self._execute_query(query, {
                'id': pr['id'],
                'pr_number': pr['pr_number'],
                'title': pr['title'],
                'commit_count': pr['commit_count'],
                'review_comment_count': pr['review_comment_count'],
            })
            
            # PR -> Story
            for link in pr.get('story_links', []):
                story_id = link.get('story_id')
                if story_id:
                    query = """
                    MATCH (p:PR {pr_number: $pr_number})
                    MATCH (s:Story {id: $story_id})
                    MERGE (p)-[:IMPLEMENTS]->(s)
                    """
                    self._execute_query(query, {
                        'pr_number': pr['pr_number'],
                        'story_id': story_id,
                    })
            
            # PR -> Files
            for f in pr.get('files', []):
                file_path = f.get('file_path', '')
                if file_path:
                    query = """
                    MERGE (f:File {path: $path})
                    WITH f
                    MATCH (p:PR {pr_number: $pr_number})
                    MERGE (p)-[:TOUCHES]->(f)
                    SET f.additions = $additions,
                        f.deletions = $deletions,
                        f.change_type = $change_type
                    """
                    self._execute_query(query, {
                        'path': file_path,
                        'pr_number': pr['pr_number'],
                        'additions': f.get('additions', 0),
                        'deletions': f.get('deletions', 0),
                        'change_type': f.get('change_type', ''),
                    })
    
    def _load_engineers(self, engineers: List[Dict]):
        """Load engineers."""
        query = """
        UNWIND $engineers AS eng
        MERGE (e:Engineer {id: eng.id})
        SET e.name = eng.name
        """
        self._execute_query(query, {'engineers': engineers})
    
    def _load_teams(self, teams: List[Dict]):
        """Load teams."""
        query = """
        UNWIND $teams AS team
        MERGE (t:Team {id: team.id})
        SET t.name = team.name
        """
        self._execute_query(query, {'teams': teams})
    
    def _load_sprints(self, sprints: List[Dict]):
        """Load sprints."""
        query = """
        UNWIND $sprints AS sprint
        MERGE (s:Sprint {id: sprint.id})
        SET s.name = sprint.name
        """
        self._execute_query(query, {'sprints': sprints})
    
    def _load_components_and_labels(self, stories: List[Dict]):
        """Load components and labels as nodes, linked from their stories."""
        for story in stories:
            story_id = story.get('id')
            if not story_id:
                continue
            
            for comp in story.get('components') or []:
                query = """
                MATCH (s:Story {id: $story_id})
                MERGE (c:Component {name: $name})
                MERGE (s)-[:HAS_COMPONENT]->(c)
                """
                self._execute_query(query, {'story_id': story_id, 'name': comp})
            
            for label in story.get('labels') or []:
                query = """
                MATCH (s:Story {id: $story_id})
                MERGE (l:Label {name: $name})
                MERGE (s)-[:HAS_LABEL]->(l)
                """
                self._execute_query(query, {'story_id': story_id, 'name': label})
    
    def _load_blockers(self, blockers: List[Dict]):
        """Load blockers."""
        query = """
        UNWIND $blockers AS blocker
        MERGE (b:Blocker {id: blocker.id})
        SET b.category = blocker.category,
            b.blocked_hours = blocker.blocked_hours,
            b.description = blocker.description
        """
        self._execute_query(query, {'blockers': blockers})
    
    def _load_story_links(self, links: List[Dict]):
        """Load story-to-story relationships."""
        for link in links:
            source = link.get('source_story_id')
            target = link.get('target_story_id')
            link_type = link.get('link_type', '')
            
            if source and target:
                if link_type == 'depends_on':
                    rel_type = 'DEPENDS_ON'
                elif link_type == 'relates_to':
                    rel_type = 'RELATES_TO'
                else:
                    continue
                
                query = f"""
                MATCH (s:Story {{id: $source}})
                MATCH (t:Story {{id: $target}})
                MERGE (s)-[:{rel_type}]->(t)
                """
                self._execute_query(query, {'source': source, 'target': target})
    
    def _load_worklogs(self, worklogs: List[Dict]):
        """Load worklog relationships."""
        query = """
        UNWIND $worklogs AS worklog
        MATCH (e:Engineer {id: worklog.engineer_id})
        MATCH (s:Story {id: worklog.story_id})
        MERGE (e)-[:LOGGED {hours: worklog.hours}]->(s)
        """
        self._execute_query(query, {'worklogs': worklogs})
    
    def _load_pr_reviews(self, reviews: List[Dict]):
        """Load REVIEWED relationships from pr_reviews.json."""
        for review in reviews:
            reviewer_id = review.get('reviewer_id')
            pr_id = review.get('pr_id')
            if reviewer_id and pr_id:
                query = """
                MATCH (e:Engineer {id: $reviewer_id})
                MATCH (p:PR {id: $pr_id})
                MERGE (e)-[:REVIEWED {state: $state}]->(p)
                """
                self._execute_query(query, {
                    'reviewer_id': reviewer_id,
                    'pr_id': pr_id,
                    'state': review.get('state', ''),
                })
    
    def dependency_risk(self, story_id: str) -> Dict[str, Any]:
        """Get dependency risk for a story."""
        # Find stories this depends on (up to 2 hops)
        query = """
        MATCH (s:Story {id: $id})-[:DEPENDS_ON*1..2]->(d:Story)
        RETURN collect(DISTINCT d.id) AS depends_on
        """
        result = self._execute_query(query, {'id': story_id})
        depends_on = result[0]['depends_on'] if result else []
        
        # Get blockers for this story and dependencies
        query = """
        MATCH (s:Story {id: $id})-[:DEPENDS_ON*0..2]->(dep:Story)
        WITH collect(distinct dep.id) as dep_ids
        UNWIND dep_ids as dep_id
        MATCH (dep:Story {id: dep_id})-[:HAS_BLOCKER]->(b:Blocker)
        RETURN collect({
            story_id: dep_id,
            category: b.category,
            blocked_hours: b.blocked_hours
        }) as blockers,
        sum(b.blocked_hours) as total_blocked
        """
        result = self._execute_query(query, {'id': story_id})
        
        blockers = result[0]['blockers'] if result else []
        total_blocked = result[0]['total_blocked'] if result else 0
        
        # Check for external_dependency
        has_external = any(b['category'] == 'external_dependency' for b in blockers)
        
        return {
            'depends_on': depends_on,
            'blockers': blockers,
            'total_blocked_hours': total_blocked,
            'has_external_dependency': has_external,
        }
    
    def blocker_history(self, labels: List[str], components: List[str]) -> Dict[str, Any]:
        """Get blocker history for stories with given labels/components.

        Labels and components are passed as query parameters (never
        interpolated into the Cypher text).
        """
        empty_result = {
            'n_stories': 0,
            'n_with_blockers': 0,
            'avg_blocked_hours': 0.0,
            'categories': {},
            'example_story_ids': [],
        }

        # Nothing to match on: same behaviour as the NetworkX backend
        if not labels and not components:
            return empty_result

        query = """
        MATCH (s:Story)
        WHERE ANY(l IN $labels WHERE l IN s.labels)
           OR ANY(c IN $components WHERE c IN s.components)
        WITH s
        OPTIONAL MATCH (s)-[:HAS_BLOCKER]->(b:Blocker)
        RETURN 
            count(DISTINCT s) as n_stories,
            count(DISTINCT CASE WHEN b IS NOT NULL THEN s END) as n_with_blockers,
            coalesce(avg(coalesce(b.blocked_hours, 0)), 0) as avg_blocked_hours,
            collect(DISTINCT CASE WHEN b IS NOT NULL THEN b.category END) as categories,
            collect(DISTINCT s.id)[0..3] as example_story_ids
        """
        
        try:
            result = self._execute_query(query, {'labels': labels or [], 'components': components or []})
            row = result[0] if result else {}
            
            # Count category occurrences
            cat_counts = {}
            for cat in row.get('categories', []) or []:
                if cat:
                    cat_counts[cat] = cat_counts.get(cat, 0) + 1
            
            return {
                'n_stories': row.get('n_stories', 0),
                'n_with_blockers': row.get('n_with_blockers', 0),
                'avg_blocked_hours': row.get('avg_blocked_hours', 0),
                'categories': cat_counts,
                'example_story_ids': row.get('example_story_ids', []),
            }
        except Exception:
            # If query fails, return empty
            return empty_result
    
    def likely_files(self, story_ids: List[str], top_n: int = 5) -> List[Tuple[str, int]]:
        """Get files most often touched by PRs of given stories."""
        query = """
        MATCH (s:Story)<-[:IMPLEMENTS]-(:PR)-[:TOUCHES]->(f:File)
        WHERE s.id IN $story_ids
        RETURN f.path AS path, count(*) AS n
        ORDER BY n DESC
        LIMIT $top_n
        """
        
        result = self._execute_query(query, {
            'story_ids': story_ids,
            'top_n': top_n
        })
        
        return [(row['path'], row['n']) for row in result]
    
    def experts(self, story_ids: List[str], top_n: int = 3) -> List[Dict[str, Any]]:
        """Get engineers ranked by hours logged on given stories.

        Uses OPTIONAL MATCH so engineers who logged hours but never
        authored a PR are still included (matches the NetworkX backend).
        """
        query = """
        MATCH (e:Engineer)-[l:LOGGED]->(s:Story)
        WHERE s.id IN $story_ids
        WITH e, sum(l.hours) AS hours
        OPTIONAL MATCH (e)-[:AUTHORED]->(p:PR)
        RETURN 
            e.id AS engineer_id,
            e.name AS name,
            hours AS hours,
            count(DISTINCT p) AS prs_authored
        ORDER BY hours DESC
        LIMIT $top_n
        """
        
        result = self._execute_query(query, {
            'story_ids': story_ids,
            'top_n': top_n
        })
        
        return [
            {
                'engineer_id': row['engineer_id'],
                'name': row['name'],
                'hours': row['hours'],
                'prs_authored': row['prs_authored'],
            }
            for row in result
        ]
    
    def add_completed_story(self, story: Dict[str, Any], prs: List[Dict[str, Any]], 
                           blockers: List[Dict[str, Any]], worklogs: List[Dict[str, Any]]) -> None:
        """Add a newly completed story to the graph."""
        # Add Story node
        query = """
        MERGE (s:Story {id: $id})
        SET s.jira_key = $jira_key,
            s.title = $title,
            s.issue_type = $issue_type,
            s.category = $category,
            s.story_points = $story_points,
            s.original_estimate_hours = $original_estimate_hours,
            s.actual_effort_hours = $actual_effort_hours,
            s.status = 'completed',
            s.scope_revisions = 0,
            s.estimate_revisions = 0
        """
        self._execute_query(query, story)
        
        # Story -> Team
        team_id = story.get('team_id')
        if team_id:
            query = """
            MATCH (s:Story {id: $id})
            MATCH (t:Team {id: $team_id})
            MERGE (s)-[:OWNED_BY]->(t)
            """
            self._execute_query(query, {'id': story['id'], 'team_id': team_id})
        
        # Story -> Sprint
        sprint_id = story.get('sprint_id')
        if sprint_id:
            query = """
            MATCH (s:Story {id: $id})
            MATCH (sp:Sprint {id: $sprint_id})
            MERGE (s)-[:IN_SPRINT]->(sp)
            """
            self._execute_query(query, {'id': story['id'], 'sprint_id': sprint_id})
        
        # Story -> Components
        for comp in story.get('components', []):
            query = """
            MATCH (s:Story {id: $id})
            MERGE (c:Component {name: $comp})
            MERGE (s)-[:HAS_COMPONENT]->(c)
            """
            self._execute_query(query, {'id': story['id'], 'comp': comp})
        
        # Story -> Labels
        for label in story.get('labels', []):
            query = """
            MATCH (s:Story {id: $id})
            MERGE (l:Label {name: $label})
            MERGE (s)-[:HAS_LABEL]->(l)
            """
            self._execute_query(query, {'id': story['id'], 'label': label})
        
        # Story -> Blockers
        for blocker in blockers:
            blocker_id = f"blk-{blocker.get('id', 'new')}"
            query = """
            MERGE (b:Blocker {id: $id})
            SET b.category = $category,
                b.blocked_hours = $blocked_hours,
                b.description = $description
            WITH b
            MATCH (s:Story {id: $story_id})
            MERGE (s)-[:HAS_BLOCKER]->(b)
            """
            self._execute_query(query, {
                'id': blocker_id,
                'category': blocker.get('category', ''),
                'blocked_hours': blocker.get('blocked_hours', 0),
                'description': blocker.get('description', ''),
                'story_id': story['id'],
            })
        
        # Add PRs and relationships
        for pr in prs:
            # PR node
            query = """
            MERGE (p:PR {pr_number: $pr_number})
            SET p.title = $title,
                p.commit_count = $commit_count,
                p.review_comment_count = $review_comment_count
            """
            self._execute_query(query, {
                'pr_number': pr.get('pr_number', 0),
                'title': pr.get('title', ''),
                'commit_count': pr.get('commit_count', 0),
                'review_comment_count': pr.get('review_comment_count', 0),
            })
            
            # PR -> Story
            query = """
            MATCH (p:PR {pr_number: $pr_number})
            MATCH (s:Story {id: $story_id})
            MERGE (p)-[:IMPLEMENTS]->(s)
            """
            self._execute_query(query, {
                'pr_number': pr.get('pr_number', 0),
                'story_id': story['id'],
            })
            
            # PR -> Files
            for f in pr.get('files', []):
                query = """
                MERGE (f:File {path: $path})
                WITH f
                MATCH (p:PR {pr_number: $pr_number})
                MERGE (p)-[:TOUCHES]->(f)
                SET f.additions = $additions,
                    f.deletions = $deletions
                """
                self._execute_query(query, {
                    'path': f.get('file_path', ''),
                    'pr_number': pr.get('pr_number', 0),
                    'additions': f.get('additions', 0),
                    'deletions': f.get('deletions', 0),
                })
            
            # PR -> Author
            author_id = pr.get('author_id')
            if author_id:
                query = """
                MATCH (e:Engineer {id: $author_id})
                MATCH (p:PR {pr_number: $pr_number})
                MERGE (e)-[:AUTHORED]->(p)
                """
                self._execute_query(query, {
                    'author_id': author_id,
                    'pr_number': pr.get('pr_number', 0),
                })
        
        # Worklogs
        for worklog in worklogs:
            engineer_id = worklog.get('engineer_id')
            hours = worklog.get('hours', 0)
            
            query = """
            MATCH (e:Engineer {id: $engineer_id})
            MATCH (s:Story {id: $story_id})
            MERGE (e)-[:LOGGED {hours: $hours}]->(s)
            """
            self._execute_query(query, {
                'engineer_id': engineer_id,
                'story_id': story['id'],
                'hours': hours,
            })
