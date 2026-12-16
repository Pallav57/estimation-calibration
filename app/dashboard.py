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
from load_data import load_all_data


# ---------------------------------------------------------------------------
# Page setup
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Estimation Calibration Assistant",
    page_icon="📊",
    layout="wide",
)

st.markdown("""
<style>
div[data-testid="stMetric"] {
    background: #ffffff;
    border: 1px solid #e3e8ee;
    border-radius: 12px;
    padding: 14px 18px;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
}
.block-container { padding-top: 1.8rem; }
</style>
""", unsafe_allow_html=True)

# Shared data
SAMPLES_PATH = Path(__file__).parent.parent / 'data' / 'raw' / 'samples.json'
SAMPLES = json.load(open(SAMPLES_PATH, 'r'))
DATA = load_all_data()
TEAMS = {t['id']: t['name'] for t in DATA['teams']}
SPRINTS = {s['id']: {'name': s['name'], 'team_id': s['team_id']} for s in DATA['sprints']}
LEARNED_PATH = Path(__file__).parent.parent / 'data' / 'processed' / 'learned_stories.json'

FLAG_STYLES = {
    'likely_under': ('LIKELY UNDER', '#d64545'),
    'likely_over': ('LIKELY OVER', '#3b7dd8'),
    'consistent': ('CONSISTENT', '#2f9e63'),
    'insufficient_history': ('INSUFFICIENT HISTORY', '#7a8288'),
}
RISK_COLORS = {'high': '#d64545', 'medium': '#d99000', 'low': '#2f9e63'}
CONFIDENCE_COLORS = {'high': '#2f9e63', 'medium': '#d99000', 'low': '#7a8288'}


def _badge(text, color):
    """Render a colored pill badge (HTML)."""
    return (
        f'<span style="background:{color}; color:#fff; padding:3px 12px;'
        f' border-radius:14px; font-weight:600; font-size:0.85rem;'
        f' letter-spacing:0.4px;">{text}</span>'
    )


def _badges(result):
    """Flag + confidence + risk badges for an estimate result."""
    flag_label, flag_color = FLAG_STYLES.get(result['flag'], (result['flag'].upper(), '#7a8288'))
    risk_color = RISK_COLORS.get(result['risk']['level'], '#7a8288')
    conf_color = CONFIDENCE_COLORS.get(result['confidence'], '#7a8288')
    return (
        f'<div style="display:flex; gap:10px; flex-wrap:wrap; margin:4px 0 14px;">'
        f'{_badge(flag_label, flag_color)}'
        f'{_badge("CONFIDENCE: " + result["confidence"].upper(), conf_color)}'
        f'{_badge("RISK: " + result["risk"]["level"].upper(), risk_color)}'
        f'</div>'
    )


def _range_bar(proposed, p25, median, p75):
    """HTML bar showing where the proposed estimate sits vs the history range."""
    lo = min(proposed, p25) - 1
    hi = max(proposed, p75) + 1
    if hi <= lo:
        return ""

    def pos(v):
        return (v - lo) / (hi - lo) * 100

    band_left = pos(p25)
    band_width = max(pos(p75) - pos(p25), 2)
    return f"""
    <div style="position:relative; height:16px; background:#eceff3; border-radius:8px; margin:14px 0 4px;">
      <div style="position:absolute; left:{band_left:.1f}%; width:{band_width:.1f}%;
                  top:0; height:100%; background:rgba(59,125,216,0.28); border-radius:6px;"></div>
      <div style="position:absolute; left:{pos(median):.1f}%; top:-4px; width:2px;
                  height:24px; background:#3b7dd8; border-radius:1px;"></div>
      <div style="position:absolute; left:{pos(proposed):.1f}%; top:-9px;
                  width:0; height:0; transform:translateX(-6px);
                  border-left:7px solid transparent; border-right:7px solid transparent;
                  border-top:10px solid #d64545;"></div>
    </div>
    <div style="display:flex; justify-content:space-between; font-size:0.78rem; color:#6b7280;">
      <span>{lo:.0f}h</span>
      <span>▲ your estimate&nbsp;&nbsp;| median {median:.0f}h&nbsp;&nbsp;blue band = p25–p75 of similar stories ({p25:.0f}–{p75:.0f}h)</span>
      <span>{hi:.0f}h</span>
    </div>
    """


# ---------------------------------------------------------------------------
# Estimate tab
# ---------------------------------------------------------------------------

