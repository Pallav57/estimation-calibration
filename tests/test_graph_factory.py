"""Tests for the graph backend factory."""

import sys
sys.path.insert(0, 'src')

import pytest

from graph_factory import get_graph, get_graph_or_none, _resolve_backend
from graph_networkx import NetworkXGraph
from graph_neo4j import Neo4jGraph


class TestResolveBackend:
    """Tests for _resolve_backend."""

    def test_defaults_to_config_value(self, monkeypatch):
        """Without the env var set, the config default is used."""
        monkeypatch.delenv('GRAPH_BACKEND', raising=False)
        assert _resolve_backend() == 'networkx'

    def test_env_var_overrides_config(self, monkeypatch):
        """The GRAPH_BACKEND env var takes precedence over config."""
        monkeypatch.setenv('GRAPH_BACKEND', 'neo4j')
        assert _resolve_backend() == 'neo4j'

    def test_env_var_is_case_insensitive(self, monkeypatch):
        """Backend names are compared case-insensitively."""
        monkeypatch.setenv('GRAPH_BACKEND', 'NetworkX')
        assert _resolve_backend() == 'networkx'


class TestGetGraph:
    """Tests for get_graph."""

    def test_returns_networkx_by_default(self, monkeypatch):
        """Default backend is NetworkX."""
        monkeypatch.delenv('GRAPH_BACKEND', raising=False)
        assert isinstance(get_graph(), NetworkXGraph)

    def test_env_var_selects_neo4j(self, monkeypatch):
        """GRAPH_BACKEND=neo4j returns a Neo4jGraph (no connection needed yet)."""
        monkeypatch.setenv('GRAPH_BACKEND', 'neo4j')
        assert isinstance(get_graph(), Neo4jGraph)

    def test_unknown_backend_raises(self, monkeypatch):
        """An unknown backend name raises ValueError."""
        monkeypatch.setenv('GRAPH_BACKEND', 'oracle')
        with pytest.raises(ValueError, match='Unknown GRAPH_BACKEND'):
            get_graph()


class TestGetGraphOrNone:
    """Tests for get_graph_or_none."""

    def test_returns_networkx_by_default(self, monkeypatch):
        """Default backend is NetworkX, never None."""
        monkeypatch.delenv('GRAPH_BACKEND', raising=False)
        assert isinstance(get_graph_or_none(), NetworkXGraph)

    def test_unknown_backend_returns_none(self, monkeypatch):
        """An unknown backend returns None instead of raising."""
        monkeypatch.setenv('GRAPH_BACKEND', 'oracle')
        assert get_graph_or_none() is None
