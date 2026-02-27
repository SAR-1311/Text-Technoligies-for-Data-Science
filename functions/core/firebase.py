from firebase_admin import initialize_app, firestore, credentials


cred = None
app = None
db = None


def get_firestore_db():
    global cred, app, db
    if app is None or db is None:
        cred = credentials.ApplicationDefault()
        app = initialize_app(cred)
        db = firestore.client(database_id="default")
        return db
    else:
        return db


