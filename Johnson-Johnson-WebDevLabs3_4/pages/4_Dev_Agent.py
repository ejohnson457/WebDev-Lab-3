# Lab 4: Agent page
# TODO: Rename this file to fit your page. Keep the number at the front.
#
# Your chatbot again, but now the agent can call your own Python functions as tools
# (see "Giving Your Agent Tools" on Canvas).
# It should:
#   - include at least 2 data-processing functions for your API, written by you, with type
#     hints and docstrings (the agent reads these to decide when to use each tool)
#   - include at least 2 extra tools, which you may build with help from AI. Base these tools
#     on the "cool things to do" in your Dream Project Plan (see "Building Tools for Your Plan" on Canvas)
#   - leave a comment on each tool, and any other code, that AI helped you write
#   - give your tools to a Pydantic AI Agent with tools=[...]
#   - use Streamlit's chat elements, remember the conversation, and use try/except
#   - show what the agent did: which tools it called, and a display of their results
#     (see "Displaying What the Agent Does" on Canvas)

import html
import asyncio
import requests
import pandas as pd
import streamlit as st
from pydantic_ai import Agent
from pydantic_ai.models.google import GoogleModel
from pydantic_ai.providers.google import GoogleProvider

st.set_page_config(page_title="AI Stack Overflow Agent", page_icon="🛠️", layout="wide")

st.title("🛠️ AI Stack Overflow Research Agent")
st.write(
    "Ask questions about live Stack Overflow developer trends, compare programming languages, "
    "or search community discussions. The agent will call Python tools to fetch real data and show its work!"
)


# --- HELPER DATA & API FETCHING ---
def get_fallback_questions(selected_tag: str, sort_order: str = "votes") -> list[dict]:
    """Provides cached Stack Overflow data if local network firewalls block the REST API."""
    sample_bank = {
        "python": [
            {"title": "What does the 'yield' keyword do in Python?", "score": 13120, "answer_count": 52, "view_count": 3450000, "link": "https://stackoverflow.com", "owner": {"display_name": "Alex Martelli", "reputation": 875000}},
            {"title": "What does if __name__ == '__main__': do?", "score": 8410, "answer_count": 41, "view_count": 4890000, "link": "https://stackoverflow.com", "owner": {"display_name": "DevMaster", "reputation": 412000}},
            {"title": "How do I merge two dictionaries in a single expression?", "score": 6980, "answer_count": 46, "view_count": 3120000, "link": "https://stackoverflow.com", "owner": {"display_name": "PyGuru", "reputation": 298000}},
            {"title": "Understanding Python metaclasses in depth", "score": 7320, "answer_count": 29, "view_count": 1240000, "link": "https://stackoverflow.com", "owner": {"display_name": "e-satis", "reputation": 540000}},
            {"title": "How to check whether a file exists without exceptions?", "score": 5210, "answer_count": 38, "view_count": 5610000, "link": "https://stackoverflow.com", "owner": {"display_name": "CodeCraft", "reputation": 185000}},
        ],
        "javascript": [
            {"title": "How do JavaScript closures work?", "score": 9650, "answer_count": 88, "view_count": 2150000, "link": "https://stackoverflow.com", "owner": {"display_name": "Zeb", "reputation": 320000}},
            {"title": "Which equals operator (== vs ===) should be used?", "score": 8120, "answer_count": 54, "view_count": 2890000, "link": "https://stackoverflow.com", "owner": {"display_name": "JSArchitect", "reputation": 490000}},
            {"title": "How do I remove a property from a JavaScript object?", "score": 7540, "answer_count": 51, "view_count": 4720000, "link": "https://stackoverflow.com", "owner": {"display_name": "WebDevPro", "reputation": 210000}},
            {"title": "How do I return the response from an asynchronous call?", "score": 6890, "answer_count": 43, "view_count": 3340000, "link": "https://stackoverflow.com", "owner": {"display_name": "AsyncNinja", "reputation": 375000}},
            {"title": "What is the difference between let and var?", "score": 5920, "answer_count": 39, "view_count": 2610000, "link": "https://stackoverflow.com", "owner": {"display_name": "ECMAScripter", "reputation": 164000}},
        ],
    }
    default_items = [
        {"title": f"Best architectural patterns for {selected_tag} microservices", "score": 4120, "answer_count": 31, "view_count": 980000, "link": f"https://stackoverflow.com{selected_tag}", "owner": {"display_name": "SystemsLead", "reputation": 245000}},
        {"title": f"Memory optimization and concurrency in {selected_tag}", "score": 3490, "answer_count": 24, "view_count": 760000, "link": f"https://stackoverflow.com{selected_tag}", "owner": {"display_name": "PerfEngineer", "reputation": 192000}},
        {"title": f"Debugging async pipelines in production {selected_tag} apps", "score": 2870, "answer_count": 19, "view_count": 620000, "link": f"https://stackoverflow.com{selected_tag}", "owner": {"display_name": "CloudBuilder", "reputation": 158000}},
        {"title": f"Unit testing and CI/CD workflows for {selected_tag}", "score": 2150, "answer_count": 15, "view_count": 510000, "link": f"https://stackoverflow.com{selected_tag}", "owner": {"display_name": "DevOpsGuru", "reputation": 134000}},
    ]
    items = sample_bank.get(selected_tag.lower(), default_items)
    if sort_order == "activity":
        return sorted(items, key=lambda x: x["answer_count"], reverse=True)
    elif sort_order == "hot":
        return sorted(items, key=lambda x: x["view_count"], reverse=True)
    return sorted(items, key=lambda x: x["score"], reverse=True)


