from firebase_functions import https_fn
from firebase_admin import initialize_app
import google.genai as genai
import uuid
from bm25 import bm25_search_indexed
from db_utils import get_connection
import os

initialize_app()

DISCLAIMER = (
    "Note: This is a reflective interpretation for journaling/entertainment only. "
    "It is not medical or mental-health advice, diagnosis, or treatment."
)

@https_fn.on_call(
    region="europe-west4",
    secrets=["GEMINI_API_KEY", "INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
    memory=512,
    timeout_sec=30,
)
def analyse_dream(req: https_fn.CallableRequest):
    """
    Call with: { "dream_id": "<uuid>" }

    - Fetches dream text from DB
    - Sends it to Gemini
    - Returns analysis
    """
    data = req.data or {}
    dream_id = str(data.get("dream_id", "")).strip()

    if not dream_id:
        return {"error": "dream_id is required."}

    conn = get_connection()
    cur = conn.cursor()

    try:
        # Fetch dream text
        cur.execute(
            "SELECT text FROM dreamscape WHERE dream_id = %s;",
            (dream_id,)
        )
        row = cur.fetchone()

        if row is None:
            return {"error": "Dream not found."}

        text = (row[0] or "").strip()
        if not text:
            return {"error": "Dream text is empty."}

        # Gemini client (API key via Firebase secret)
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

        prompt = f"""
You are a dream reflection assistant.
You do NOT provide therapy, diagnosis, or medical advice.

Return:
1) Emotional tone (1-2 sentences)
2) Key symbols or themes (bullets)
3) Possible real-life triggers (bullets)
4) 3-5 journaling questions
5) One grounding suggestion
6) End with: "Not medical advice."

Dream:
{text}
""".strip()

        response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=prompt
        )

        analysis_text = (response.text or "").strip()
        if not analysis_text:
            return {"error": "Gemini returned empty response."}

        return {
            "dream_id": dream_id,
            "analysis": analysis_text,
            "disclaimer": DISCLAIMER
        }

    finally:
        cur.close()