def show_estimate_tab():
    st.write("""
    Enter a story and get an estimate check with evidence: similar past stories,
    a confidence level, and risk signals from the graph.
    """)

    mode = st.radio("Input", ["Use a sample scenario", "Type your own story"], horizontal=True)

    if mode == "Use a sample scenario":
        scenario_names = [s['id'] for s in SAMPLES if 'input' in s]
        selected = st.selectbox(
            "Choose a scenario",
            scenario_names,
            format_func=lambda x: next((s for s in SAMPLES if s['id'] == x), {}).get('name', x),
        )
        if st.button("🔍 Analyze this story", type="primary"):
            story = next(s for s in SAMPLES if s['id'] == selected)['input']
            with st.spinner("Analyzing..."):
                result = estimate_story(story, k=5)
            _display_estimate_result(result)
    else:
        c1, c2 = st.columns(2)
        title = c1.text_input("Title", "Implement new feature")
        estimate_hours = c1.number_input("Proposed estimate (hours)", min_value=0.5, value=8.0, step=0.5)
        description = c2.text_area("Description", "Add support for...")
        c_left, c_right = st.columns(2)
        labels = c_left.text_input("Labels (comma-separated)", "feature,backend")
        components = c_right.text_input("Components (comma-separated)", "api")

        if st.button("🔍 Analyze manual story", type="primary"):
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
            _display_estimate_result(result)


def _display_estimate_result(result):
    """Show a full estimate result with evidence."""
    st.markdown(_badges(result), unsafe_allow_html=True)

    stats = result['neighbour_stats']
    gap = stats['median'] - result['proposed_hours']
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Proposed estimate", f"{result['proposed_hours']:g} h")
    c2.metric("Neighbour median", f"{stats['median']:g} h")
    c3.metric("Similar stories", stats['n'])
    c4.metric("Gap vs history", f"{gap:+g} h",
              delta_color="inverse" if gap > 0 else "normal")

    if stats['n'] > 0 and stats['median'] > 0:
        st.markdown(_range_bar(
            result['proposed_hours'], stats['p25'], stats['median'], stats['p75']
        ), unsafe_allow_html=True)

    # Explanation (the part before the risk line)
    base, _, _ = result['explanation'].partition(' Risk: ')
    if base.strip():
        st.info(base.strip())

    # Risk box, colored by level
    level = result['risk']['level']
    box = {'high': st.error, 'medium': st.warning, 'low': st.success}[level]
    reasons = "; ".join(result['risk']['reasons']) or "no significant risk factors detected"
    box(f"**Risk level: {level.upper()}** — {reasons}")

    if result['neighbours']:
        st.subheader("Similar past stories")
        df = pd.DataFrame(result['neighbours'])
        df = df[['jira_key', 'title', 'similarity', 'original_estimate_hours',
                 'actual_effort_hours', 'files_changed']]
        df.columns = ['Jira', 'Title', 'Similarity', 'Estimate (h)', 'Actual (h)', 'Files changed']
        df['Similarity'] = df['Similarity'].round(3)
        st.dataframe(df, hide_index=True, width='stretch')

    if result['likely_files']:
        st.subheader("Files likely affected")
        st.markdown(" · ".join(f"`{p}` (×{n})" for p, n in result['likely_files']))

    if result['experts']:
        st.subheader("People to ask about this area")
        st.caption(
            "Ranked by logged hours and PR activity on similar stories — "
            "for finding who to consult or pair with, not for evaluating people."
        )
        for e in result['experts']:
            st.markdown(f"- **{e['name']}** — {e['hours']:g} h on similar work, {e['prs_authored']} PRs")


# ---------------------------------------------------------------------------
# Sprint tab
# ---------------------------------------------------------------------------

def show_sprint_tab():
    st.write("""
    Check whether a team's sprint commitment matches what similar past work
    actually took. With only a handful of sprints per team, treat the signal
    as directional (low confidence).
    """)

    team_options = list(TEAMS.items())
    selected_team = st.selectbox(
        "Select team", team_options, format_func=lambda x: x[1],
    )
    team_id = selected_team[0]
    team_sprints = [(sid, s['name']) for sid, s in SPRINTS.items() if s['team_id'] == team_id]
    selected_sprint = st.selectbox("Select sprint", team_sprints, format_func=lambda x: x[1])

    if st.button("🔍 Analyze sprint", type="primary"):
        with st.spinner("Analyzing sprint..."):
            result = analyze_sprint(selected_sprint[0])

        c1, c2, c3 = st.columns(3)
        c1.metric("Stories", result['story_count'])
        c2.metric("Committed", f"{result['committed_hours']:.1f} h")
        diff = result['evidence_adjusted_hours'] - result['committed_hours']
        c3.metric("Evidence-adjusted", f"{result['evidence_adjusted_hours']:.1f} h",
                  delta=f"{diff:+.1f} h vs committed",
                  delta_color="inverse" if diff > 0 else "normal")

        signal, reason = result['signal'], result.get('reason', '')
        if signal == 'risky':
            st.error(f"🚨 **RISKY** — {reason}")
        elif signal == 'under_committed':
            st.warning(f"**UNDER-COMMITTED** — {reason}")
        else:
            st.success(f"**REALISTIC** — {reason}")

        if result['flag_counts']:
            st.subheader("Flag distribution")
            flag_df = pd.DataFrame([{'Flag': k, 'Count': v} for k, v in result['flag_counts'].items()])
            st.bar_chart(flag_df.set_index('Flag'))

        st.caption(
            f"Team history: p25 = {result.get('historic_p25', 0):.0f} h, "
            f"p75 = {result.get('historic_p75', 0):.0f} h of completed sprints · "
            f"confidence: {result['confidence']} (few sprints per team)"
        )


