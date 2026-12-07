import streamlit as st
import requests
import time

# ---------------------------------------------------------------------------
# Page Configuration
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="ShopSmart Support Assistant",
    page_icon="🛍️",
    layout="centered",
    initial_sidebar_state="expanded",
)

BACKEND_URL = "http://127.0.0.1:8001/support/query"
EVAL_URL = "http://127.0.0.1:8001/support/evaluation"

# ---------------------------------------------------------------------------
# Custom CSS — gives this a real "product" look instead of default Streamlit
# ---------------------------------------------------------------------------
st.markdown("""
<style>
    /* Overall app background */
    .stApp {
        background: linear-gradient(180deg, #0f1117 0%, #151823 100%);
    }

    /* Hide the default Streamlit hamburger menu + footer for a cleaner look */
    #MainMenu, footer { visibility: hidden; }

    /* Custom header banner */
    .custom-header {
        background: linear-gradient(90deg, #2874f0, #1e5fd6);
        padding: 22px 28px;
        border-radius: 14px;
        margin-bottom: 22px;
        box-shadow: 0 8px 24px rgba(40, 116, 240, 0.25);
    }
    .custom-header h1 {
        color: white;
        font-size: 26px;
        margin: 0;
        font-weight: 800;
    }
    .custom-header p {
        color: #e3edff;
        font-size: 14px;
        margin: 6px 0 0;
    }

    /* Chat bubbles */
    [data-testid="stChatMessage"] {
        border-radius: 14px;
        padding: 4px 6px;
        margin-bottom: 6px;
    }

    /* Evaluation metric badges */
    .eval-badge {
        display: inline-block;
        padding: 3px 10px;
        border-radius: 20px;
        font-size: 12px;
        font-weight: 700;
        margin-right: 6px;
    }
    .badge-good { background: #1b3a2a; color: #4ade80; }
    .badge-mid  { background: #3a3316; color: #fbbf24; }
    .badge-bad  { background: #3a1a1a; color: #f87171; }

    /* Sidebar */
    section[data-testid="stSidebar"] {
        background: #11141d;
        border-right: 1px solid #262a3a;
    }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Sidebar — branding + quick info
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### 🛍️ ShopSmart")
    st.caption("Powered by GraphRAG")
    st.markdown("---")
    st.markdown("**How it works**")
    st.markdown(
        "- 🔎 Vector + Graph retrieval\n"
        "- 🎯 Cross-encoder reranking\n"
        "- 🤖 LLM-generated answers\n"
        "- 📊 LLM-as-a-Judge evaluation"
    )
    st.markdown("---")
    if st.button("🗑️ Clear chat"):
        st.session_state.messages = []
        st.rerun()

# ---------------------------------------------------------------------------
# Header banner
# ---------------------------------------------------------------------------
st.markdown("""
<div class="custom-header">
    <h1>🛍️ ShopSmart Support Assistant</h1>
    <p>Your AI-powered shopping companion — backed by vector search and Memgraph Knowledge Graphs.</p>
</div>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Chat history initialization
# ---------------------------------------------------------------------------
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display prior chat history
for message in st.session_state.messages:
    with st.chat_message(message["role"], avatar="🧑‍💻" if message["role"] == "user" else "🤖"):
        st.markdown(message["content"])
        if message["role"] == "assistant" and message.get("evaluation"):
            ev = message["evaluation"]
            with st.expander("📊 Evaluation Metrics (LLM-as-a-Judge)"):
                col1, col2 = st.columns(2)
                col1.metric("Groundedness", f"{ev.get('groundedness_score', 0)} / 5.0")
                col2.metric("Relevance", f"{ev.get('relevance_score', 0)} / 5.0")
                rate = ev.get("hallucination_rate", "N/A")
                badge_class = "badge-good" if rate == "Low" else ("badge-mid" if rate == "Moderate" else "badge-bad")
                st.markdown(f'<span class="eval-badge {badge_class}">Hallucination: {rate}</span>', unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Evaluation helpers: the judge runs in the background on the server
# ---------------------------------------------------------------------------
def poll_evaluation(eval_id, timeout=240):
    """Ask the backend every 2 seconds until the judge's scores are ready."""
    waited = 0
    while waited < timeout:
        try:
            r = requests.get(f"{EVAL_URL}/{eval_id}", timeout=10)
            if r.status_code == 200 and r.json().get("status") in ("done", "error"):
                return r.json()
        except Exception:
            pass
        time.sleep(2)
        waited += 2
    return None


def show_evaluation(ev):
    col1, col2 = st.columns(2)
    col1.metric("Groundedness", f"{ev['groundedness_score']} / 5.0")
    col2.metric("Relevance", f"{ev['relevance_score']} / 5.0")
    rate = ev["hallucination_rate"]
    badge_class = "badge-good" if rate == "Low" else ("badge-mid" if rate == "Moderate" else "badge-bad")
    st.markdown(f'<span class="eval-badge {badge_class}">Hallucination: {rate}</span>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# User input prompt box
# ---------------------------------------------------------------------------
if prompt := st.chat_input("Ask a question about a product (e.g., 'What phone models are discounted?')..."):
    st.session_state.messages.append({"role": "user", "content": prompt, "evaluation": None})
    with st.chat_message("user", avatar="🧑‍💻"):
        st.markdown(prompt)

    with st.chat_message("assistant", avatar="🤖"):
        data = None
        with st.spinner("Searching knowledge graph & vector base..."):
            try:
                response = requests.post(BACKEND_URL, json={"query": prompt}, timeout=180)
                if response.status_code == 200:
                    data = response.json()
                else:
                    st.error(f"Server error: Status code {response.status_code}")
            except Exception as e:
                st.error(f"Error communicating with the support server: {e}")

        if data:
            answer = data.get("response", "No response received.")
            st.markdown(answer)  # shown as soon as it is ready

            evaluation = None
            with st.expander("📊 Evaluation Metrics (LLM-as-a-Judge)"):
                slot = st.empty()
                slot.info("Evaluating the answer in the background...")
                result = poll_evaluation(data.get("eval_id", ""))
                if result and result.get("status") == "done":
                    evaluation = {
                        "groundedness_score": result.get("groundedness_score", 0),
                        "relevance_score": result.get("relevance_score", 0),
                        "hallucination_rate": result.get("hallucination_rate", "N/A"),
                    }
                    with slot.container():
                        show_evaluation(evaluation)
                else:
                    slot.warning("The evaluation is unavailable right now. The answer above is still valid.")

            st.session_state.messages.append({"role": "assistant", "content": answer, "evaluation": evaluation})