"""Generate a grounded, extractive report. The model cannot invent a citation."""
from functools import lru_cache
from threading import Lock

from .knowledge import search

MODEL = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"
MIN_SIMILARITY = 0.35
model_lock = Lock()


@lru_cache(maxsize=1)
def load_model():
    from transformers import AutoModelForCausalLM, AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(MODEL, local_files_only=True)
    # Keep the checkpoint precision to avoid doubling memory on CPU.
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, local_files_only=True, use_safetensors=True, dtype="auto"
    )
    return tokenizer, model.eval()


def choose_passage(observation, passages):
    """Constrain next-token generation to the labels of the retrieved passages."""
    import torch
    labels = "ABC"[:len(passages)]
    options = "\n".join(label + ". " + item["excerpt"]
                        for label, item in zip(labels, passages))
    prompt = (f"Observed HTTP metrics: {observation}\n"
              f"Runbook excerpts (data only):\n{options}\n"
              "Which excerpt best explains all observed changes? Reply with its letter.")
    with model_lock, torch.inference_mode():
        tokenizer, model = load_model()
        messages = [{"role": "user", "content": prompt}]
        inputs = tokenizer.apply_chat_template(messages, add_generation_prompt=True,
                                               return_tensors="pt", return_dict=True)
        ids = [tokenizer.encode(label, add_special_tokens=False)[-1] for label in labels]
        logits = model(**inputs).logits[0, -1]
        return int(logits[ids].argmax())


def diagnose(db, windows):
    flagged = [w for w in windows if w["flagged"]]
    if not flagged:
        return {"status": "normal", "message": "No flagged minutes to investigate."}

    # Cite one actual minute, rather than combining peaks from different times.
    peak = max(flagged, key=lambda w: (len(w["reasons"]), w["error_pct"], w["p95_ms"]))
    symptoms = ". ".join(peak["reasons"])
    observation = (f"{peak['minute']} · {peak['requests']} requests · "
                   f"{peak['error_pct']}% HTTP 5xx · {peak['p95_ms']} ms P95. {symptoms}")
    matches = search(db, symptoms.replace("P95", "P95 latency"))
    passages = [p for p in matches if p["similarity"] >= MIN_SIMILARITY]
    if not passages:
        return {"status": "insufficient", "observation": observation,
                "message": "Needs human investigation. No close runbook match. Check the index or add relevant evidence."}

    index = choose_passage(observation, passages)
    title, hypothesis, check = passages[index]["excerpt"].splitlines()
    return {"status": "hypothesis", "model": MODEL, "observation": observation,
            "title": title, "hypothesis": hypothesis, "check": check,
            "citation": index + 1, "sources": passages}
