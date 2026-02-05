"""Configuration constants for Dreamscape infrastructure."""

# Cloud SQL configuration
PROJECT_ID = "dreamscape-f5bcc"
REGION = "europe-west3"
INSTANCE_NAME = "dreamscape"
INSTANCE_CONNECTION_NAME = f"{PROJECT_ID}:{REGION}:{INSTANCE_NAME}"
DATABASE_NAME = "dreamscape"
TABLE_NAME = "dreamscape"

# Paths
DREAMS_CSV_PATH = "../data/dreams.csv"
