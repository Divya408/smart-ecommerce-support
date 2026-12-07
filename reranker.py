from sentence_transformers import CrossEncoder

print("--- Initializing Reranker Model (Week 7) ---")
# Load a lightweight, high-performance cross-encoder model for reranking
rerank_model = CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')

def rerank_results(user_query, retrieved_documents):
    """Rerank retrieved text chunks based on semantic relevance to the query"""
    if not retrieved_documents:
        return []
    
    # Create pairs of [query, document] for the cross-encoder
    pairs = [[user_query, doc] for doc in retrieved_documents]
    
    # Predict relevance scores
    scores = rerank_model.predict(pairs)
    
    # Combine documents with their scores
    scored_docs = list(zip(retrieved_documents, scores))
    
    # Sort by score in descending order (highest relevance first)
    scored_docs.sort(key=lambda x: x[1], reverse=True)
    
    print(f"\n[QUERY] '{user_query}'")
    print("--- [Reranked Results] ---")
    for i, (doc, score) in enumerate(scored_docs, 1):
        print(f"{i}. Score: {score:.4f} | Text: {doc}")
        
    # Return only the top reranked documents
    return [doc for doc, score in scored_docs]

# --- Quick Test ---
if __name__ == "__main__":
    query = "Where can I find gaming consoles?"
    sample_docs = [
        "Product Name: Samsung Prime | Category: Smartphones",
        "Product Name: The Elite Cipher - PlayStation 5 Edition | Category: Toys & Games | Subcategory: Video Games",
        "Product Name: Office Desk Chair | Category: Home & Office"
    ]
    
    rerank_results(query, sample_docs)