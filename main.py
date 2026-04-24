#!/usr/bin/env python3
import logging
import sys
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from batch_processor import run_batch_processing

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

def main():
    try:
        run_batch_processing()
    except Exception as e:
        logger.exception("Fatal error")
        sys.exit(1)

if __name__ == "__main__":
    main()