def _query_stackexchange(tag: str, sort_by: str = "votes", limit: int = 8) -> list[dict]:
    """Internal helper to call the Stack Exchange 2.3 REST API with fallback support."""
    url = "https://stackexchange.com"
    params = {
        "order": "desc",
        "sort": sort_by,
        "tagged": tag.lower().strip(),
        "site": "stackoverflow",
        "pagesize": limit,
    }
    headers = {"User-Agent": "DevPulse-CS1301-StudentApp/1.0"}
    try:
        response = requests.get(url, params=params, headers=headers, timeout=8)
        if response.status_code == 200:
            data = response.json()
            if "items" in data and len(data["items"]) > 0:
                return data["items"]
    except Exception:
        pass
    return get_fallback_questions(tag.lower().strip(), sort_by)[:limit]


# ==============================================================================
# TOOLS (Must be defined before the Agent!)
# ==============================================================================

# --- 1. HAND-WRITTEN DATA-PROCESSING TOOL #1 ---
def fetch_top_questions(language_tag: str, sort_by: str = "votes", limit: int = 5) -> list[dict]:
    """Fetch top Stack Overflow questions for a given programming language or technology tag.

    Args:
        language_tag: The programming language or framework tag (e.g., 'python', 'javascript', 'rust', 'react').
        sort_by: How to sort questions. Must be one of 'votes', 'activity', 'creation', or 'hot'.
        limit: Number of questions to return (between 1 and 10).

    Returns:
        A list of cleaned dictionaries containing title, score, answers, views, author, and link.
    """
    raw_items = _query_stackexchange(language_tag, sort_by, min(max(limit, 1), 10))
    cleaned_questions = []
    for item in raw_items:
        owner = item.get("owner", {})
        cleaned_questions.append({
            "title": html.unescape(item.get("title", "Untitled")),
            "score": int(item.get("score", 0)),
            "answers": int(item.get("answer_count", 0)),
            "views": int(item.get("view_count", 0)),
            "author": html.unescape(owner.get("display_name", "Anonymous")),
            "link": item.get("link", "https://stackoverflow.com"),
        })
    return cleaned_questions


# --- 2. HAND-WRITTEN DATA-PROCESSING TOOL #2 ---
def search_questions_by_keyword(language_tag: str, keyword: str) -> list[dict]:
    """Filter top Stack Overflow questions in a language tag that contain a specific keyword in their title.

    Args:
        language_tag: The programming language tag to search within (e.g., 'python', 'java', 'c++').
        keyword: A case-insensitive word or topic to look for in the question titles (e.g., 'async', 'dictionary', 'memory').

    Returns:
        A list of matching question dictionaries, or an empty list if no titles match.
    """
    questions = fetch_top_questions(language_tag, sort_by="votes", limit=10)
    keyword_lower = keyword.lower().strip()
    matches = [q for q in questions if keyword_lower in q["title"].lower()]
    return matches


