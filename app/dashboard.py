"""Streamlit dashboard for Estimation Calibration Assistant."""

import sys
import json
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from estimator import estimate_story, estimate_story_by_id
from sprint import analyze_sprint, get_sprints_for_team
from learning import learn_from_completed


# Page config
st.set_page_config(
    page_title="Estimation Calibration Assistant",
    page_icon=None,
    layout="wide",
)

# Load samples for dropdown
SAMPLES_PATH = Path(__file__).parent.parent / 'data' / 'raw' / 'samples.json'
SAMPLES = json.load(open(SAMPLES_PATH, 'r'))

# Load enriched data for team/sprint selection
sys.path.insert(0, 'src')
from load_data import load_and_enrich_data, load_all_data

ENRICHED_DF = load_and_enrich_data()
DATA = load_all_data()

# Team and sprint data
TEAMS = {t['id']: t['name'] for t in DATA['teams']}
SPRINTS = {
    s['id']: {
        'name': s['name'],
        'team_id': s['team_id'],
    }
    for s in DATA['sprints']
}


def show_estimate_tab():
    """Show the Estimate tab."""
    st.header("Estimate a Story")

    st.write("""
    Enter a story description or choose a sample scenario to get an estimation
    with evidence from similar past stories.
    """)

    # Sample scenario selector
    st.subheader("Or use a sample scenario")
    scenario_names = [s['id'] for s in SAMPLES if 'input' in s]
    selected_scenario = st.selectbox(
        "Choose a scenario",
        scenario_names,
        format_func=lambda x: f"{x} - {next((s for s in SAMPLES if s['id'] == x), {}).get('description', '')[:50]}",
    )

    if selected_scenario:
        scenario = next(s for s in SAMPLES if s['id'] == selected_scenario)
        if 'input' in scenario:
            story = scenario['input']
        else:
            story = {}

        if st.button("Analyze this story"):
            if story:
                with st.spinner("Analyzing..."):
                    result = estimate_story(story, k=5)
                st.success("Analysis complete!")
                _display_estimate_result(result)
    else:
        # Manual input
        st.subheader("Or enter a story manually")
        title = st.text_input("Title", "Implement new feature")
        description = st.text_area("Description", "Add support for...")
        labels = st.text_input("Labels (comma-separated)", "feature,backend")
        components = st.text_input("Components (comma-separated)", "api")
        estimate_hours = st.number_input("Proposed estimate (hours)", min_value=0.5, value=8.0, step=0.5)

        if st.button("Analyze manual story"):
            story = {
                'title': title,
                'description': description,
                'labels': [l.strip() for l in labels.split(',') if l.strip()],
                'components': [c.strip() for c in components.split(',') if c.strip()],
                'existing_estimate_hours': estimate_hours,
                'original_estimate_hours': estimate_hours,
            }
            with st.spinner("Analyzing..."):
                result = estimate_story(story, k=5)
            st.success("Analysis complete!")
            _display_estimate_result(result)


def _display_estimate_result(result):
    """Display an estimate result."""
    col1, col2 = st.columns(2)

    with col1:
        st.metric("Proposed Estimate", f"{result['proposed_hours']}h")
        st.metric("Flag", result['flag'])
        st.metric("Confidence", result['confidence'])

    with col2:
        risk_level = result['risk']['level']
        st.metric("Risk Level", risk_level.upper())
        st.metric("Neighbour Median", f"{result['neighbour_stats']['median']}h")

    st.write("### Evidence")
    st.write(result['explanation'])

    # Neighbours table
    if result['neighbours']:
        st.write("### Similar Stories")
        df = pd.DataFrame(result['neighbours'])
        df = df[['jira_key', 'title', 'similarity', 'actual_effort_hours', 'files_changed']]
        df.columns = ['Jira Key', 'Title', 'Similarity', 'Actual Hours', 'Files Changed']
        st.dataframe(df, hide_index=True, width='stretch')

    # Risk details
    if result['risk']['reasons']:
        st.write("### Risk Factors")
        for reason in result['risk']['reasons']:
            st.warning(f"WARNING: {reason}")

    # Experts
    if result['experts']:
        st.write("### Experts to Consult")
        for expert in result['experts']:
            st.write(f"- **{expert['name']}**: {expert['hours']}h logged, {expert['prs_authored']} PRs")

    # Likely files
    if result['likely_files']:
        st.write("### Files Likely Affected")
        for path, count in result['likely_files'][:5]:
            st.write(f"- {path} ({count} stories)")


