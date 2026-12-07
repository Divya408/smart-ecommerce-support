"""
main.py
-------
FastAPI backend for the Smart E-Commerce Support assistant.

Request flow (the judge no longer blocks the answer):

    1. POST /support/query
         retrieve products -> generate the answer -> return it immediately
         together with an eval_id. The LLM-as-a-Judge is queued to run
         in the background after the response has been sent.
    2. GET /support/evaluation/{eval_id}
         the frontend polls this until status is "done", then shows the
         groundedness / relevance scores.

Both endpoints are plain `def` functions, so FastAPI runs them in a thread
pool and the server stays responsive while the model is generating.

Translation: TinyLlama is a small, mostly-English model, so it can't
reliably WRITE a good Tamil/Hindi answer itself. Instead, it always writes
the answer in English, and if the request asks for another language, that
English text is machine-translated afterwards using deep-translator (a
lightweight wrapper around Google's free web translate endpoint -- no
extra ML model, no extra memory, but it does need internet access at
request time). The judge always scores the original English answer
against the English context, since that's what the model actually
reasoned over.
"""

import uuid
from typing import Optional

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from rag_engine import GraphRAGEngine

try:
    from deep_translator import GoogleTranslator
except ImportError:
    GoogleTranslator = None  # translation becomes a no-op if the package isn't installed


def translate_answer(text: str, target_lang: str) -> str:
    """
    Translates English text into target_lang (e.g. "ta" for Tamil).
    Falls back to the original English text if translation is unavailable
    or fails, so a network hiccup never breaks the whole reply.
    """
    if not target_lang or target_lang == "en" or GoogleTranslator is None:
        return text
    try:
        return GoogleTranslator(source="en", target=target_lang).translate(text)
    except Exception as e:
        print(f"[translation] Falling back to English, translation failed: {e}")
        return text

app = FastAPI(
    title="High Precision Smart Customer Support API",
    version="0.2.0",
    description="GraphRAG backend for e-commerce apps (Flipkart style widget)",
)

# Lets the embeddable widget (served from another origin) call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

rag_engine = GraphRAGEngine()

# Judge results keyed by eval_id. Kept in memory only, which is enough for a
# demo; the oldest entries are dropped so it cannot grow without limit.
EVALUATIONS = {}
MAX_STORED_EVALUATIONS = 200


class QueryRequest(BaseModel):
    query: str
    product_name: Optional[str] = None
    lang: Optional[str] = "en"  # e.g. "en", "ta" (Tamil), "hi" (Hindi)


class QueryResponse(BaseModel):
    response: str
    eval_id: str
    evaluation_status: str = "pending"


class EvaluationResponse(BaseModel):
    status: str  # "pending", "done" or "error"
    groundedness_score: Optional[float] = None
    relevance_score: Optional[float] = None
    hallucination_rate: Optional[str] = None


def run_judge(eval_id: str, query: str, context: str, answer: str):
    """Runs after the answer has been sent to the user."""
    try:
        scores = rag_engine.evaluate_with_rubric(query, context, answer)
        EVALUATIONS[eval_id] = {"status": "done", **scores}
    except Exception as e:
        EVALUATIONS[eval_id] = {"status": "error", "hallucination_rate": f"Judge error: {e}"}


@app.post("/support/query", response_model=QueryResponse)
def handle_customer_support(request: QueryRequest, background_tasks: BackgroundTasks):
    try:
        # 1 + 2. Retrieve from the knowledge graph and build the answer.
        #    The product list, prices, discounts and "not found" replies are
        #    built by code from the retrieved data; TinyLlama only writes a
        #    short intro sentence. Always English -- TinyLlama isn't
        #    reliable in other languages, so translation happens at the end.
        if request.product_name:
            context = str(rag_engine.query_knowledge_graph(request.product_name))
            ai_response = rag_engine.generate_response(query=request.query, context=context)
        else:
            result = rag_engine.answer_query(request.query)
            context = result["context"]
            ai_response = result["answer"]

        # 3. Queue the judge on the ORIGINAL English answer/context, and
        #    return straight away.
        eval_id = uuid.uuid4().hex
        EVALUATIONS[eval_id] = {"status": "pending"}
        while len(EVALUATIONS) > MAX_STORED_EVALUATIONS:
            EVALUATIONS.pop(next(iter(EVALUATIONS)))
        background_tasks.add_task(run_judge, eval_id, request.query, context, ai_response)

        # 4. Translate what's shown to the user, if a non-English language
        #    was requested. This happens AFTER judging, on a copy, so the
        #    scores always reflect the model's real English reasoning.
        display_response = translate_answer(ai_response, request.lang)

        return QueryResponse(response=display_response, eval_id=eval_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/products")
def list_products(limit: int = 300):
    """
    Serves the real product catalog from Memgraph, so the storefront page
    and the chatbot are always looking at the same data.
    """
    try:
        return rag_engine.get_all_products(limit=limit)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/support/evaluation/{eval_id}", response_model=EvaluationResponse)
def get_evaluation(eval_id: str):
    result = EVALUATIONS.get(eval_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Unknown evaluation id")
    return EvaluationResponse(
        status=result["status"],
        groundedness_score=result.get("groundedness_score"),
        relevance_score=result.get("relevance_score"),
        hallucination_rate=result.get("hallucination_rate"),
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8001, reload=False)