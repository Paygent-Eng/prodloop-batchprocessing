import logging
import re
from typing import List, Dict, Any, Optional
from paygent_sdk import Client
from paygent_sdk.batch_client import _parse_gemini_response 
from config import PAYGENT_API_KEY, AGENT_ID, INDICATOR, PLAN,get_target_date

logger = logging.getLogger(__name__)

def _minimize_gemini_record_for_sdk(record: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Reduce a Gemini batch record to only the fields allowed to be sent to the SDK.

    Allowed:
    - usageMetadata
    - modelVersion

    We keep them at the top-level because the SDK parser already supports both
    nested (record["response"][...]) and top-level shapes.
    """
    if not isinstance(record, dict):
        return None

    # Prefer nested response payload (Gemini batch export format)
    inner = record.get("response")
    if isinstance(inner, dict):
        usage = inner.get("usageMetadata")
        model = inner.get("modelVersion")
    else:
        usage = record.get("usageMetadata")
        model = record.get("modelVersion")

    if not isinstance(usage, dict):
        return None

    # modelVersion may be missing in some exports; SDK can fallback, but we only
    # allow sending modelVersion, so omit if not a string.
    minimized: Dict[str, Any] = {"usageMetadata": usage}
    if isinstance(model, str) and model:
        minimized["modelVersion"] = model

    return minimized

def extract_customer_name(filename: str) -> Optional[str]:
    """
    Extract customer name from filename.
    
    Convention: customer name is the FIRST string before underscore
    Example: "ar_20260421_audio_audit.jsonl" -> "ar"
    Example: "ezo_renewal_20260421_batch.jsonl" -> "ezo_renewal"
    """
    basename = filename.split('/')[-1]
    
    # Customer name is the first string before underscore
    match = re.match(r"^([^_.]+)", basename)
    if match:
        customer = match.group(1)
        if customer and len(customer) >= 1:
            return customer
    
    logger.warning(f"Cannot extract customer name from {filename}")
    return None

def process_file(client: Client, blob_name: str, responses: List[Dict]) -> int:
    """Process a single file: extract customer, send batch usage."""
    customer = extract_customer_name(blob_name)
    if not customer:
        logger.error(f"Skipping {blob_name} – no customer name found")
        return 0
    
    valid_responses = []
    for resp in responses:
        parsed = _parse_gemini_response(resp)
        if parsed is None:
            continue

        minimized = _minimize_gemini_record_for_sdk(resp)
        if minimized is None:
            # If the record is parseable but doesn't expose usageMetadata in an
            # expected place, skip to avoid sending disallowed fields.
            logger.warning("Skipping record with unextractable usageMetadata")
            continue

        # Extra safety: validate the minimized record still parses.
        if _parse_gemini_response(minimized) is None:
            logger.warning("Skipping record: minimized payload not parseable")
            continue

        valid_responses.append(minimized)
    
    if not valid_responses:
        logger.warning(f"No valid responses in {blob_name}")
        return 0
    
    result = client.send_batch_usage_bulk(
        agent_id=AGENT_ID,
        customer_id=customer,
        indicator=INDICATOR,
        responses=valid_responses,
        plan=PLAN
    )
    
    logger.info(f"File: {blob_name} | Customer: {customer} | Sent: {result['sent']} | Skipped: {result['skipped']}")
    return result['sent']

def run_batch_processing():
    """Main entry point: list files, read, parse, send."""
    from gcs_reader import list_day_files, read_responses_from_blob
    
    if not PAYGENT_API_KEY:
        raise ValueError("PAYGENT_API_KEY environment variable not set")
    
    client = Client(api_key=PAYGENT_API_KEY)
    files = list_day_files()
    
    if not files:
        logger.info(f"No files found for date {get_target_date()}")
        return
    
    total_sent = 0
    for blob_name in files:
        try:
            responses = read_responses_from_blob(blob_name)
            if responses:
                total_sent += process_file(client, blob_name, responses)
        except Exception as e:
            logger.exception(f"Error processing {blob_name}: {e}")
    
    logger.info(f"Batch billing completed. Total files: {len(files)}, Total sent: {total_sent}")