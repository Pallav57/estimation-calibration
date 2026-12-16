"""Load and enrich story data from JSON files."""

import json
from pathlib import Path
from typing import Dict, List, Any

import pandas as pd

from config import DATA_RAW, DATA_PROCESSED


def load_json(filename: str) -> List[Dict[str, Any]]:
    """Load a JSON file from data/raw directory."""
    filepath = DATA_RAW / filename
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def load_all_data() -> Dict[str, Any]:
    """Load all JSON data files into a dictionary."""
    return {
        'stories': load_json('stories.json'),
        'pull_requests': load_json('pull_requests.json'),
        'worklogs': load_json('worklogs.json'),
        'story_links': load_json('story_links.json'),
        'story_blockers': load_json('story_blockers.json'),
        'story_revisions': load_json('story_revisions.json'),
        'sprints': load_json('sprints.json'),
        'teams': load_json('teams.json'),
        'engineers': load_json('engineers.json'),
        'pr_reviews': load_json('pr_reviews.json'),
    }


def enrich_story(story: Dict[str, Any], pr_data: Dict[str, Any], worklog_data: Dict[str, Any]) -> Dict[str, Any]:
    """Add enriched columns to a single story."""
    story_id = story['id']
    
    # PR stats for this story
    pr_info = pr_data.get(story_id, {})
    pr_count = pr_info.get('pr_count', 0)
    files_changed = pr_info.get('files_changed', 0)
    lines_changed = pr_info.get('lines_changed', 0)
    commit_count = pr_info.get('commit_count', 0)
    review_comments = pr_info.get('review_comments', 0)
    
    # Blocker stats
    blocker_info = worklog_data.get('blockers', {}).get(story_id, {})
    blocker_hours = blocker_info.get('total_hours', 0)
    blocker_count = blocker_info.get('count', 0)
    blocker_categories = blocker_info.get('categories', {})
    
    # Revision stats
    revision_info = worklog_data.get('revisions', {}).get(story_id, {})
    scope_revisions = revision_info.get('scope_revisions', 0)
    estimate_revisions = revision_info.get('estimate_revisions', 0)
    
    # Worklog stats
    worklog_info = worklog_data.get('worklogs', {}).get(story_id, {})
    worklog_hours = worklog_info.get('total_hours', 0)
    engineer_count = worklog_info.get('engineer_count', 0)
    
    # Estimate ratio
    original = story.get('original_estimate_hours')
    actual = story.get('actual_effort_hours')
    if original and actual and original > 0:
        estimate_ratio = actual / original
    else:
        estimate_ratio = None
    
    enriched = story.copy()
    enriched.update({
        'pr_count': pr_count,
        'files_changed': files_changed,
        'lines_changed': lines_changed,
        'commit_count': commit_count,
        'review_comments': review_comments,
        'blocker_hours': blocker_hours,
        'blocker_count': blocker_count,
        'blocker_categories': blocker_categories,
        'scope_revisions': scope_revisions,
        'estimate_revisions': estimate_revisions,
        'worklog_hours': worklog_hours,
        'engineer_count': engineer_count,
        'estimate_ratio': estimate_ratio,
    })
    return enriched


def prepare_pr_stats(pull_requests: List[Dict]) -> Dict[str, Dict]:
    """Prepare PR statistics indexed by story_id."""
    pr_stats = {}
    for pr in pull_requests:
        # PRs may have multiple story_links; extract all story_ids
        story_links = pr.get('story_links', [])
        story_ids = [link.get('story_id') for link in story_links if link.get('story_id')]
        
        if not story_ids:
            continue
        
        # Get PR stats
        commit_count = pr.get('commit_count', 0)
        review_comments = pr.get('review_comment_count', 0)
        files = pr.get('files', [])
        
        for story_id in story_ids:
            if story_id not in pr_stats:
                pr_stats[story_id] = {
                    'pr_count': 0,
                    'files_changed': 0,
                    'lines_changed': 0,
                    'commit_count': 0,
                    'review_comments': 0,
                }
            
            pr_stats[story_id]['pr_count'] += 1
            pr_stats[story_id]['commit_count'] += commit_count
            pr_stats[story_id]['review_comments'] += review_comments
            
            pr_stats[story_id]['files_changed'] += len(files)
            for f in files:
                pr_stats[story_id]['lines_changed'] += f.get('additions', 0) + f.get('deletions', 0)
    
    return pr_stats


