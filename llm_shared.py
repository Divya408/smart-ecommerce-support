"""
llm_shared.py
-------------
Loads TinyLlama LAZILY (only on first actual use) and only ONCE, shared by
both generation and judging.

Why lazy: previously the model loaded the moment this module was imported,
which happens as soon as main.py starts. If loading crashed (out of memory),
the ENTIRE FastAPI app failed to start -- including routes like /products
that have nothing to do with the LLM. Loading on first use means the server
comes up immediately, and only a chat request that actually needs the model
can hit a loading error, without silently taking every other route down
with it.

Why bfloat16 instead of float32: it roughly halves the memory TinyLlama
needs, which matters on machines without much RAM to spare.
"""

import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline, GenerationConfig

MODEL_ID = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"

_tokenizer = None
_model = None
_generator_pipeline = None
_judge_pipeline = None


def _ensure_model_loaded():
    global _tokenizer, _model
    if _model is not None:
        return
    print("--- Loading shared TinyLlama model (used for BOTH generation and judging) ---")
    _tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    # bfloat16 instead of float32 roughly halves memory use. No device_map="auto"
    # -- for a 1.1B model, plain CPU placement avoids accelerate trying to
    # offload layers to disk when RAM is tight.
    _model = AutoModelForCausalLM.from_pretrained(MODEL_ID, dtype=torch.bfloat16)
    _model.to("cpu")
    print("--- Shared model loaded onto CPU (bfloat16). ---")


def get_generator_pipeline():
    """Returns the generation pipeline, loading the model on first call."""
    global _generator_pipeline
    _ensure_model_loaded()
    if _generator_pipeline is None:
        _generator_pipeline = pipeline(
            "text-generation",
            model=_model,
            tokenizer=_tokenizer,
            device=-1,
            # 120 was too tight once answers started recommending multiple
            # products with discounts -- it was cutting off mid-sentence.
            # 200 is a middle ground between that and the original 256.
            max_new_tokens=200,
            temperature=0.3,
            do_sample=True,
        )
    return _generator_pipeline


def get_judge_pipeline():
    """Returns the judge pipeline, loading the model on first call."""
    global _judge_pipeline
    _ensure_model_loaded()
    if _judge_pipeline is None:
        gen_config = GenerationConfig(
            max_new_tokens=80,
            temperature=0.1,
            do_sample=False,
            pad_token_id=_tokenizer.eos_token_id,
        )
        _judge_pipeline = pipeline(
            "text-generation",
            model=_model,
            tokenizer=_tokenizer,
            device=-1,
            generation_config=gen_config,
        )
    return _judge_pipeline