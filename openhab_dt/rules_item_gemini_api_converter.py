import logging

import requests

from constants import GEMINI_API_URL

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def convert_rule_file(rule_file_path):
    """
    Reads a local rule file, sends content to Gemini API endpoint, and saves the JSON output.
    """
    filename = rule_file_path

    logger.info(f"Processing: {filename} (using Gemini API endpoint: {GEMINI_API_URL})...")
    print(f"Processing: {filename} (using API endpoint)...")

    try:
        # 1. Read the Rule File
        with open(rule_file_path, "r", encoding="utf-8") as f:
            content = f.read()

        if not content.strip():
            logger.warning(f"Skipping empty file: {filename}")
            print(f"  [WARN] Skipping empty file: {filename}")
            return

        logger.info(f"Read {len(content)} characters from {filename}")

        # 2. Call the Gemini API endpoint
        payload = {"rules_content": content}
        timeout = 30

        logger.info(f"Sending POST request to {GEMINI_API_URL} (timeout: {timeout}s)...")
        response = requests.post(GEMINI_API_URL, json=payload, timeout=timeout)
        logger.info(f"Received response with status code: {response.status_code}")

        # 3. Handle API Errors
        if response.status_code != 200:
            logger.error(f"API Error {response.status_code}: {response.text}")
            print(f"  [ERROR] API Error {response.status_code}: {response.text}")
            return

        # 4. Save the JSON Output
        items_data = response.json()

        logger.info(f"Received response: {type(items_data)}, length: {len(items_data) if isinstance(items_data, list) else 'N/A'}")
        logger.info(f"Items data: {items_data}")

        print(f"  [SUCCESS] Converted {len(items_data)} items ")

        return items_data

    except requests.exceptions.ConnectionError as e:
        logger.error(f"Could not connect to {GEMINI_API_URL}: {e}")
        print(f"  [FATAL] Could not connect to {GEMINI_API_URL}. Is the gemini-converter container running?")
        return None
    except Exception as e:
        logger.error(f"Failed processing {filename}: {e}", exc_info=True)
        print(f"  [ERROR] Failed processing {filename}: {e}")
        return None

