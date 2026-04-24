import logging
import json
from typing import List, Dict, Any
from google.cloud import storage
from config import GCS_INPUT_BUCKET, GCS_INPUT_PREFIX, get_target_date, DATE_FORMAT

logger = logging.getLogger(__name__)

def list_day_files() -> List[str]:
    """List all JSON/JSONL files in GCS for the target date."""
    client = storage.Client()
    bucket = client.bucket(GCS_INPUT_BUCKET)
    target_date = get_target_date()
    date_str = target_date.strftime(DATE_FORMAT)
    
    blobs = bucket.list_blobs(prefix=GCS_INPUT_PREFIX)
    matching = []
    
    for blob in blobs:
        if blob.name.endswith((".json", ".jsonl")) and date_str in blob.name:
            matching.append(blob.name)
            logger.debug(f"Found file: {blob.name}")
    
    logger.info(f"Found {len(matching)} files for date {date_str}")
    return matching

def read_responses_from_blob(blob_name: str) -> List[Dict[str, Any]]:
    """Download and parse a JSON or JSONL file into a list of response dicts."""
    client = storage.Client()
    bucket = client.bucket(GCS_INPUT_BUCKET)
    blob = bucket.blob(blob_name)
    content = blob.download_as_string().decode("utf-8")
    
    if blob_name.endswith(".jsonl"):
        responses = []
        for line in content.splitlines():
            line = line.strip()
            if line:
                try:
                    responses.append(json.loads(line))
                except Exception as e:
                    logger.warning(f"Invalid JSON line in {blob_name}: {e}")
        return responses
    else:
        data = json.loads(content)
        return data if isinstance(data, list) else [data]