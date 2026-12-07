import pandas as pd
import os
import chromadb
from sentence_transformers import SentenceTransformer

print("--- Initializing Vector Database (Week 4) ---")

# 1. Load preprocessed data
data_folder = 'archive'
products_df = pd.read_csv(os.path.join(data_folder, 'products.csv'))

# Safely fill missing values only for text/object columns
for col in products_df.select_dtypes(include=['object']).columns:
    products_df[col] = products_df[col].fillna("")

# Create a combined text field for each product using the correct column name 'product_description'
products_df['search_text'] = (
    "Product Name: " + products_df['product_name'] + " | " +
    "Category: " + products_df['category'] + " | " +
    "Subcategory: " + products_df['subcategory'] + " | " +
    "Description: " + products_df['product_description']
)

# 2. Initialize ChromaDB client (local storage)
chroma_client = chromadb.PersistentClient(path="./chroma_db")

# Create or get a collection for product support
collection = chroma_client.get_or_create_collection(name="ecommerce_products")

# 3. Load an efficient embedding model from HuggingFace
print("Loading embedding model...")
model = SentenceTransformer('all-MiniLM-L6-v2')

# Prepare documents, IDs, and metadata from the dataset (subset of 200 for quick testing)
subset_df = products_df.head(200) 

documents = subset_df['search_text'].tolist()
ids = subset_df['product_id'].tolist()
metadatas = subset_df[['product_name', 'category', 'price']].to_dict(orient='records')

# 4. Generate embeddings and add to ChromaDB collection
print("Generating embeddings and storing in Vector DB...")
embeddings = model.encode(documents).tolist()

collection.upsert(
    ids=ids,
    documents=documents,
    embeddings=embeddings,
    metadatas=metadatas
)

print(f"\n[SUCCESS] Successfully stored {len(ids)} products into the Vector Database!")

# 5. Test a sample semantic search query
query = "I am looking for a PlayStation gaming console"
query_embedding = model.encode([query]).tolist()

results = collection.query(
    query_embeddings=query_embedding,
    n_results=2
)

print(f"\n--- Test Query: '{query}' ---")
for i, result in enumerate(results['documents'][0]):
    print(f"Match {i+1}: {result[:150]}...")