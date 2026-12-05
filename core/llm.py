import time
from google import genai
from google.genai import types
from core.config import *

client = genai.Client(api_key=GEMINI_API_KEY)

def generate(prompt, model=None, json_mode=False, temperature=0.2):
    models = [model or MAIN_MODEL] + FALLBACK_MODELS
    cfg = types.GenerateContentConfig(
        temperature=temperature,
        response_mime_type="application/json" if json_mode else None,
    )
    last_err = None
    for m in models:
        for attempt in range(3):
            try:
                r = client.models.generate_content(model=m, contents=prompt, config=cfg)
                return r.text
            except Exception as e:
                last_err = e
                time.sleep(2 ** attempt)
    raise last_err

def embed(text, task="RETRIEVAL_DOCUMENT"):
    r = client.models.embed_content(
        model=EMBED_MODEL,
        contents=text,
        config=types.EmbedContentConfig(
            task_type=task, output_dimensionality=EMBED_DIM
        ),
    )
    return r.embeddings[0].values