import pandas as pd
import os
from neo4j import GraphDatabase

print("--- Initializing Memgraph Knowledge Graph ---")

# 1. Load preprocessed data
data_folder = 'archive'
products_df = pd.read_csv(os.path.join(data_folder, 'products.csv'))

# Handle missing values for string columns safely
for col in products_df.select_dtypes(include=['object']).columns:
    products_df[col] = products_df[col].fillna("")

# 2. Memgraph Local Connection Details
URI = "bolt://localhost:7687"
AUTH = ("", "")  # Local Memgraph container requires no authentication by default

try:
    driver = GraphDatabase.driver(URI, auth=AUTH)
    driver.verify_connectivity()
    print("[SUCCESS] Connected to Memgraph container successfully!")

    with driver.session() as session:
        # Clear any existing data for a clean slate
        session.run("MATCH (n) DETACH DELETE n")
        print("Cleared old graph data. Populating new nodes...")

        # Load the FULL product catalog (not just a subset), so that any
        # purchase record referencing any product can still find a match.
        for _, row in products_df.iterrows():
            session.run("""
                MERGE (c:Category {name: $category})
                MERGE (s:Subcategory {name: $subcategory})
                MERGE (b:Brand {name: $brand})
                MERGE (p:Product {id: $product_id})
                SET p.name = $product_name,
                    p.price = $price
                MERGE (p)-[:BELONGS_TO]->(s)
                MERGE (s)-[:PART_OF]->(c)
                MERGE (p)-[:MANUFACTURED_BY]->(b)
            """,
            category=str(row.get('category', 'General')),
            subcategory=str(row.get('subcategory', 'General')),
            brand=str(row.get('brand', 'Unknown')),
            product_id=str(row.get('product_id', '')),
            product_name=str(row.get('product_name', '')),
            price=float(row.get('price', 0.0)))

        print(f"[SUCCESS] Successfully loaded {len(products_df)} products into Memgraph!")

    driver.close()

except Exception as e:
    print("\n[ERROR] Could not connect to Memgraph:", e)