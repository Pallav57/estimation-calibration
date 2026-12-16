"""Factory to pick the right graph backend based on env var."""

import os
from typing import Optional

from config import GRAPH_BACKEND
from graph_networkx import NetworkXGraph


def _resolve_backend() -> str:
    """Resolve the backend from the GRAPH_BACKEND env var (default: config)."""
    return os.environ.get('GRAPH_BACKEND', GRAPH_BACKEND).lower()

# Try to import Neo4j, but don't fail if not available
_neo4j_available = False
try:
    from graph_neo4j import Neo4jGraph
    _neo4j_available = True
except ImportError:
    pass


def get_graph() -> object:
    """
    Get the appropriate graph backend based on GRAPH_BACKEND env var.
    
    Returns a graph instance (NetworkX or Neo4j).
    Raises ValueError if Neo4j is requested but unavailable.
    """
    backend = _resolve_backend()
    
    if backend == 'networkx':
        return NetworkXGraph()
    elif backend == 'neo4j':
        if not _neo4j_available:
            raise ValueError(
                "Neo4j backend requested but neo4j library not available. "
                "Install with: pip install neo4j"
            )
        return Neo4jGraph()
    else:
        raise ValueError(
            f"Unknown GRAPH_BACKEND: {backend}. "
            "Use 'networkx' or 'neo4j'"
        )


def get_graph_or_none() -> Optional[object]:
    """
    Get graph backend, returning None if unavailable (for Neo4j tests).
    
    Returns the appropriate graph backend, or None if Neo4j is requested
    but not available.
    """
    backend = _resolve_backend()
    
    if backend == 'networkx':
        return NetworkXGraph()
    elif backend == 'neo4j':
        if not _neo4j_available:
            return None
        return Neo4jGraph()
    else:
        return None
