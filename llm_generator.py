import re
from llm_shared import get_generator_pipeline

print("--- LLM Generation Pipeline ready (using shared model, loads on first use) ---")

# If the intro contains any of these, it is thrown away (the model is
# wandering off into things we never want it to say).
BAD_WORDS = ("http", "www", "visit", "retailer", "website", "amazon", "flipkart", "?")


def generate_intro(user_query, category_hint):
    """
    One short, friendly opening sentence for a product recommendation.

    TinyLlama is only trusted with this one sentence: the product names,
    prices and discounts in the reply are built by code from the database.
    Returns None if the model can't load or its sentence looks wrong
    (a question, too short/long, mentions other shops), and the caller
    then uses a fixed default sentence instead.
    """
    prompt = f"""<|system|>
You are a friendly shopping assistant. Write ONE short, upbeat sentence (under 25 words) telling the customer you found some great options for what they asked. Do not ask any questions. Do not list products.
</s>
<|user|>
The customer asked: {user_query}
The products are in the category: {category_hint}
</s>
<|assistant|>
"""
    try:
        pipe = get_generator_pipeline()
        out = pipe(prompt, max_new_tokens=40)[0]["generated_text"]
    except Exception as e:
        print(f"[intro] LLM unavailable, using the default intro: {e}")
        return None

    text = out.split("<|assistant|>")[-1].strip().replace("\n", " ")
    match = re.match(r"(.+?[.!])(\s|$)", text)
    sentence = (match.group(1) if match else text).strip()

    if not (10 <= len(sentence) <= 200) or any(b in sentence.lower() for b in BAD_WORDS):
        print(f"[intro] Rejected the model's sentence, using the default: {sentence!r}")
        return None
    return sentence


def generate_support_response(user_query, reranked_contexts):
    """Free-form LLM answer from a context (older path, kept for tests)."""
    context_str = "\n".join([f"- {doc}" for doc in reranked_contexts[:2]])

    prompt = f"""<|system|>
You are a friendly shopping assistant for this online store. Using ONLY
the product list below, recommend each product by name with its price
and discount, and one short reason it could suit the customer. If the
list says no matching products were found, say so honestly and never
invent a product. Never send the customer to another store.
Product information:
{context_str}
</s>
<|user|>
{user_query}
</s>
<|assistant|>
"""
    print("\nGenerating response...")
    try:
        generator_pipeline = get_generator_pipeline()
    except Exception as e:
        return (
            "Sorry, the assistant is temporarily unavailable due to a "
            f"resource issue on the server ({e}). Please try again shortly."
        )

    output = generator_pipeline(prompt)[0]['generated_text']
    return output.split("<|assistant|>")[-1].strip()


if __name__ == "__main__":
    print(generate_intro("i need to buy a shoe", "Footwear"))