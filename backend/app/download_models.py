"""One-time setup for a fresh Docker deployment."""
from huggingface_hub import snapshot_download

from .knowledge import MODEL as EMBEDDER
from .diagnosis import MODEL as LANGUAGE_MODEL

if __name__ == "__main__":
    for name in (EMBEDDER, LANGUAGE_MODEL):
        snapshot_download(name, allow_patterns=[
            "*.json", "model.safetensors", "*.txt", "tokenizer.model"
        ])
        print("Ready:", name)
