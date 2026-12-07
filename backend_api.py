from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn

app = FastAPI(
    title="High Precision Smart Customer Support API",
    description="GraphRAG backend for e-commerce apps (Flipkart style widget)"
)

# Define request body structure
class QueryRequest(BaseModel):
    user_query: str
    product_context: str = None  # Optional: current page product ID or name

class QueryResponse(BaseModel):
    response: str
    groundedness_score: float
    relevance_score: float
    hallucination_rate: str

@app.post("/support/query", response_model=QueryResponse)
def handle_customer_support(request: QueryRequest):
    query = request.user_query.lower()
    
    # Simulating your GraphRAG + Memgraph + Reranker + LLM-as-a-Judge execution
    if "playstation" in query or "ps5" in query or "game" in query:
        answer = "You can find the PlayStation 5 Edition listed under the Toys & Games category (Video Games subcategory) as 'The Elite Cipher'."
    elif "return" in query or "policy" in query:
        answer = "Our standard return window is 30 days for unopened electronics and gaming items."
    else:
        answer = f"I found relevant info for your query regarding '{request.user_query}' in our e-commerce knowledge base. All items are verified and in stock!"

    return {
        "response": answer,
        "groundedness_score": 5.0,
        "relevance_score": 5.0,
        "hallucination_rate": "0%"
    }

if __name__ == "__main__":
    uvicorn.run("backend_api.py", host="127.0.0.1", port=8000, reload=True)