def prepare_blocker_stats(story_blockers: List[Dict]) -> Dict[str, Dict]:
    """Prepare blocker statistics indexed by story_id."""
    blocker_stats = {}
    for blocker in story_blockers:
        story_id = blocker.get('story_id')
        if not story_id:
            continue
        
        if story_id not in blocker_stats:
            blocker_stats[story_id] = {
                'total_hours': 0,
                'count': 0,
                'categories': {},
            }
        
        blocker_stats[story_id]['total_hours'] += blocker.get('blocked_hours', 0)
        blocker_stats[story_id]['count'] += 1
        
        category = blocker.get('category', 'unknown')
        if category not in blocker_stats[story_id]['categories']:
            blocker_stats[story_id]['categories'][category] = 0
        blocker_stats[story_id]['categories'][category] += 1
    
    return blocker_stats


def prepare_revision_stats(story_revisions: List[Dict]) -> Dict[str, Dict]:
    """Prepare revision statistics indexed by story_id."""
    revision_stats = {}
    for revision in story_revisions:
        story_id = revision.get('story_id')
        if not story_id:
            continue
        
        if story_id not in revision_stats:
            revision_stats[story_id] = {
                'scope_revisions': 0,
                'estimate_revisions': 0,
            }
        
        field_name = revision.get('field_name', '')
        if field_name == 'acceptance_criteria':
            revision_stats[story_id]['scope_revisions'] += 1
        elif field_name in ('original_estimate_hours', 'story_points'):
            revision_stats[story_id]['estimate_revisions'] += 1
    
    return revision_stats


def prepare_worklog_stats(worklogs: List[Dict]) -> Dict[str, Dict]:
    """Prepare worklog statistics indexed by story_id."""
    worklog_stats = {}
    for worklog in worklogs:
        story_id = worklog.get('story_id')
        if not story_id:
            continue
        
        if story_id not in worklog_stats:
            worklog_stats[story_id] = {
                'total_hours': 0,
                'engineer_count': 0,
                'engineers': set(),
            }
        
        worklog_stats[story_id]['total_hours'] += worklog.get('hours', 0)
        engineer_id = worklog.get('engineer_id')
        if engineer_id:
            worklog_stats[story_id]['engineers'].add(engineer_id)
    
    # Convert sets to counts
    for story_id in worklog_stats:
        worklog_stats[story_id]['engineer_count'] = len(
            worklog_stats[story_id]['engineers']
        )
    
    return worklog_stats


def load_and_enrich_data() -> pd.DataFrame:
    """Load all data and create enriched story DataFrame."""
    data = load_all_data()
    
    stories = data['stories']
    pull_requests = data['pull_requests']
    worklogs = data['worklogs']
    story_blockers = data['story_blockers']
    story_revisions = data['story_revisions']
    
    # Prepare lookup tables
    pr_stats = prepare_pr_stats(pull_requests)
    worklog_data = {
        'worklogs': prepare_worklog_stats(worklogs),
        'blockers': prepare_blocker_stats(story_blockers),
        'revisions': prepare_revision_stats(story_revisions),
    }
    
    # Enrich each story
    enriched_stories = []
    for story in stories:
        story_id = story['id']
        
        # Add story_id for PR lookup
        enriched = enrich_story(story, pr_stats, worklog_data)
        enriched_stories.append(enriched)
    
    df = pd.DataFrame(enriched_stories)
    
    # Save to processed directory
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    output_path = DATA_PROCESSED / 'stories_enriched.csv'
    df.to_csv(output_path, index=False)
    
    return df
