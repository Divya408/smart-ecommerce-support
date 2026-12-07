from neo4j import GraphDatabase

# Memgraph local URI and default authentication
URI = "bolt://localhost:7687"
AUTH = ("", "")  # Default Memgraph has no authentication unless configured

def test_connection():
    try:
        with GraphDatabase.driver(URI, auth=AUTH) as driver:
            # Verify connectivity
            driver.verify_connectivity()
            print("✅ Successfully connected to Memgraph!")
            
            # Run a quick test query to count nodes
            records, summary, keys = driver.execute_query("MATCH (n) RETURN count(n) AS node_count;")
            for record in records:
                print(f"📊 Total nodes in Memgraph: {record['node_count']}")
                
    except Exception as e:
        print(f"❌ Connection failed: {e}")

if __name__ == "__main__":
    test_connection()
    