# Cache to track if index has been checked in this connection session
_index_checked = {}


def ensure_fulltext_index(conn):
    """
    Check if full-text index exists with a single query, build it if not.
    Caches result per connection to avoid repeated checks.
    Returns True if index was just built, False if it already existed.
    """
    # Use connection id to track per-connection state
    conn_id = id(conn)
    if conn_id in _index_checked:
        return _index_checked[conn_id]

    cur = conn.cursor()
    try:
        # Single query: check if the GIN index exists
        cur.execute("""
            SELECT 1 
            FROM information_schema.statistics 
            WHERE table_name = 'dreamscape' 
            AND index_name = 'idx_dreamscape_fulltext'
            LIMIT 1;
        """)

        if cur.fetchone() is not None:
            # Index already exists
            _index_checked[conn_id] = False
            return False

        print("Building full-text index for first time...")

        # Add tsvector column
        cur.execute("""
            ALTER TABLE dreamscape 
            ADD COLUMN text_tokens tsvector;
        """)

        # Populate it
        cur.execute("""
            UPDATE dreamscape 
            SET text_tokens = to_tsvector('english', COALESCE(text, ''));
        """)

        # Create GIN index
        cur.execute("""
            CREATE INDEX idx_dreamscape_fulltext 
            ON dreamscape USING GIN(text_tokens);
        """)

        # Auto-update trigger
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
        print("Full-text index built successfully!")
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