# Smart E-Commerce Support Assistant (GraphRAG)

A customer-support chatbot for an online store. A shopper types or speaks a question
("i need earphones", "any discounts?", "can i return this?") and the assistant replies with real
products from the catalog, with prices, discounts and ratings. Every answer is scored by an
"LLM-as-a-Judge". It comes with a demo storefront (**ShopSmart**) that has the chat widget embedded.

This file is the handoff: what exists, why it was built this way, how to run it, and what is left.

## What works today

- **Catalog:** about 1,000+ real products from the Kaggle *Amazon Sales Dataset* (real names, photo links, prices, original prices, discounts, ratings), loaded into a Memgraph knowledge graph.
- **Chat answers:** product recommendations with price, real discount and rating; honest "I couldn't find that" for things not in the catalog; "any discounts?" shows the best deals; return/cancel/tracking questions get a fixed help text (the bot never pretends to know an order).
- **LLM-as-a-Judge:** each answer is scored 1-5 for groundedness and relevance, plus a hallucination rate. It runs in the background, so the answer appears first and the scores fill in a few seconds later.
- **Storefront (`demo.html`):** loads the catalog from the backend, with search, category chips, sorting, cart drawer, checkout, order history, and Cancel / Return buttons on orders.
- **Chat widget (`widget.js`):** floating chat bubble, voice input (microphone) and spoken replies, and a language dropdown (English / Tamil / Hindi).
- **Tests:** `test_evaluation.py` runs real questions against the live backend and checks the answers, including regression checks for bugs found during development.

## Architecture

```
 demo.html + widget.js  ─┐                                   ┌─> Memgraph (knowledge graph)
 (store + chat widget)   ├─> FastAPI backend (main.py) ──────┤     Product -> Subcategory -> Category
 app.py (Streamlit UI)  ─┘        │                          │     User -[:PURCHASED]-> Product
                                  │                          └─> TinyLlama (one short intro sentence,
                                  v                                and the judge)
                          rag_engine.py
```

**What happens on one question** (`POST /support/query`):

1. `rag_engine.answer_query()` checks the question type: returns/cancel/tracking, deals, or a product search.
2. For a product search it pulls keywords out of the question (removing filler words, adding aliases such as mobile -> smartphone), and searches Memgraph with a **whole-word regex** (so "ram" does not match "Panoramic").
3. The reply is **built by code** from the retrieved rows: names, prices, real discounts, ratings, and a short reason for each product. TinyLlama writes only one friendly intro sentence, and if that sentence is bad or the model can't load, a fixed default is used.
4. If another language was requested, the English reply is translated (`deep-translator`).
5. The reply is returned at once with an `eval_id`. The judge then runs in the background; the frontend polls `GET /support/evaluation/{eval_id}` until the scores are ready.

**API**

| Endpoint | Purpose |
|---|---|
| `POST /support/query` | body `{query, lang?}` -> `{response, eval_id}` |
| `GET /support/evaluation/{eval_id}` | `{status, groundedness_score, relevance_score, hallucination_rate}` |
| `GET /products?limit=300` | catalog rows incl. `image_url`, `old_price`, `discount_pct`, `rating` |

## Technologies and why

| Technology | Used for | Why |
|---|---|---|
| Python 3.12 | everything backend | |
| FastAPI + Uvicorn | REST API (`main.py`) | fast, simple, background tasks |
| Memgraph (Docker) + `neo4j` driver | knowledge graph, Cypher queries | graph relations (product -> category, user -> purchase); Memgraph speaks the Bolt protocol |
| TinyLlama-1.1B-Chat (`transformers`, PyTorch) | intro sentence + judge | small enough to run on a laptop CPU with no GPU or API cost |
| ChromaDB + `sentence-transformers` (all-MiniLM-L6-v2) | vector index (`vector_db.py`) | semantic search. **Built but not yet used by the live chat, see "Next steps"** |
| Cross-encoder (ms-marco-MiniLM-L-6-v2) | reranker | **loaded but not yet used by the live chat** |
| `deep-translator` | English -> Tamil / Hindi | TinyLlama can't write other languages reliably, so we translate its English reply |
| Web Speech API (browser) | voice input and spoken replies | no install, works in Chrome and Edge |
| Streamlit | test UI (`app.py`) | quick testing |
| Plain HTML / CSS / JS | storefront and chat widget | embeddable in any site |
| pandas / numpy | dataset preparation | |
| Kaggle *Amazon Sales Dataset* | product catalog | the first dataset had no images |

## Files

**Active**

| File | Role |
|---|---|
| `main.py` | FastAPI app: endpoints, background judge, translation |
| `rag_engine.py` | retrieval, answer building, deals/returns logic, judge scoring |
| `llm_shared.py` | loads TinyLlama once, lazily (only on first use) |
| `llm_generator.py` | the one-sentence intro |
| `llm_judge.py` | the judge prompt (prints `[judge raw output]` to the terminal) |
| `prepare_dataset.py` | converts `archive/amazon.csv` into `archive/products.csv` |
| `knowledge_graph.py` | loads products into Memgraph |
| `load_users_and_orders.py` | loads users and purchases into Memgraph |
| `demo.html`, `widget.js` | storefront and chat widget |
| `app.py` | Streamlit test UI |
| `test_evaluation.py` | live tests against the running backend |