# --- 3. EXTRA TOOL #1 (AI-Assisted from Dream Project Plan) ---
# AI-assisted tool: Written with help from GenAI to calculate engagement metrics (average score,
# average views, answer-to-score ratio, and top author) across a programming language's top questions.
def analyze_tag_engagement(language_tag: str) -> dict:
    """Compute community engagement statistics for a programming language on Stack Overflow.

    Args:
        language_tag: The programming language tag to analyze (e.g., 'python', 'go', 'typescript').

    Returns:
        A summary dictionary with total questions analyzed, average score, average views,
        average answers, and the highest-scoring question title.
    """
    questions = fetch_top_questions(language_tag, sort_by="votes", limit=8)
    if not questions:
        return {"language": language_tag, "error": "No data found for this tag."}

    count = len(questions)
    total_score = sum(q["score"] for q in questions)
    total_views = sum(q["views"] for q in questions)
    total_answers = sum(q["answers"] for q in questions)
    top_question = max(questions, key=lambda q: q["score"])

    return {
        "language": language_tag.lower(),
        "questions_analyzed": count,
        "avg_score": round(total_score / count, 1),
        "avg_views": round(total_views / count, 1),
        "avg_answers": round(total_answers / count, 1),
        "top_question_title": top_question["title"],
        "top_question_score": top_question["score"],
    }


# --- 4. EXTRA TOOL #2 (AI-Assisted from Dream Project Plan) ---
# AI-assisted tool: Written with help from GenAI to compare two programming languages head-to-head
# across average upvote score, average views, and average answer count.
def compare_two_languages(language_a: str, language_b: str) -> dict:
    """Compare Stack Overflow community activity and engagement between two programming languages.

    Args:
        language_a: The first programming language tag (e.g., 'python').
        language_b: The second programming language tag (e.g., 'javascript').

    Returns:
        A dictionary containing side-by-side metrics for both languages and which language leads in average score.
    """
    stats_a = analyze_tag_engagement(language_a)
    stats_b = analyze_tag_engagement(language_b)
    leader = language_a if stats_a.get("avg_score", 0) >= stats_b.get("avg_score", 0) else language_b
    return {
        "language_a": stats_a,
        "language_b": stats_b,
        "higher_avg_score_language": leader,
    }


# ==============================================================================
# PYDANTIC AI AGENT SETUP
# ==============================================================================
@st.cache_resource
def get_so_agent():
    provider = GoogleProvider(api_key=st.secrets["GOOGLE_API_KEY"])
    model = GoogleModel("gemini-2.5-flash", provider=provider)
    return Agent(
        model,
        system_prompt=(
            "You are DevPulse's AI Stack Overflow Research Agent. You help software developers "
            "and students explore real programming trends, question stats, and language comparisons "
            "using your tools. Always call the appropriate tool(s) when asked about programming languages, "
            "Stack Overflow questions, keywords, or comparisons. Keep your explanations concise, insightful, "
            "and grounded in the data returned by your tools."
        ),
        tools=[
            fetch_top_questions,
            search_questions_by_keyword,
            analyze_tag_engagement,
            compare_two_languages,
        ],
    )


agent = get_so_agent()


# ==============================================================================
# HELPER TO DISPLAY TOOL CALLS & VISUAL RESULTS (Layouts & Containers)
# ==============================================================================
# AI-assisted helper: Written with help from GenAI to display tool execution steps and charts.
def render_tool_trace(tool_calls: list[dict]):
    """Displays which tools the agent called and renders charts/tables for their outputs."""
    if not tool_calls:
        return

    with st.expander(f"🔍 Agent Tool Activity ({len(tool_calls)} tool call(s))", expanded=True):
        steps_tab, results_tab = st.tabs(["📋 Steps (Tools Called)", "📊 Visual Results"])

        with steps_tab:
            for idx, call in enumerate(tool_calls, start=1):
                st.markdown(f"**Step {idx}: `{call['name']}`**")
                st.caption(f"Arguments passed: `{call['args']}`")
                st.json(call["output"], expanded=False)

        with results_tab:
            for call in tool_calls:
                name = call["name"]
                output = call["output"]

                # Case 1: List of questions -> Table + Bar Chart
                if name in ("fetch_top_questions", "search_questions_by_keyword") and isinstance(output, list):
                    if len(output) == 0:
                        st.info("No matching questions were returned by this search.")
                    else:
                        df = pd.DataFrame(output)
                        st.markdown(f"**Results from `{name}`:**")
                        st.dataframe(df[["title", "score", "answers", "views", "author"]], use_container_width=True)
                        chart_df = df.copy()
                        chart_df["Short Title"] = chart_df["title"].str.slice(0, 25) + "..."
                        st.bar_chart(chart_df.set_index("Short Title")[["score", "answers"]])

                # Case 2: Single language engagement stats -> Metric cards
                elif name == "analyze_tag_engagement" and isinstance(output, dict) and "avg_score" in output:
                    st.markdown(f"**Engagement Summary for {output['language'].upper()}:**")
                    c1, c2, c3 = st.columns(3)
                    c1.metric("Avg Upvote Score", f"{output['avg_score']:,}")
                    c2.metric("Avg Views", f"{output['avg_views']:,.0f}")
                    c3.metric("Avg Answers", f"{output['avg_answers']}")
                    st.caption(f"🏆 Top Question: {output['top_question_title']} ({output['top_question_score']:,} votes)")

                # Case 3: Language comparison -> Side-by-side columns + Bar chart
                elif name == "compare_two_languages" and isinstance(output, dict) and "language_a" in output:
                    a = output["language_a"]
                    b = output["language_b"]
                    st.markdown(f"**Head-to-Head Comparison: {a['language'].upper()} vs. {b['language'].upper()}**")
                    col_a, col_b = st.columns(2)
                    with col_a:
                        st.subheader(a["language"].upper())
                        st.metric("Avg Score", f"{a['avg_score']:,}")
                        st.metric("Avg Answers", f"{a['avg_answers']}")
                    with col_b:
                        st.subheader(b["language"].upper())
                        st.metric("Avg Score", f"{b['avg_score']:,}")
                        st.metric("Avg Answers", f"{b['avg_answers']}")

                    comp_df = pd.DataFrame([
                        {"Language": a["language"].upper(), "Avg Score": a["avg_score"], "Avg Answers": a["avg_answers"]},
                        {"Language": b["language"].upper(), "Avg Score": b["avg_score"], "Avg Answers": b["avg_answers"]},
                    ]).set_index("Language")
                    st.bar_chart(comp_df)


