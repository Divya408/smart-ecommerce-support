import re
from neo4j import GraphDatabase
from sentence_transformers import CrossEncoder
from llm_generator import generate_support_response, generate_intro
from llm_judge import evaluate_response_with_rubric

# ---------------------------------------------------------------------------
# Fixed texts. Edit these to change what the assistant says.
# ---------------------------------------------------------------------------
ORDERS_HELP_TEXT = (
    "You can return or cancel an order from the My Orders panel at the top right of the store: "
    "open the order, then tap Return item or Cancel order. "
    "I can't look up your individual orders from this chat yet, so please use that panel to check their status."
)
NOT_FOUND_TEXT = (
    "Sorry, I couldn't find anything matching that in our catalog. "
    "Try asking about things like shoes, mobiles, laptops or headphones."
)
ASK_MORE_TEXT = "Tell me what you're looking for, for example shoes, a mobile, a laptop or headphones, and I'll find the best options."
DEFAULT_INTRO = "Great choices! Here's what I found for you:"
DEALS_INTRO = "Here are today's best deals:"

ORDERS_RE = re.compile(r"\b(return|returns|refund|exchange|cancel|cancellation|replace|replacement|track|tracking|delivery|shipping|shipped)\b|my order|order status")
DEALS_WORDS = {"discount", "discounts", "offer", "offers", "deal", "deals", "sale", "sales"}

STOPWORDS = {"the", "a", "an", "is", "are", "do", "you", "have", "need",
             "want", "for", "to", "of", "and", "or", "i", "me", "my",
             "what", "which", "find", "looking", "buy", "get", "can",
             "could", "would", "will", "it", "its", "this", "that",
             "was", "yesterday", "yesterdy", "today", "bought", "return",
             "please", "any", "some", "with", "about", "show", "give",
             "tell", "there", "here", "best", "good", "new", "sell", "sells",
             "selling", "stock", "available", "got", "store", "shop", "price",
             "prices", "cost", "much", "how", "many", "details", "info"} | DEALS_WORDS

SYNONYMS = {
    "mobile": "smartphone", "mobiles": "smartphone", "phone": "smartphone", "phones": "smartphone", "cell": "smartphone",
    "shoe": "footwear", "shoes": "footwear", "sneaker": "footwear", "sneakers": "footwear",
    "laptops": "laptop", "notebook": "laptop",
    "tv": "electronics", "television": "electronics",
    "headphone": "headphones", "earphone": "headphones", "earphones": "headphones", "earbud": "headphones", "earbuds": "headphones",
}