**Older / not used by the live app** (early weekly scripts, safe to delete or move): `backend_api.py` (mock API), `graph_rag.py`, `preprocess.py`, `reranker.py`, `ui_app.py`, `test_memgraph.py`. `vector_db.py` builds the ChromaDB index but nothing queries it yet.

## Setup (Windows)

1. Install Python 3.12, Docker Desktop and Git. About 8 GB of RAM is recommended; TinyLlama failed to load on a loaded machine before it was made lazy and `bfloat16`.
2. Install the packages:
   ```
   pip install -r requirements.txt
   ```
   If `chroma-hnswlib` fails to build on Windows, use conda: `conda install -c conda-forge chroma-hnswlib`, then `pip install -r requirements.txt`.
3. Start Memgraph:
   ```
   docker run -it -p 7687:7687 -p 7444:7444 -p 3000:3000 memgraph/memgraph-platform
   ```
   Memgraph Lab (graph browser) is then at http://localhost:3000.
4. The data is in the repo: `archive/users.csv`, `archive/purchases.csv` and `archive/amazon.csv` (the Kaggle
   *Amazon Sales Dataset*). If `amazon.csv` is ever missing, download it from
   https://www.kaggle.com/datasets/karkavelrajaj/amazon-sales-dataset and save it as `archive/amazon.csv`
   (directly inside `archive`, not in a sub-folder). Keep this repository private: the dataset has its own
   licence, so check it on the Kaggle page before making the repo public.
5. Build everything, in this order:
   ```
   python prepare_dataset.py        # amazon.csv -> products.csv (also re-points purchases.csv at the new products)
   python knowledge_graph.py        # products -> Memgraph
   python load_users_and_orders.py  # users + purchases -> Memgraph
   python main.py                   # backend on http://127.0.0.1:8001
   ```
6. Open `demo.html` with VS Code *Live Server* ("Go Live"). `widget.js` must sit next to it. Optional Streamlit UI: `python -m streamlit run app.py`.
7. Check it: with the backend running, `python test_evaluation.py`.

Ports: backend 8001, Streamlit 8501, Live Server 5500, Memgraph 7687, Memgraph Lab 3000.

## Design decisions (worth knowing)

- **Answers are built by code, not written by the LLM.** TinyLlama (1.1B parameters) made up products, ignored the data and sold things that don't exist, whatever the prompt said. So the facts come from the database and the LLM only writes one sentence.
- **The model loads lazily and once.** It used to load at import (and twice, once for generation and once for judging), which crashed on low memory and took the whole server down with it. Now the server starts instantly and `/products` works even if the model can't load.
- **The judge runs in the background** so the user doesn't wait for two model runs.
- **Whole-word search.** Plain `CONTAINS` matched "can" inside "Scandinavian" and "ram" inside "Panoramic". `\b...\b` fixes that, with an optional plural suffix.
- **The judge scores the English reply against the English data**, even when the user sees a translation.

## Known limitations

- TinyLlama is a weak judge. Scores can be harsh or stuck near 3.0 when its output can't be parsed; check `[judge raw output]` in the backend terminal.
- Tamil and Hindi translation needs internet and has not been verified end to end. The Streamlit UI has no language selector.
- The dataset's photo links are from a January 2023 scrape; some no longer load, and those cards show an emoji instead.
- The catalog is mostly electronics, computer accessories and home and kitchen. No clothes or shoes.
- The store page shows only the 300 most-reviewed products, and its search box filters just those.
- Cart, orders, cancel and return exist only in the browser (localStorage). The backend and the chatbot can't see them.
- The bot can't look up a specific user's orders yet, even though users and purchases are in the graph.
- The reranker loads twice at startup because `uvicorn.run("main:app")` re-imports the module.

## Next steps (suggested order)

1. **Make it real GraphRAG.** Wire the ChromaDB vector search and the cross-encoder reranker into `answer_query` and merge their results with the graph results. Today only graph retrieval is live. Rebuild the index with `python vector_db.py` after loading the new data.
2. **Use purchase history.** Add "who is asking" (a user id), a `get_user_purchase_history` query on the `User -[:PURCHASED]-> Product` data, and answer order/return questions from it. Sync orders, cancel and return from the store to the backend.
3. **Better judge.** A larger model or an API model, and stricter output parsing.
4. **Translation:** test Tamil and Hindi end to end, add the Streamlit language selector, or move to an offline translation model.
5. **Store:** pagination or server-side search, and cache product images.
6. **Housekeeping:** remove the older files, move code into folders (`backend/`, `frontend/`, `scripts/`), pin dependency versions, add a `docker-compose.yml` for Memgraph, and expand the tests.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Errno 10048 ... bind ... 8001` | an old backend is still running: `taskkill /IM python.exe /F`, then start again |
| `MemoryError` / "paging file too small" while loading the model | close other apps; make sure you have the latest `llm_shared.py` (lazy, `bfloat16`) |
| Store shows "Failed to fetch" | the backend isn't running at http://127.0.0.1:8001 |
| `streamlit` not recognized | use `python -m streamlit run app.py` |
| `prepare_dataset.py` says it can't find `amazon.csv` | the file must be at `archive/amazon.csv`, not in a sub-folder |
| A `.py` file contains HTML/CSS and fails with `SyntaxError` | the wrong text was pasted into it; check line 1 before running |
| pandas `select_dtypes` / `Pandas4Warning` messages | harmless warnings; ignore |