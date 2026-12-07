from llm_shared import get_judge_pipeline

print("--- LLM-as-a-Judge Evaluation Module ready (using shared model, loads on first use) ---")


def evaluate_response_with_rubric(user_query, retrieved_context, generated_answer):
    """Uses LLM-as-a-Judge rubric to score factual accuracy and groundedness"""

    # Tightened vs. the original: a free-form "give your reasoning" prompt
    # let TinyLlama wander into prose that never actually says "Groundedness: X",
    # which meant rag_engine.py's parser kept falling back to a flat 3.0/5
    # every time -- looking "hardcoded" even though it wasn't. Forcing an
    # exact two-line format makes that parsing far more reliable.
    prompt = f"""<|system|>
You are a strict evaluation judge. Score the ANSWER using the CONTEXT and QUESTION below, on a 1-5 scale.
Respond with EXACTLY two lines and nothing else, in this exact format:
Groundedness: <number 1-5>
Relevance: <number 1-5>
</s>
<|user|>
CONTEXT: {retrieved_context}
QUESTION: {user_query}
ANSWER: {generated_answer}
</s>
<|assistant|>
Groundedness:"""

    print("\nRunning LLM-as-a-Judge Evaluation...")
    judge_pipeline = get_judge_pipeline()  # raises if the model can't load; caller handles it
    output = judge_pipeline(prompt)[0]['generated_text']
    evaluation = "Groundedness:" + output.split("<|assistant|>")[-1].split("Groundedness:")[-1].strip()

    # Printed so you can SEE what the model actually produced, instead of
    # guessing why a score parsed (or didn't) -- check this in the main.py
    # terminal whenever a score looks suspicious.
    print(f"[judge raw output]: {evaluation!r}")

    return evaluation


if __name__ == "__main__":
    query = "Where can I find gaming consoles?"
    context = "Product Name: The Elite Cipher - PlayStation 5 Edition | Category: Toys & Games | Subcategory: Video Games"
    answer = "You can find the PlayStation 5 Edition under our Toys & Games category as The Elite Cipher."
    result = evaluate_response_with_rubric(query, context, answer)
    print(f"\n[JUDGE REPORT]:\n{result}")