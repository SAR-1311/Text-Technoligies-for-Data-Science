from functions_new.core.firebase import get_firestore_db

# The live firestore info paths
db = get_firestore_db()

# The path to the live data storage location

live_scrape_doc_path = db.collection("scraper_data").document("live_data")