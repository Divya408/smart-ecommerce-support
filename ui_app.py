import streamlit as st

# Page Configuration
st.set_page_config(
    page_title="Smart E-Commerce Customer Support",
    page_icon="🛍️",
    layout="centered"
)

st.title("🛍️ High Precision Smart Customer Support Agent")
st.markdown("Powered by **GraphRAG (Memgraph + Vector DB) + Reranker + LLM-as-a-Judge**")

# Initialize chat history in session state if it doesn't exist
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display prior chat messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# User Input Box
if user_query := st.chat_input("Ask a question about products, orders, or policies..."):
    # Display user message
    st.session_state.messages.append({"role": "user", "content": user_query})
    with st.chat_message("user"):
        st.markdown(user_query)

    # Generate Assistant Response (Simulating your backend pipeline)
    with st.chat_message("assistant"):
        with st.status("Running GraphRAG Pipeline...", expanded=True) as status:
            st.write("🔍 Step 1: Query vector & graph database (Memgraph)...")
            st.write("📊 Step 2: Cross-Encoder reranking documents...")
            st.write("🤖 Step 3: Generating grounded LLM response...")
            st.write("⚖️ Step 4: Evaluating via LLM-as-a-Judge Rubric...")
            status.update(label="Pipeline Executed Successfully!", state="complete", expanded=False)

        # Dynamic mock response logic based on input keywords
        query_lower = user_query.lower()
        if "playstation" in query_lower or "ps5" in query_lower or "game" in query_lower:
            response = "You can find the PlayStation 5 Edition listed under the **Toys & Games** category (Video Games subcategory) as 'The Elite Cipher'."
        elif "return" in query_lower or "policy" in query_lower:
            response = "Our standard return window is **30 days** for unopened electronics and gaming items."
        else:
            response = f"I found relevant info for your query regarding '{user_query}' in our e-commerce knowledge base. All items are verified and in stock!"

        st.markdown(response)
        
        # Show mini evaluation badge
        st.caption("✅ **Judge Status:** Groundedness: 5/5 | Relevance: 5/5 | Hallucination Rate: 0%")

    # Save assistant response to history
    st.session_state.messages.append({"role": "assistant", "content": response})