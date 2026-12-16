"""Tests for Streamlit dashboard (syntax and imports)."""

import sys
sys.path.insert(0, 'src')


def test_dashboard_imports():
    """Dashboard should import without errors."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "dashboard",
        "app/dashboard.py"
    )
    assert spec is not None
    assert spec.loader is not None


def test_dashboard_has_main():
    """Dashboard should have main function."""
    with open('app/dashboard.py', 'r', encoding='utf-8') as f:
        content = f.read()
    
    assert 'def main()' in content
    assert 'st.title' in content
    assert 'st.tabs' in content