@https_fn.on_call(
    region="europe-west3",
    secrets=["INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
    memory=512,           # More memory = faster cold starts
    max_instances=10,     # Scale up to 10 for load
    timeout_sec=30,       # 30s timeout (should complete in <1s when warm)
)
def bm25_search(req: https_fn.CallableRequest):
    """
    Fast BM25 search using cached connection.
    Call with: { "query": "flying over mountains", "top_k": 20 }
    """
    data = req.data or {}
    query = str(data.get("query", ""))
    top_k = int(data.get("top_k", 20))

    if not query or not query.strip():
        return {"error": "Query parameter is required and cannot be empty."}

    if top_k < 1 or top_k > 100:
        return {"error": "top_k parameter must be between 1 and 100."}

    try:
        conn = get_connection()  # Uses cached connection
        return bm25_search_indexed(
            conn,
            query=query,
            table="dreamscape",
            top_k=top_k,
            drop_stopwords=True,
        )
    except Exception as e:
        return {"error": f"Search failed: {e}"}


@https_fn.on_call(
    region="europe-west3",
    secrets=["INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
    memory=256,
    timeout_sec=30,
)
def add_dream(req: https_fn.CallableRequest):
    """
    Add a new dream to the database.
    Call with: { "text": "I dreamed about flying over mountains..." }
    """
    data = req.data or {}
    text = data.get("text", "")

    if not text or not text.strip():
        return {"error": "Text parameter is required and cannot be empty."}

    dream_id = str(uuid.uuid4())
    try:
        conn = get_connection()
        cur = conn.cursor()
        try:
            cur.execute(
                "INSERT INTO dreamscape (dream_id, text) VALUES (%s, %s);",
                (dream_id, text.strip())
            )
            conn.commit()
            return {
                "success": True,
                "dream_id": dream_id,
                "message": "Dream added successfully."
            }
        finally:
            cur.close()
    except Exception as e:
        return {"error": f"Failed to add dream: {e}"}


@https_fn.on_call(
    region="europe-west3",
    secrets=["INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
    memory=256,
    timeout_sec=30,
)
def update_dream(req: https_fn.CallableRequest):
    """
    Update an existing dream's text.
    Call with: { "dream_id": "uuid-here", "text": "Updated dream text..." }
    """
    data = req.data or {}
    dream_id = data.get("dream_id", "")
    text = data.get("text", "")

    if not dream_id or not dream_id.strip():
        return {"error": "dream_id parameter is required."}

    if not text or not text.strip():
        return {"error": "text parameter is required and cannot be empty."}

    try:
        conn = get_connection()
        cur = conn.cursor()
        try:
            cur.execute(
                "UPDATE dreamscape SET text = %s WHERE dream_id = %s;",
                (text.strip(), dream_id.strip())
            )
            rows_affected = cur.rowcount
            conn.commit()

            if rows_affected == 0:
                return {"error": "Dream not found."}

            return {
                "success": True,
                "dream_id": dream_id,
                "message": "Dream updated successfully."
            }
        finally:
            cur.close()
    except Exception as e:
        return {"error": f"Failed to update dream: {e}"}


@https_fn.on_call(
    region="europe-west3",
    secrets=["INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
    memory=256,
    timeout_sec=30,
)
def delete_dream(req: https_fn.CallableRequest):
    """
    Delete a dream from the database.
    Call with: { "dream_id": "uuid-here" }
    """
    data = req.data or {}
    dream_id = data.get("dream_id", "")

    if not dream_id or not dream_id.strip():
        return {"error": "dream_id parameter is required."}

    try:
        conn = get_connection()
        cur = conn.cursor()
        try:
            cur.execute(
                "DELETE FROM dreamscape WHERE dream_id = %s;",
                (dream_id.strip(),)
            )
            rows_affected = cur.rowcount
            conn.commit()

            if rows_affected == 0:
                return {"error": "Dream not found."}

            return {
                "success": True,
                "dream_id": dream_id,
                "message": "Dream deleted successfully."
            }
        finally:
            cur.close()
    except Exception as e:
        return {"error": f"Failed to delete dream: {e}"}


@https_fn.on_call(
    region="europe-west3",
    secrets=["INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
    memory=256,
    timeout_sec=30,
)
def get_dream(req: https_fn.CallableRequest):
    """
    Get a single dream by ID.
    Call with: { "dream_id": "uuid-here" }
    """
    data = req.data or {}
    dream_id = data.get("dream_id", "")

    if not dream_id or not dream_id.strip():
        return {"error": "dream_id parameter is required."}

    try:
        conn = get_connection()
        cur = conn.cursor()
        try:
            cur.execute(
                "SELECT dream_id, text FROM dreamscape WHERE dream_id = %s;",
                (dream_id.strip(),)
            )
            row = cur.fetchone()

            if row is None:
                return {"error": "Dream not found."}

            return {
                "dream_id": str(row[0]),
                "text": row[1] or ""
            }
        finally:
            cur.close()
    except Exception as e:
        return {"error": f"Failed to get dream: {e}"}


@https_fn.on_call(
    region="europe-west3",
    secrets=["INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
    memory=256,
    timeout_sec=30,
)
def list_dreams(req: https_fn.CallableRequest):
    """
    List dreams with pagination.
    Call with: { "limit": 20, "offset": 0 }
    """
    data = req.data or {}
    limit = int(data.get("limit", 20))
    offset = int(data.get("offset", 0))

    if limit < 1 or limit > 100:
        return {"error": "limit must be between 1 and 100."}
    if offset < 0:
        return {"error": "offset must be non-negative."}

    try:
        conn = get_connection()
        cur = conn.cursor()
        try:
            cur.execute("SELECT COUNT(*) FROM dreamscape;")
            total = cur.fetchone()[0]

            cur.execute(
                "SELECT dream_id, text FROM dreamscape ORDER BY dream_id LIMIT %s OFFSET %s;",
                (limit, offset)
            )
            rows = cur.fetchall()

            dreams = []
            for row in rows:
                text = row[1] or ""
                dreams.append({
                    "dream_id": str(row[0]),
                    "text": text,
                    "snippet": (text[:200] + "…") if len(text) > 200 else text
                })

            return {
                "dreams": dreams,
                "total": total,
                "limit": limit,
                "offset": offset
            }
        finally:
            cur.close()
    except Exception as e:
        return {"error": f"Failed to list dreams: {e}"}


@https_fn.on_call(
    region="europe-west3",
    secrets=["INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
    memory=256,
    timeout_sec=30,
)
def random_dream(req: https_fn.CallableRequest):
    """
    Get a random dream from the database.
    Call with: {} (no parameters required)
    Returns: { "dream_id": "...", "text": "...", "snippet": "..." }
    """
    try:
        conn = get_connection()
        cur = conn.cursor()
        try:
            # Use PostgreSQL's RANDOM() to get a random dream
            cur.execute(
                "SELECT dream_id, text FROM dreamscape ORDER BY RANDOM() LIMIT 1;"
            )
            row = cur.fetchone()

            if row is None:
                return {"error": "No dreams found in database."}

            text = row[1] or ""
            return {
                "dream_id": str(row[0]),
                "text": text,
                "snippet": (text[:200] + "…") if len(text) > 200 else text
            }
        finally:
            cur.close()
    except Exception as e:
        return {"error": f"Failed to get random dream: {e}"}


@https_fn.on_call(
    region="europe-west3",
    secrets=["INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
    memory=256,
    timeout_sec=30,
)
def get_dream_count(req: https_fn.CallableRequest):
    """
    Get the total count of dreams in the database.
    Call with: {} (no parameters required)
    Returns: { "count": <number> }
    """
    try:
        conn = get_connection()
        cur = conn.cursor()
        try:
            cur.execute("SELECT COUNT(*) FROM dreamscape;")
            count = cur.fetchone()[0]
            return {"count": count}
        finally:
            cur.close()
    except Exception as e:
        return {"error": f"Failed to get dream count: {e}"}