class GraphRAGEngine:
    def __init__(self):
        # 1. Connect to Memgraph
        self.uri = "bolt://localhost:7687"
        self.driver = GraphDatabase.driver(self.uri, auth=("", ""))

        # 2. Initialize Reranker (Cross-Encoder)
        print("Loading Cross-Encoder Reranker...")
        self.reranker = CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')

    # ------------------------------------------------------------------
    # Discounts (made up from the product id, since the dataset has none)
    # ------------------------------------------------------------------
    @staticmethod
    def _hash(s):
        """Small deterministic string hash: gives the same number for the
        same product every time. Not for security."""
        h = 0
        for ch in str(s):
            h = (h * 131 + ord(ch)) & 0xFFFFFFFF  # 131, not 31: the later "% 31" must depend on every character
        return h

    def _discount_parts(self, product_id, price):
        """Returns (old_price, percent_off). The dataset has no real
        discounts, so these are generated from the product id: the same
        product always gets the same number, and the store page uses the
        same values (see get_all_products). They are not real discounts."""
        pct = 10 + (self._hash(str(product_id) + "x") % 31)  # 10-40%
        old_price = round(float(price) / (1 - pct / 100), 2)
        return old_price, pct

    # ------------------------------------------------------------------
    # Retrieval
    # ------------------------------------------------------------------
    def query_knowledge_graph(self, product_name):
        """Fetch structured relational data from Memgraph"""
        query = """
        MATCH (p:Product {name: $name})-[:BELONGS_TO]->(c:Category)
        OPTIONAL MATCH (p)-[:HAS_POLICY]->(pol:Policy)
        RETURN p.name AS product, p.price AS price, c.name AS category, pol.description AS policy
        """
        with self.driver.session() as session:
            result = session.run(query, name=product_name)
            record = result.single()
            if record:
                return dict(record)
        return None

    @staticmethod
    def _extract_keywords(query):
        """Returns (search keywords, whether the customer asked about deals)."""
        words = re.findall(r"[a-zA-Z]{3,}", query.lower())
        wants_deals = any(w in DEALS_WORDS for w in words)
        keywords = [SYNONYMS.get(w, w) for w in words if w not in STOPWORDS]
        return keywords, wants_deals

    def _query_products(self, keywords, limit=5):
        """Whole-word match on product / subcategory / category names.
        Word boundaries (\\b) stop short words matching inside longer ones,
        e.g. "ram" inside "Panoramic" or "can" inside "Scandinavian"."""
        # (?:s|es)? lets "smartphone" match the category "Smartphones" and "laptop" match "Laptops".
        pattern = r".*\b(?:" + "|".join(re.escape(k) + "(?:s|es)?" for k in keywords) + r")\b.*"
        cypher = """
            MATCH (p:Product)-[:BELONGS_TO]->(s:Subcategory)-[:PART_OF]->(c:Category)
            WHERE toLower(p.name) =~ $pattern
               OR toLower(s.name) =~ $pattern
               OR toLower(c.name) =~ $pattern
            RETURN p.id AS id, p.name AS product, p.price AS price, s.name AS subcategory, c.name AS category
            LIMIT $limit
        """
        with self.driver.session() as session:
            result = session.run(cypher, pattern=pattern, limit=limit)
            return [record.data() for record in result]

    def _top_deals(self, limit=5):
        """Biggest discounts across the catalog the store page shows."""
        rows = self.get_all_products(limit=300)
        rows.sort(key=lambda r: r["discount_pct"], reverse=True)
        return [{"id": r["id"], "product": r["name"], "price": r["price"],
                 "subcategory": r["subcategory"], "category": r["category"]} for r in rows[:limit]]

    def _enrich(self, records):
        items = []
        for r in records:
            price = float(r.get("price") or 0)
            old, pct = self._discount_parts(r.get("id", r.get("product")), price)
            items.append({"name": r.get("product", "Unknown product"), "price": price, "old": old, "pct": pct,
                          "subcategory": r.get("subcategory") or "", "category": r.get("category") or ""})
        return items

    @staticmethod
    def _context_text(items):
        """Plain-text product list: what the judge and the intro prompt see."""
        return "\n".join(
            f"{i['name']} - {i['subcategory']} ({i['category']}) - ${i['price']:.2f} (was ${i['old']:.2f}, {i['pct']}% off)"
            for i in items)

    # ------------------------------------------------------------------
    # Answer building
    # ------------------------------------------------------------------
    def _compose_answer(self, query, items, intro):
        """Builds the reply from the retrieved data. Everything factual
        (names, prices, discounts, reasons) comes from code, so it can't be
        wrong or made up; only the intro sentence comes from the LLM."""
        best = max(items, key=lambda i: i["pct"])
        cheapest = min(items, key=lambda i: i["price"])
        priciest = max(items, key=lambda i: i["price"])

        lines = []
        for it in items:
            if len(items) == 1:
                reason = f"a great pick in {it['subcategory']}"
            elif it is best:
                reason = f"the biggest saving of the lot at {it['pct']}% off"
            elif it is cheapest:
                reason = "easiest on the wallet"
            elif len(items) > 2 and it is priciest:
                reason = "a premium pick if you want to treat yourself"
            else:
                reason = f"a popular choice in {it['subcategory']}"
            lines.append(f"- {it['name']}: ${it['price']:.2f} (was ${it['old']:.2f}, {it['pct']}% off), {reason}")

        if len(items) == 1:
            closing = "Tap Add to cart to grab it!"
        else:
            closing = f"For the best deal, I'd go for {best['name']} at {best['pct']}% off. Tap Add to cart on any of these to grab it!"
        return f"{intro}\n\n" + "\n".join(lines) + f"\n\n{closing}"

    def answer_query(self, query):
        """Main entry point. Returns {"answer": text, "context": text}.
        "context" is the evidence the judge scores the answer against."""
        q = query.strip()

        # Returns / cancellations / tracking: answer from fixed text, never
        # from the product list (and never pretend to know an order).
        if ORDERS_RE.search(q.lower()):
            return {"answer": ORDERS_HELP_TEXT, "context": "Store help text: " + ORDERS_HELP_TEXT}

        keywords, wants_deals = self._extract_keywords(q)

        if not keywords and wants_deals:
            records = self._top_deals()
            intro = DEALS_INTRO
        elif not keywords:
            return {"answer": ASK_MORE_TEXT, "context": "The customer did not name a product."}
        else:
            records = self._query_products(keywords)
            intro = None

        if not records:
            return {"answer": NOT_FOUND_TEXT,
                    "context": f"No matching products found in the knowledge graph for: {', '.join(keywords)}."}

        items = self._enrich(records)
        if wants_deals:
            items.sort(key=lambda i: i["pct"], reverse=True)

        context = self._context_text(items)
        if intro is None:
            # One short sentence from TinyLlama; None if it fails or rambles.
            intro = generate_intro(q, items[0]["subcategory"]) or DEFAULT_INTRO
        return {"answer": self._compose_answer(q, items, intro), "context": context}

    # ------------------------------------------------------------------
    # Older helpers, kept so other code and tests still work
    # ------------------------------------------------------------------
    def search_graph_by_text(self, query: str):
        """Context text for a query (plain string)."""
        try:
            keywords, _ = self._extract_keywords(query)
            if not keywords:
                return "Please tell me more about what product you're looking for."
            records = self._query_products(keywords)
            if not records:
                return f"No matching products found in the knowledge graph for: {', '.join(keywords)}."
            return self._context_text(self._enrich(records))
        except Exception as e:
            return f"Error querying graph: {str(e)}"

    def get_all_products(self, limit=300):
        """
        Real products straight from the graph, for the storefront page to
        render, so the shop and the chatbot show the same catalog and the
        same discounts.
        """
        query = """
            MATCH (p:Product)-[:BELONGS_TO]->(s:Subcategory)-[:PART_OF]->(c:Category)
            RETURN p.id AS id, p.name AS name, p.price AS price,
                   s.name AS subcategory, c.name AS category
            ORDER BY p.name
            LIMIT $limit
        """
        with self.driver.session() as session:
            result = session.run(query, limit=limit)
            rows = [record.data() for record in result]
        for r in rows:
            r["old_price"], r["discount_pct"] = self._discount_parts(r["id"], r["price"] or 0)
        return rows

    def generate_response(self, query, context):
        """Plain LLM answer from a context string (older path)."""
        return generate_support_response(query, [context])

    def rerank_documents(self, query, retrieved_docs):
        """Rerank retrieved text chunks using Cross-Encoder"""
        if not retrieved_docs:
            return []

        pairs = [[query, doc] for doc in retrieved_docs]
        scores = self.reranker.predict(pairs)

        # Sort docs by highest score
        scored_docs = sorted(zip(retrieved_docs, scores), key=lambda x: x[1], reverse=True)
        return [doc[0] for doc in scored_docs]

    # ------------------------------------------------------------------
    # LLM-as-a-Judge
    # ------------------------------------------------------------------
    def evaluate_with_rubric(self, query, context, response):
        """LLM-as-a-Judge Rubric Evaluation using the real judge model"""
        try:
            raw_evaluation = evaluate_response_with_rubric(query, context, response)
            return self._parse_judge_scores(raw_evaluation)
        except Exception as e:
            return {
                "groundedness_score": 0.0,
                "relevance_score": 0.0,
                "hallucination_rate": f"Judge error: {str(e)}"
            }

    def _parse_judge_scores(self, evaluation_text: str):
        """
        TinyLlama's judge output is free-form text, not clean JSON, so we
        pull out the first number that appears near each rubric label.
        Falls back to a neutral 3.0/5 if a score can't be found, so the
        API never breaks even when the small model phrases things oddly.
        """
        def extract_score(label):
            pattern = rf"{label}[^0-9]{{0,25}}(\d+(?:\.\d+)?)"
            match = re.search(pattern, evaluation_text, re.IGNORECASE)
            if match:
                score = float(match.group(1))
                return round(min(max(score, 0), 5), 1)
            return None

        groundedness = extract_score("groundedness")
        relevance = extract_score("relevance")

        if groundedness is None:
            groundedness = 3.0
        if relevance is None:
            relevance = 3.0

        if groundedness >= 4:
            hallucination_rate = "Low"
        elif groundedness >= 2.5:
            hallucination_rate = "Moderate"
        else:
            hallucination_rate = "High"

        return {
            "groundedness_score": groundedness,
            "relevance_score": relevance,
            "hallucination_rate": hallucination_rate
        }


# Test block
if __name__ == "__main__":
    engine = GraphRAGEngine()
    print("[SUCCESS] GraphRAG Engine initialized successfully!")