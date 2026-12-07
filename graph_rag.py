import os
import chromadb
from sentence_transformers import SentenceTransformer
from neo4j import GraphDatabase

print("--- Initializing GraphRAG Hybrid Retrieval Pipeline (Week 6) ---")

# 1. Initialize Vector Database (ChromaDB)
chroma_client = chromadb.PersistentClient(path="./chroma_db")
vector_collection = chroma_client.get_or_create_collection(name="ecommerce_products")
embedding_model = SentenceTransformer('all-MiniLM-L6-v2')

# 2. Initialize Memgraph Knowledge Graph Connection
URI = "bolt://localhost:7687"
graph_driver = GraphDatabase.driver(URI, auth=("", ""))

def vector_search(query, top_k=2):
    """Perform semantic search using ChromaDB"""
    query_embedding = embedding_model.encode([query]).tolist()
    results = vector_collection.query(
        query_embeddings=query_embedding,
        n_results=top_k
    )
    return results['documents'][0], results['metadatas'][0]

def graph_search(category_name):
    """Perform relational lookup using Memgraph Cypher query"""
    with graph_driver.session() as session:
        # Use toLower() for safe, robust case-insensitive matching in Memgraph
        result = session.run("""
            MATCH (p:Product)-[:BELONGS_TO]->(s:Subcategory)-[:PART_OF]->(c:Category)
            WHERE toLower(c.name) CONTAINS toLower($category_name)
            RETURN p.name AS product, p.price AS price, s.name AS subcategory
            LIMIT 3
        """, category_name=category_name)
        
        records = [record.data() for record in result]
        return records

def hybrid_rag_retrieve(user_query):
    """Combine Vector Search and Graph Search results"""
    print(f"\n[QUERY] User asks: '{user_query}'")
    
    # Step A: Get unstructured semantic matches from Vector DB
    doc_matches, metadata_matches = vector_search(user_query, top_k=2)
    
    # Step B: Extract potential category context for Graph DB traversal
    # (For a smart agent, we can extract keywords; here we use a flexible keyword match)
    inferred_category = "Electronics" if "PlayStation" in user_query or "console" in user_query else "Apparel"
    
    graph_matches = graph_search(inferred_category)
    
    # Step C: Synthesize combined context
    print("\n--- [GraphRAG Retrieval Results] ---")
    print("1. Vector Search Context (Semantic & Descriptive):")
    for doc in doc_matches:
        print(f"   - {doc[:120]}...")
        
    print("\n2. Graph Database Context (Structured Relationships):")
    for item in graph_matches:
        print(f"   - Product: {item['product']} | Price: ${item['price']} | Subcategory: {item['subcategory']}")
        
    return doc_matches, graph_matches

# --- Test the Hybrid GraphRAG Pipeline ---
if __name__ == "__main__":
    test_query = "Can you tell me about gaming consoles like PlayStation?"
    hybrid_rag_retrieve(test_query)