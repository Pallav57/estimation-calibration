"""Find similar stories using TF-IDF and cosine similarity."""

import re
from typing import Dict, List, Set, Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from config import DATA_RAW, DATA_PROCESSED
from load_data import load_all_data


def build_story_text(story: Dict[str, Any]) -> str:
    """Build text representation from story fields."""
    parts = [
        story.get('title', ''),
        story.get('description', ''),
        ' '.join(story.get('labels', [])),
        ' '.join(story.get('components', [])),
    ]
    
    # Add acceptance criteria as text
    acceptance = story.get('acceptance_criteria', [])
    if acceptance:
        parts.append(' '.join(str(a) for a in acceptance))
    
    return ' '.join(parts)


def clean_text(text: str) -> str:
    """Clean text for TF-IDF processing."""
    # Convert to lowercase
    text = text.lower()
    # Remove special characters but keep spaces
    text = re.sub(r'[^a-z0-9\s]', ' ', text)
    # Remove extra whitespace
    text = ' '.join(text.split())
    return text


class SimilaritySearch:
    """TF-IDF + cosine similarity search for stories."""
    
    def __init__(self):
        self.vectorizer: TfidfVectorizer = None
        self.tfidf_matrix = None
        self.stories: List[Dict[str, Any]] = []
        self.story_ids: List[str] = []
        self.history_story_ids: Set[str] = set()
        self._fitted = False
    
    def fit(self, history_stories: List[Dict[str, Any]]) -> None:
        """Fit the TF-IDF model on history stories."""
        # Build text for each story
        texts = [build_story_text(s) for s in history_stories]
        texts = [clean_text(t) for t in texts]
        
        # Fit TF-IDF
        self.vectorizer = TfidfVectorizer(stop_words='english')
        self.tfidf_matrix = self.vectorizer.fit_transform(texts)
        
        self.stories = history_stories
        self.story_ids = [s['id'] for s in history_stories]
        self.history_story_ids = set(self.story_ids)
        self._fitted = True
    
    def find_similar(self, new_story: Dict[str, Any], k: int = 5, 
                     exclude_ids: Set[str] = None) -> List[Dict[str, Any]]:
        """Find k most similar stories to the new story."""
        if not self._fitted:
            raise ValueError("Model not fitted. Call fit() first.")
        
        if exclude_ids is None:
            exclude_ids = set()
        
        # Build and transform new story text
        new_text = clean_text(build_story_text(new_story))
        new_vector = self.vectorizer.transform([new_text])
        
        # Compute cosine similarity
        similarities = cosine_similarity(new_vector, self.tfidf_matrix).flatten()
        
        # Create list of (story, similarity) pairs
        candidates = []
        for i, story_id in enumerate(self.story_ids):
            if story_id in exclude_ids:
                continue
            if story_id not in self.history_story_ids:
                continue
            candidates.append({
                'story_id': story_id,
                'similarity': float(similarities[i]),
                'story': self.stories[i],
            })
        
        # Sort by similarity (descending) and take top k
        candidates.sort(key=lambda x: x['similarity'], reverse=True)
        top_candidates = candidates[:k]
        
        # Format output
        results = []
        for c in top_candidates:
            story = c['story']
            results.append({
                'story_id': story['id'],
                'jira_key': story.get('jira_key', ''),
                'title': story.get('title', ''),
                'similarity': c['similarity'],
                'story_points': story.get('story_points'),
                'original_estimate_hours': story.get('original_estimate_hours'),
                'actual_effort_hours': story.get('actual_effort_hours'),
                'files_changed': story.get('files_changed', 0),
                'blocker_hours': story.get('blocker_hours', 0),
            })
        
        return results
    
    def find_similar_by_id(self, story_id: str, k: int = 5) -> List[Dict[str, Any]]:
        """Find k most similar stories to a story by its ID."""
        story = None
        for s in self.stories:
            if s['id'] == story_id:
                story = s
                break
        
        if not story:
            raise ValueError(f"Story {story_id} not found")
        
        return self.find_similar(story, k, exclude_ids={story_id})


def load_history_set() -> List[Dict[str, Any]]:
    """Load the history set (completed stories with actual_effort_hours).

    Includes stories added through the learning loop
    (data/processed/learned_stories.json), so a learned story is part of
    the history on the next run.
    """
    data = load_all_data()
    stories = data['stories']
    
    history = []
    for story in stories:
        # Only completed stories with actual hours
        if story.get('status') == 'completed':
            if story.get('actual_effort_hours') is not None:
                history.append(story)
    
    # Add stories learned from the learning loop (never in data/raw)
    from learning import add_learned_stories_to_history
    history = add_learned_stories_to_history(history)
    
    return history


def find_similar(new_story: Dict[str, Any], k: int = 5, 
                 exclude_ids: Set[str] = None) -> List[Dict[str, Any]]:
    """Convenience function to find similar stories."""
    if exclude_ids is None:
        exclude_ids = set()
    
    # Load history set
    history = load_history_set()
    
    # Build and fit the search
    search = SimilaritySearch()
    search.fit(history)
    
    return search.find_similar(new_story, k, exclude_ids)


def find_similar_by_id(story_id: str, k: int = 5) -> List[Dict[str, Any]]:
    """Convenience function to find similar stories by ID."""
    history = load_history_set()
    
    # Find the story in history
    story = None
    for s in history:
        if s['id'] == story_id:
            story = s
            break
    
    if not story:
        raise ValueError(f"Story {story_id} not found in history set")
    
    # Build and fit the search
    search = SimilaritySearch()
    search.fit(history)
    
    return search.find_similar(story, k, exclude_ids={story_id})
