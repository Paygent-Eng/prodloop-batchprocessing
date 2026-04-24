import os
from datetime import date, timedelta

# Google Cloud Settings
GCP_PROJECT_ID = os.environ.get("GCP_PROJECT_ID", "paygent-48917")
GCP_REGION = os.environ.get("GCP_REGION", "us-central1")

# GCS Paths
GCS_INPUT_PATH = os.environ.get("GCS_INPUT_PATH", "gs://my-batch-processing-bucket-123/input-csvs/")

# Parse GCS path to get bucket and prefix
def parse_gcs_path(gcs_path: str):
    """Convert gs://bucket-name/path/ to (bucket_name, prefix)"""
    path = gcs_path.replace("gs://", "")
    parts = path.split("/", 1)
    bucket_name = parts[0]
    prefix = parts[1] if len(parts) > 1 else ""
    return bucket_name, prefix

GCS_INPUT_BUCKET, GCS_INPUT_PREFIX = parse_gcs_path(GCS_INPUT_PATH)

# Date processing
DATE_OFFSET = int(os.environ.get("DATE_OFFSET", "-1"))  # Default: yesterday
DATE_FORMAT = os.environ.get("DATE_FORMAT", "%Y%m%d")

# Paygent SDK settings
PAYGENT_API_KEY = os.environ.get("PAYGENT_API_KEY", "")
AGENT_ID = os.environ.get("AGENT_ID", "prodloop_1")
INDICATOR = os.environ.get("INDICATOR", "prodloop-i-1")
PLAN = os.environ.get("PLAN", "batch")

def get_target_date() -> date:
    """Return the date to process (today + DATE_OFFSET)."""
    return date.today() + timedelta(days=DATE_OFFSET)