import numpy as np

import google.genai as genai
from google.genai import types

try:
    from .dream import Dream
except ImportError:
    from dream import Dream


gemini_cl = None


def get_gemini_client():
    global gemini_cl
    if gemini_cl is None:
        gemini_cl = genai.Client(api_key="AIzaSyB5PizbavKkpBiIc-mpczvmKkKV2PgbFcg")
        return gemini_cl
    else:
        return gemini_cl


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