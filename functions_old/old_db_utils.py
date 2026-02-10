# from google.cloud.sql.connector import Connector
# from google.cloud.sql.connector import Connector, IPTypes
# from typing import Optional


# # class DB_manager:
# #     _connector = Connector()

    
# #     @classmethod
# #     def connector(cls):
# #         return cls._connector




# _connector: Optional[Connector] = None

# # Cached connection for warm invocations
# _cached_conn = None
# _conn_created_at: float = 0
# _CONN_MAX_AGE = 600  # Keep connection alive for 10 minutes


# def _get_connector() -> Connector:
#     """Lazy-init connector (created once per container lifecycle)."""
#     global _connector
#     if _connector is None:
#         # Use default settings - the connector handles auth efficiently
#         _connector = Connector()
#     return _connector


# def get_connection():
#     """
#     Get a cached database connection.

#     Key optimizations:
#     - Reuses connection across warm invocations (10 min TTL)
#     - Skips health check if connection is fresh (< 30 sec old)
#     - Only creates new connection when necessary

#     Warm invocation: ~1-5ms (cached connection)
#     Cold start: ~2-5s (new connection + auth)
#     """
#     global _cached_conn, _conn_created_at

#     now = time.time()

#     # Fast path: reuse existing connection if still valid
#     if _cached_conn is not None:
#         age = now - _conn_created_at

#         if age < _CONN_MAX_AGE:
#             # Skip health check if connection is fresh (< 30 sec)
#             if age < 30:
#                 return _cached_conn

#             # Otherwise do a quick health check
#             try:
#                 cur = _cached_conn.cursor()
#                 cur.execute("SELECT 1")
#                 cur.fetchone()
#                 cur.close()
#                 return _cached_conn
#             except Exception:
#                 # Connection is dead, clean up and recreate
#                 try:
#                     _cached_conn.close()
#                 except Exception:
#                     pass
#                 _cached_conn = None

#     # Create new connection (cold path)
#     #instance = os.environ.get("INSTANCE_CONNECTION_NAME", "")
#     instance = "dreamscape-f5bcc:europe-west3:dreamscape"
#     #user = os.environ.get("DB_USER", "")
#     user = "postgres"
#     #password = os.environ.get("DB_PASS", "")
#     password = "HhdKNR?9l^:%Tc=+"
#     #db = os.environ.get("DB_NAME", "")
#     db = "test_db"

#     if not all([instance, user, password, db]):
#         raise RuntimeError(f"Missing database credentials. Have: instance={bool(instance)}, user={bool(user)}, pass={bool(password)}, db={bool(db)}")

#     print(f"[CloudSQL] Creating new connection to {instance}...")
#     start = time.time()

#     conn = _get_connector().connect(
#         instance_connection_string=instance,
#         driver="pg8000",
#         user=user,
#         password=password,
#         db=db,
#     )

#     elapsed = time.time() - start
#     print(f"[CloudSQL] Connection established in {elapsed:.2f}s")

#     _cached_conn = conn
#     _conn_created_at = now
#     return conn



# # local testing
# # 
# import sqlite3
# class _DBManager:
#     def __init__(self, db_name='app_db.db'):
#         self.connection = sqlite3.connect(db_name)
#         self.cursor = self.connection.cursor()
#         self.create_tables()


#     def create_tables(self):
#         self.cursor.execute('''
#             CREATE TABLE IF NOT EXISTS users (
#                 id INTEGER PRIMARY KEY AUTOINCREMENT,
#                 username TEXT NOT NULL,
#                 dream TEXT NOT NULL,
#                 timestamp DATETIME DEFAULT NULL
#             )
#         ''')
#         self.connection.commit()


#     def add_entry(self, username, dream, timestamp=None):
#         self.cursor.execute('''
#             INSERT INTO users (username, dream, timestamp) VALUES (?, ?, ?)
#         ''', (username, dream, timestamp))
#         self.connection.commit()


#     def close(self):
#         self.connection.close()