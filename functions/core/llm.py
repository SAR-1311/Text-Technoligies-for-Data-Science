import os

import numpy as np
import google.genai as genai
from google.genai import types

try:
    from .dream import Dream
except ImportError:
    from dream import Dream


# The singleton Gemini client
gemini_cl = None


def get_gemini_client():

    global gemini_cl

    if gemini_cl is not None:
        return gemini_cl

    # Create the client from the environment API key
    gemini_cl = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

    return gemini_cl


def analyse_dream_text(dream_text: str, title: str = "") -> str:
    text = (dream_text or "").strip()
    if not text:
        raise ValueError("dream_text must not be empty.")

    prompt = f"""You are a dream reflection assistant.
You do NOT provide therapy, diagnosis, or medical advice.

Analyze the following dream.

Return:
1) Emotional tone (1-2 sentences)
2) Key symbols or themes (bullets)
3) Possible real-life triggers (bullets)
4) 3-5 journaling questions
5) One grounding suggestion
6) End with: "Not medical advice."

Dream title: {title}

Dream text: {text}"""

    client = get_gemini_client()
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=prompt,
    )

    analysis_text = (response.text or "").strip()
    if not analysis_text:
        raise RuntimeError("Gemini returned empty response.")

    return analysis_text


def embed_txt(text: str):
    """embed and norm vecs"""
    client = get_gemini_client()
    result = client.models.embed_content(
        model="gemini-embedding-001",
        contents=text,
        config=types.EmbedContentConfig(output_dimensionality=768)
    )
    vec = np.array(result.embeddings[0].values, dtype=np.float32)
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec = vec / norm
    return vec.tolist()



def embed_dreams(dreams: list[Dream], batch_size: int = 50) -> list[list[float]]:

    # Get the gemini client instance
    client = get_gemini_client()

    # Get the texts for the dreams
    texts = [dream.content for dream in dreams]

    # All the embeddings we are to return
    all_embeddings: list[np.array] = []

    # Loop through the texts in a batch
    for i in range(0, len(texts), batch_size):

        # Get the batch text
        batch = texts[i:i + batch_size]

        # Get the embedding for the batch
        result = client.models.embed_content(
            model="gemini-embedding-001",
            contents=batch,
            config=types.EmbedContentConfig(output_dimensionality=768)
        )

        # Extract the embeddings
        for emb in result.embeddings:

            # Get the vector
            vec: np.array = np.array(emb.values, dtype=np.float32)

            # L2 normalize the vector
            norm = np.linalg.norm(vec)

            # If the norm is greater than 0, normalize the vector
            if norm > 0:
                vec = vec / norm

            # Add to the rest of the embeddings
            all_embeddings.append(vec)

    return all_embeddings
