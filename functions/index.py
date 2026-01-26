# Cache to track if index has been checked in this connection session
_index_checked = {}


def ensure_fulltext_index(conn):
    conn_id = id(conn)
    if conn_id in _index_checked:
        return _index_checked[conn_id]

    cur = conn.cursor()
    try:
        # Correct PostgreSQL index check
        cur.execute("""
            SELECT 1
            FROM pg_indexes
            WHERE tablename = 'dreamscape'
              AND indexname = 'idx_dreamscape_fulltext'
            LIMIT 1;
        """)

        if cur.fetchone():
            _index_checked[conn_id] = False
            return False

        print("Building full-text index for first time...")

        # Add column only if missing
        cur.execute("""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name='dreamscape'
                      AND column_name='text_tokens'
                ) THEN
                    ALTER TABLE dreamscape ADD COLUMN text_tokens tsvector;
                END IF;
            END$$;
        """)

        # Populate column
        cur.execute("""
            UPDATE dreamscape
            SET text_tokens = to_tsvector('english', COALESCE(text, ''));
        """)

        # Create index
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_dreamscape_fulltext
            ON dreamscape USING GIN(text_tokens);
        """)

        # Create trigger
        cur.execute("""
            CREATE OR REPLACE FUNCTION dreamscape_text_trigger() 
            RETURNS trigger AS $$
            BEGIN
              NEW.text_tokens := to_tsvector('english', COALESCE(NEW.text, ''));
              RETURN NEW;
            END
            $$ LANGUAGE plpgsql;

            DROP TRIGGER IF EXISTS trig_dreamscape_text ON dreamscape;

            CREATE TRIGGER trig_dreamscape_text 
            BEFORE INSERT OR UPDATE ON dreamscape
            FOR EACH ROW EXECUTE FUNCTION dreamscape_text_trigger();
        """)

        conn.commit()
        _index_checked[conn_id] = True
        return True

    finally:
        cur.close()


def smart_search(conn, query: str, top_k: int = 20):
    """
    Automatically uses indexed search. Builds index on first call.
    """
    ensure_fulltext_index(conn)

    cur = conn.cursor()
    try:
        # Use indexed search
        cur.execute("""
            SELECT 
                dreamId,
                text,
                ts_rank(text_tokens, query) AS score
            FROM dreamscape, 
                 to_tsquery('english', %s) AS query
            WHERE text_tokens @@ query
            ORDER BY score DESC
            LIMIT %s;
        """, (query.replace(" ", " & "), top_k))

        results = []
        for dream_id, text, score in cur.fetchall():
            results.append({
                "dreamId": str(dream_id),
                "score": float(score),
                "snippet": (text[:200] + "…") if len(text) > 200 else text
            })

        return {"query": query, "results": results}
    finally:
        cur.close()