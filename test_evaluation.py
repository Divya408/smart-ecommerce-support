"""
test_evaluation.py
-------------------
Automated test suite for the live backend. Unlike the earlier mock version
of this file, these tests hit the REAL running API (main.py must already
be up at http://127.0.0.1:8001) and check real responses -- including
regression checks for bugs found and fixed during development, so a future
change can't silently reintroduce them.

Run (with main.py already running in another terminal):
    python test_evaluation.py
"""

import os
import time
import requests

BASE_URL = os.environ.get("TEST_BACKEND_URL", "http://127.0.0.1:8001")


def ask(query, lang="en", timeout=180):
    r = requests.post(f"{BASE_URL}/support/query", json={"query": query, "lang": lang}, timeout=timeout)
    r.raise_for_status()
    return r.json()


def wait_for_evaluation(eval_id, timeout=180):
    waited = 0
    while waited < timeout:
        r = requests.get(f"{BASE_URL}/support/evaluation/{eval_id}", timeout=10)
        data = r.json()
        if data["status"] in ("done", "error"):
            return data
        time.sleep(2)
        waited += 2
    return {"status": "timeout"}


def contains_any(text, words):
    low = text.lower()
    return any(w.lower() in low for w in words)


# ---------------------------------------------------------------------------
# Test cases. "expect_any" = at least one of these should appear in the
# answer. "expect_none" = none of these should appear -- used for the
# regression checks, where their presence means an old bug came back.
# ---------------------------------------------------------------------------
TEST_CASES = [
    {
        "name": "Basic category retrieval (Footwear)",
        "query": "i need to buy a shoe",
        "expect_any": ["footwear", "shoe", "running"],
    },
    {
        "name": "Synonym mapping (mobile -> smartphone)",
        "query": "i want to buy a mobile",
        "expect_any": ["smartphone", "phone"],
    },
    {
        "name": "Regression: 'ram' no longer matches inside 'Panoramic'",
        "query": "i need a mobile with 8gb ram",
        "expect_none": ["puzzle"],
    },
    {
        "name": "Regression: 'can' no longer matches inside 'Scandinavian'",
        "query": "i bought a shoe yesterday can i return it",
        "expect_none": ["scandinavian", "kitchenaid"],
    },
    {
        "name": "No-match query doesn't invent a product",
        "query": "do you sell alien spaceship parts",
        "expect_any": ["couldn't find", "no matching", "not find", "cannot find", "can't find", "sorry"],
        "expect_none": ["sure, we do", "we carry"],
    },
    {
        "name": "Return question gets the returns help, not an invented order",
        "query": "i bought a shoe yesterday can i return it",
        "expect_any": ["my orders", "return item", "cancel order"],
        "expect_none": ["you bought", "your purchase"],
    },
    {
        "name": "'any discounts?' shows the best deals",
        "query": "any discounts?",
        "expect_any": ["best deals", "% off"],
    },
    {
        "name": "Product answers show a price and a discount",
        "query": "i need to buy a shoe",
        "expect_any": ["% off"],
        "expect_none": ["visit another", "other retailer"],
    },
]


def run_text_tests():
    print(f"{'Test':<58}{'Result'}")
    print("-" * 72)
    passed = failed = 0

    for case in TEST_CASES:
        try:
            data = ask(case["query"], lang=case.get("lang", "en"))
            text = data["response"]

            ok = True
            if "expect_any" in case and not contains_any(text, case["expect_any"]):
                ok = False
            if "expect_none" in case and contains_any(text, case["expect_none"]):
                ok = False

            print(f"{case['name']:<58}{'PASS' if ok else 'FAIL'}")
            if ok:
                passed += 1
            else:
                failed += 1
                print(f"    query:    {case['query']!r}")
                print(f"    response: {text[:220]!r}")
        except Exception as e:
            failed += 1
            print(f"{case['name']:<58}ERROR ({e})")

    print("-" * 72)
    print(f"Passed: {passed}  Failed: {failed}  Total: {len(TEST_CASES)}\n")
    return failed == 0


def check_products_endpoint():
    print("--- /products endpoint ---")
    r = requests.get(f"{BASE_URL}/products?limit=5", timeout=30)
    r.raise_for_status()
    products = r.json()
    assert isinstance(products, list) and len(products) > 0, "No products returned"
    for p in products[:3]:
        assert "id" in p and "name" in p and "price" in p, f"Missing fields in {p}"
    print(f"OK - received {len(products)} products. Example: {products[0]['name']}\n")


def check_evaluation_flow():
    print("--- LLM-as-a-Judge evaluation flow ---")
    data = ask("i need to buy a laptop")
    eval_id = data.get("eval_id")
    assert eval_id, "No eval_id returned from /support/query"

    result = wait_for_evaluation(eval_id)
    status = result.get("status")
    print(f"Evaluation status: {status}")

    if status == "done":
        g = result.get("groundedness_score")
        r_ = result.get("relevance_score")
        assert g is not None and 0 <= g <= 5, f"groundedness_score out of range: {g}"
        assert r_ is not None and 0 <= r_ <= 5, f"relevance_score out of range: {r_}"
        print(f"Groundedness: {g}/5.0   Relevance: {r_}/5.0   Hallucination: {result.get('hallucination_rate')}")
        print("(If this is 3.0/3.0 on every run, check the '[judge raw output]' line")
        print(" printed in the main.py terminal -- that's the parser falling back")
        print(" to its default because it couldn't find real numbers to read.)\n")
    else:
        print("Evaluation did not finish in time, or errored -- check the main.py")
        print("terminal for the '[judge raw output]' line to see why.\n")


if __name__ == "__main__":
    print("=== Smart E-Commerce Support: Automated Test Suite ===")
    print(f"Target backend: {BASE_URL}")
    print("(main.py must already be running, with knowledge_graph.py already applied)\n")

    text_ok = run_text_tests()
    check_products_endpoint()
    check_evaluation_flow()

    print("=== Done ===")