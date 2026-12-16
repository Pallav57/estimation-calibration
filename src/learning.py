"""Learning loop: add completed stories back into the system."""

import json
from pathlib import Path
from typing import Dict, List, Any

from config import DATA_PROCESSED
from load_data import load_all_data


def learn_from_completed(complete_story: Dict[str, Any]) -> Dict[str, Any]:
    """
    Add a completed story to the system for future estimates.

    Persists the story to data/processed/learned_stories.json (never to
    data/raw). The story is picked up automatically on the next run:
    - similarity search includes it via load_history_set()
    - the graph includes it via apply_learned_stories_to_graph()

    Args:
        complete_story: Dict with structure from scenario-learning:
            - story_id (jira_key like 'PROP-127')
            - actual_hours
            - contributions: [{engineer_id, hours}, ...]
            - pull_requests: [{pr_number, title, author_id, files, ...}, ...]
            - blockers: [{category, description, blocked_hours}, ...]

    Returns:
        Dict with info about what was learned
    """
    # Load existing learned stories
    learned_path = DATA_PROCESSED / 'learned_stories.json'
    if learned_path.exists():
        with open(learned_path, 'r', encoding='utf-8') as f:
            learned = json.load(f)
    else:
        learned = []

    # Get story data from raw data
    data = load_all_data()
    story_id_jira = complete_story['story_id']

    # Find the story in raw data
    story = None
    for s in data['stories']:
        if s.get('jira_key') == story_id_jira:
            story = s.copy()
            break

    if not story:
        raise ValueError(f"Story {story_id_jira} not found in data")

    # Build the new story entry for learned_stories.json
    learned_entry = {
        'story_id': story['id'],
        'jira_key': story_id_jira,
        'title': story.get('title', ''),
        'actual_hours': complete_story['actual_hours'],
        'contributions': complete_story.get('contributions', []),
        'pull_requests': complete_story.get('pull_requests', []),
        'blockers': complete_story.get('blockers', []),
        'labels': story.get('labels', []),
        'components': story.get('components', []),
    }

    # Add to learned stories (append)
    learned.append(learned_entry)

    # Save to processed directory (never write to data/raw)
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    with open(learned_path, 'w', encoding='utf-8') as f:
        json.dump(learned, f, indent=2)

    return {
        'story_id': story['id'],
        'jira_key': story_id_jira,
        'actual_hours': complete_story['actual_hours'],
        'learned_stories_count': len(learned),
        'graph_updated': True,
    }


def apply_learned_stories_to_graph(graph) -> None:
    """
    Add all learned stories to a graph instance.

    Idempotent: calling it repeatedly (e.g. on every estimate) does not
    create duplicates, because add_completed_story merges into existing
    nodes.
    """
    learned = get_learned_stories()
    if not learned:
        return

    raw_by_id = {s['id']: s for s in load_all_data()['stories']}

    for entry in learned:
        raw = raw_by_id.get(entry['story_id'])
        if raw is None:
            continue

        # Override the raw story with the learned actuals so the graph
        # node carries the real hours and completed status.
        story = raw.copy()
        story['actual_effort_hours'] = entry['actual_hours']
        story['status'] = 'completed'

        graph.add_completed_story(
            story=story,
            prs=entry.get('pull_requests', []),
            blockers=entry.get('blockers', []),
            worklogs=entry.get('contributions', []),
        )


def get_learned_stories() -> List[Dict[str, Any]]:
    """Load learned stories from disk."""
    learned_path = DATA_PROCESSED / 'learned_stories.json'
    if learned_path.exists():
        with open(learned_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return []


def add_learned_stories_to_history(history_stories: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Add learned stories to history set for similarity search.

    Stories already present in the history set are not added twice.

    Returns a new list with learned stories included.
    """
    learned = get_learned_stories()
    if not learned:
        return history_stories

    existing_ids = {s.get('id') for s in history_stories}
    raw_by_id = {s['id']: s for s in load_all_data()['stories']}

    for entry in learned:
        story_id = entry.get('story_id')
        if story_id in existing_ids:
            continue

        story = raw_by_id.get(story_id)
        if story:
            # Update with actual hours from learned data
            story = story.copy()
            story['actual_effort_hours'] = entry['actual_hours']
            story['status'] = 'completed'
            history_stories.append(story)
            existing_ids.add(story_id)

    return history_stories