# ---------------------------------------------------------------------------
# Learning tab
# ---------------------------------------------------------------------------

def _followup_story():
    return next(s for s in SAMPLES if s['id'] == 'scenario-followup')['input']


def _mini_summary(label, result, highlight_id=None):
    """Compact summary of an estimate result, in a column."""
    flag_label, flag_color = FLAG_STYLES.get(result['flag'], (result['flag'].upper(), '#7a8288'))
    st.markdown(f"#### {label}")
    st.markdown(_badge(flag_label, flag_color), unsafe_allow_html=True)
    st.markdown(
        f"**Median:** {result['neighbour_stats']['median']:g} h · "
        f"**Confidence:** {result['confidence']}"
    )
    st.markdown("**Top neighbours:**")
    for n in result['neighbours'][:4]:
        mark = " ✅ *just learned*" if n['story_id'] == highlight_id else ""
        st.markdown(f"- {n['jira_key']} — {n['actual_effort_hours']:g} h actual (sim {n['similarity']:.2f}){mark}")


def show_learning_tab():
    st.write("""
    Submit a completed story and watch the system learn: the follow-up estimate
    is re-run before and after, so you can see exactly what changed.
    """)

    learning = next((s for s in SAMPLES if s['id'] == 'scenario-learning'), None)
    if not learning or 'complete_story' not in learning:
        st.warning("scenario-learning not found in samples.json")
        return
    story_data = learning['complete_story']

    st.markdown(
        f"**Completed story:** `{story_data['story_id']}` — "
        f"estimate {next((s for s in DATA['stories'] if s['jira_key'] == story_data['story_id']), {}).get('original_estimate_hours', '?')} h → "
        f"actual **{story_data['actual_hours']} h**"
    )
    with st.expander("Story details (contributions, PRs, blockers)"):
        for contrib in story_data.get('contributions', []):
            st.write(f"- {contrib['engineer_id']}: {contrib['hours']}h")
        for pr in story_data.get('pull_requests', []):
            st.write(f"- PR #{pr.get('pr_number', 'N/A')}: {pr.get('title', '')}")
        for blocker in story_data.get('blockers', []):
            st.write(f"- [{blocker['category'].upper()}] {blocker['description']} — {blocker['blocked_hours']}h blocked")

    # Baseline follow-up estimate (cached per session; refreshed on reset/learn)
    if 'learn_baseline' not in st.session_state:
        with st.spinner("Computing current follow-up estimate..."):
            st.session_state['learn_baseline'] = estimate_story(_followup_story(), k=5)

    before = st.session_state['learn_baseline']
    col_a, col_b = st.columns(2)
    with col_a:
        _mini_summary("Follow-up estimate today", before)

    if st.button("🧠 Learn this story", type="primary"):
        with st.spinner("Adding to history..."):
            learn_from_completed(story_data)
        with st.spinner("Re-running follow-up estimate..."):
            after = estimate_story(_followup_story(), k=5)
        st.session_state['learn_baseline'] = after

        with col_b:
            _mini_summary("Follow-up after learning", after, highlight_id='story-127')
        st.success(
            f"The system learned `{story_data['story_id']}` "
            f"({story_data['actual_hours']} h actual). Follow-up median moved "
            f"{before['neighbour_stats']['median']:g} h → {after['neighbour_stats']['median']:g} h."
        )
    else:
        with col_b:
            st.markdown("#### After learning")
            if LEARNED_PATH.exists():
                st.info("This story was already learned earlier — the left column reflects it. Use Reset to re-demo.")
            else:
                st.write("Click **Learn this story** to see the difference.")

    if st.button("🔄 Reset (forget learned stories)"):
        if LEARNED_PATH.exists():
            LEARNED_PATH.unlink()
        st.session_state.pop('learn_baseline', None)
        st.rerun()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    st.title("📊 Estimation Calibration Assistant")
    st.caption(
        "Compare new work to similar past work, warn when the estimate disagrees "
        "with history — and show the evidence for why."
    )
    st.divider()

    tab1, tab2, tab3 = st.tabs(["🎯 Estimate a story", "📅 Sprint view", "🧠 Learning loop"])

    with tab1:
        show_estimate_tab()
    with tab2:
        show_sprint_tab()
    with tab3:
        show_learning_tab()

    st.divider()
    st.caption(
        "Supports judgment, never replaces it · Estimates in hours · "
        "Expertise output is for finding who to ask, not for evaluating people"
    )


if __name__ == "__main__":
    main()