def show_sprint_tab():
    """Show the Sprint tab."""
    st.header("Sprint Analysis")

    st.write("""
    Analyze a team's sprint commitment and get a risk signal based on
    evidence from similar past stories.
    """)

    team_options = [(tid, name) for tid, name in TEAMS.items()]
    selected_team = st.selectbox(
        "Select Team",
        team_options,
        format_func=lambda x: x[1],
    )

    if selected_team:
        team_id = selected_team[0]
        team_sprints = [
            (sid, s['name'])
            for sid, s in SPRINTS.items()
            if s['team_id'] == team_id
        ]

        selected_sprint = st.selectbox(
            "Select Sprint",
            team_sprints,
            format_func=lambda x: x[1],
        )

        if selected_sprint:
            sprint_id = selected_sprint[0]
            if st.button("Analyze Sprint"):
                with st.spinner("Analyzing sprint..."):
                    result = analyze_sprint(sprint_id)

                st.success("Analysis complete!")

                st.write("### Summary")
                col1, col2, col3 = st.columns(3)
                col1.metric("Stories", result['story_count'])
                col2.metric("Committed (h)", f"{result['committed_hours']:.1f}")
                col3.metric("Evidence-Adjusted (h)", f"{result['evidence_adjusted_hours']:.1f}")

                st.write("### Signal")
                signal = result['signal']
                reason = result.get('reason', '')
                if signal == 'risky':
                    st.error(f"WARNING: {reason}")
                elif signal == 'under_committed':
                    st.warning(f"WARNING: {reason}")
                else:
                    st.success(f"OK: {reason}")

                st.write("### Flag Distribution")
                flag_df = pd.DataFrame(
                    [{'Flag': k, 'Count': v} for k, v in result['flag_counts'].items()]
                )
                st.bar_chart(flag_df.set_index('Flag'))

                st.write("### Historical Comparison")
                st.write(f"- Team p25: {result.get('historic_p25', 'N/A')}h")
                st.write(f"- Team p75: {result.get('historic_p75', 'N/A')}h")
                st.write(f"- Confidence: {result['confidence']} (limited sprints)")


def show_learning_tab():
    """Show the Learning tab."""
    st.header("Learning Loop")

    st.write("""
    Submit a completed story to add it to the system. This helps improve
    future estimates by including it in the similarity search.
    """)

    # Use scenario-learning as template
    learning = next((s for s in SAMPLES if s['id'] == 'scenario-learning'), None)

    if learning and 'complete_story' in learning:
        story_data = learning['complete_story']

        st.subheader("Completed Story Data")
        st.write(f"**Jira Key**: {story_data['story_id']}")
        st.write(f"**Actual Hours**: {story_data['actual_hours']}")

        st.write("### Contributions")
        for contrib in story_data.get('contributions', []):
            st.write(f"- {contrib['engineer_id']}: {contrib['hours']}h")

        st.write("### Pull Requests")
        for pr in story_data.get('pull_requests', []):
            st.write(f"- {pr.get('pr_number', 'N/A')}: {pr.get('title', '')}")

        st.write("### Blockers")
        for blocker in story_data.get('blockers', []):
            st.write(f"- [{blocker['category'].upper()}] {blocker['description']}: {blocker['blocked_hours']}h")

        if st.button("Learn this story"):
            with st.spinner("Adding to system..."):
                result = learn_from_completed(story_data)

            st.success(f"Learned {result['jira_key']}!")
            st.write(f"- Added to learned stories: {result['learned_stories_count']} total")
            st.write(f"- Graph updated: {result['graph_updated']}")


def main():
    """Main app entry point."""
    st.title("Estimation Calibration Assistant")

    st.write("""
    This tool helps Agile teams improve their estimation accuracy by:
    - Finding similar past stories for comparison
    - Flagging likely under/over-estimates
    - Providing risk signals based on blockers and dependencies
    - Learning from completed stories to improve future estimates
    """)

    st.divider()

    # Main tabs
    tab1, tab2, tab3 = st.tabs(["Estimate", "Sprint", "Learning"])

    with tab1:
        show_estimate_tab()

    with tab2:
        show_sprint_tab()

    with tab3:
        show_learning_tab()


if __name__ == "__main__":
    main()