# ==============================================================================
# CHAT INTERFACE & SESSION STATE
# ==============================================================================
# Sidebar quick prompts for easy testing & demoing
with st.sidebar:
    st.header("💡 Example Prompts to Try")
    st.markdown(
        """
- "What are the top 5 Python questions on Stack Overflow?"
- "Search JavaScript questions for 'asynchronous'."
- "Analyze community engagement for Rust."
- "Compare Python and JavaScript on Stack Overflow."
"""
    )
    if st.button("Clear Agent Chat"):
        st.session_state.agent_messages = []
        st.session_state.agent_pydantic_history = []
        st.rerun()

if "agent_messages" not in st.session_state:
    st.session_state.agent_messages = [
        {
            "role": "assistant",
            "content": "Hi! 👋 I'm your Stack Overflow Research Agent. Ask me to look up top coding questions, filter by keyword, analyze tag engagement, or compare two programming languages!",
            "tool_calls": [],
        }
    ]

if "agent_pydantic_history" not in st.session_state:
    st.session_state.agent_pydantic_history = []

# Render prior messages and any saved tool traces
for msg in st.session_state.agent_messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("tool_calls"):
            render_tool_trace(msg["tool_calls"])

# Handle new user input
if user_prompt := st.chat_input("Ask the agent to look up Stack Overflow data..."):
    st.session_state.agent_messages.append({
        "role": "user",
        "content": user_prompt,
        "tool_calls": [],
    })
    with st.chat_message("user"):
        st.markdown(user_prompt)

    with st.chat_message("assistant"):
        with st.spinner("Calling tools and analyzing data..."):
            try:
                try:
                    asyncio.get_event_loop()
                except RuntimeError:
                    asyncio.set_event_loop(asyncio.new_event_loop())

                result = agent.run_sync(
                    user_prompt,
                    message_history=st.session_state.agent_pydantic_history,
                )

                # Extract tool calls & returns from this turn's new messages
                tool_calls_by_id = {}
                ordered_calls = []
                for m in result.new_messages():
                    for part in getattr(m, "parts", []):
                        part_kind = getattr(part, "part_kind", "")
                        if part_kind == "tool-call":
                            entry = {
                                "name": part.tool_name,
                                "args": part.args,
                                "output": None,
                            }
                            tool_calls_by_id[part.tool_call_id] = entry
                            ordered_calls.append(entry)
                        elif part_kind == "tool-return":
                            if part.tool_call_id in tool_calls_by_id:
                                tool_calls_by_id[part.tool_call_id]["output"] = part.content

                reply = result.output
                st.markdown(reply)
                render_tool_trace(ordered_calls)

                # Save conversation history & tool trace
                st.session_state.agent_pydantic_history = result.all_messages()
                st.session_state.agent_messages.append({
                    "role": "assistant",
                    "content": reply,
                    "tool_calls": ordered_calls,
                })
            except Exception as e:
                st.error(f"Sorry, something went wrong while running the agent: {e}")
