"""
load_users_and_orders.py
-------------------------
Loads archive/users.csv and archive/purchases.csv into Memgraph as:

    (User {id, age, gender, country, city, signup_date, income_level,
           preferred_category, loyalty_tier})
    -[:PURCHASED {order_id, quantity, unit_price, total_amount, order_date}]->
    (Product {id, ...})   <- must already exist (run knowledge_graph.py first)

Run this AFTER knowledge_graph.py, since it links purchases to Product
nodes that knowledge_graph.py creates. Safe to re-run (uses MERGE
throughout).

Run standalone:
    python load_users_and_orders.py
"""

import os
import pandas as pd
from neo4j import GraphDatabase

print("--- Loading Users and Purchase History into Memgraph ---")

data_folder = 'archive'
users_df = pd.read_csv(os.path.join(data_folder, 'users.csv'))
purchases_df = pd.read_csv(os.path.join(data_folder, 'purchases.csv'))

# Fill missing text fields safely (avoid float NaN errors when passed to Cypher)
for col in users_df.select_dtypes(include=['object']).columns:
    users_df[col] = users_df[col].fillna("")
for col in purchases_df.select_dtypes(include=['object']).columns:
    purchases_df[col] = purchases_df[col].fillna("")

URI = "bolt://localhost:7687"
AUTH = ("", "")

try:
    driver = GraphDatabase.driver(URI, auth=AUTH)
    driver.verify_connectivity()
    print("[SUCCESS] Connected to Memgraph.")

    with driver.session() as session:
        # --- Load Users ---
        print(f"Loading {len(users_df)} users...")
        for _, row in users_df.iterrows():
            session.run("""
                MERGE (u:User {id: $user_id})
                SET u.age = $age,
                    u.gender = $gender,
                    u.country = $country,
                    u.city = $city,
                    u.signup_date = $signup_date,
                    u.income_level = $income_level,
                    u.preferred_category = $preferred_category,
                    u.loyalty_tier = $loyalty_tier
            """,
            user_id=str(row.get('user_id', '')),
            age=int(row['age']) if pd.notna(row.get('age')) else None,
            gender=str(row.get('gender', '')),
            country=str(row.get('country', '')),
            city=str(row.get('city', '')),
            signup_date=str(row.get('signup_date', '')),
            income_level=str(row.get('income_level', '')),
            preferred_category=str(row.get('preferred_category', '')),
            loyalty_tier=str(row.get('loyalty_tier', '')))
        print("[SUCCESS] Users loaded.")

        # --- Load Purchases (link User -> Product) ---
        print(f"Loading {len(purchases_df)} purchases...")
        linked = 0
        skipped = 0
        for _, row in purchases_df.iterrows():
            result = session.run("""
                MATCH (u:User {id: $user_id})
                MATCH (p:Product {id: $product_id})
                MERGE (u)-[r:PURCHASED {order_id: $order_id}]->(p)
                SET r.quantity = $quantity,
                    r.unit_price = $unit_price,
                    r.total_amount = $total_amount,
                    r.order_date = $order_date
                RETURN u, p
            """,
            user_id=str(row.get('user_id', '')),
            product_id=str(row.get('product_id', '')),
            order_id=str(row.get('order_id', '')),
            quantity=int(row['quantity']) if pd.notna(row.get('quantity')) else 1,
            unit_price=float(row['unit_price']) if pd.notna(row.get('unit_price')) else 0.0,
            total_amount=float(row['total_amount']) if pd.notna(row.get('total_amount')) else 0.0,
            order_date=str(row.get('order_date', '')))

            if result.peek() is not None:
                linked += 1
            else:
                skipped += 1

        print(f"[SUCCESS] Purchases linked: {linked}. Skipped (no matching user/product): {skipped}.")

    driver.close()

except Exception as e:
    print("\n[ERROR] Could not load users/purchases:", e)