from functions.db_utils import db_cursor
from functions_new.core.dream import Dream


def add_dreams_to_sql(dreams: list[Dream]):

    # Insert into the db
    db_inserts = [dream.to_db_insert() for dream in dreams]

    try:
        with db_cursor() as cur:
            sql = """
                INSERT INTO dreamscape (
                    dream_id, title, body, content, author, score, created_at,
                    nsfw, embedding, content_length, metadata
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::vector, %s, %s)
                ON CONFLICT (dream_id) DO NOTHING;
            """
            cur.executemany(sql, db_inserts)
            success = cur.rowcount
    except Exception as e:
        raise RuntimeError(f"DB INSERTION ISSUE{e}")


def delete_dream_from_sql(dream_id: str):
    try:
        with db_cursor() as cur:
            sql = "DELETE FROM dreamscape WHERE dream_id = %s;"
            cur.execute(sql, (dream_id,))
            success = cur.rowcount
            if success == 0:
                raise ValueError("Dream not found.")
    except Exception as e:
        raise RuntimeError(f"DB DELETION ISSUE: {e}")