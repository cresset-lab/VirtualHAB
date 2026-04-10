import os
import json
import time
import hashlib
import csv
from pathlib import Path
from google import genai
from flask import Flask, request, jsonify

app = Flask(__name__)

TOTAL_GEMINI_API_KEYS = 8  # Maximum number of API keys supported

WAIT_BETWEEN_RETRIES_SECONDS = 15  # Wait time between retries on rate limit errors

# --- Cache Configuration ---
CACHE_DIR = Path("/app/cache")
CACHE_RESULTS_DIR = CACHE_DIR / "results"
CACHE_INDEX_FILE = CACHE_DIR / "cache_index.csv"
LAST_SUCCESSFUL_API_KEY_FILE = CACHE_DIR / "last_successful_api_key_index.txt"
LAST_SUCCESSFUL_MODEL_FILE = CACHE_DIR / "last_successful_model_index.txt"

# Ensure cache directories exist
CACHE_DIR.mkdir(exist_ok=True)
CACHE_RESULTS_DIR.mkdir(exist_ok=True)

# Initialize cache index CSV if it doesn't exist
if not CACHE_INDEX_FILE.exists():
    with open(CACHE_INDEX_FILE, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['hash', 'filename', 'timestamp', 'model_used', 'item_count'])
    print(f"[INFO] Created cache index at {CACHE_INDEX_FILE}")

# Initialize last successful API key index file if it doesn't exist
if not LAST_SUCCESSFUL_API_KEY_FILE.exists():
    with open(LAST_SUCCESSFUL_API_KEY_FILE, 'w') as f:
        f.write('1')  # Default to first API key
    print(f"[INFO] Created last successful API key tracker at {LAST_SUCCESSFUL_API_KEY_FILE}")

# Initialize last successful model index file if it doesn't exist
if not LAST_SUCCESSFUL_MODEL_FILE.exists():
    with open(LAST_SUCCESSFUL_MODEL_FILE, 'w') as f:
        f.write('1')  # Default to first model
    print(f"[INFO] Created last successful model tracker at {LAST_SUCCESSFUL_MODEL_FILE}")

# --- Configuration ---
# Support up to 10 API keys for fallback
API_KEYS = []
for i in range(1, TOTAL_GEMINI_API_KEYS):
    key_name = f"GEMINI_API_KEY_{i}"
    key_value = os.environ.get(key_name)
    if key_value:
        API_KEYS.append(key_value)


key_name = f"GEMINI_API_KEY"
key_value = os.environ.get(key_name)
if key_value:
    API_KEYS.append(key_value)

if not API_KEYS:
    print("[ERROR] No GEMINI_API_KEY environment variables set.")
    print(f"[ERROR] Set GEMINI_API_KEY or GEMINI_API_KEY_1 through GEMINI_API_KEY_{TOTAL_GEMINI_API_KEYS}")
else:
    print(f"[INFO] Loaded {len(API_KEYS)} API key(s)")

# Check if cache should be ignored (bypass cache lookup, but still update cache)
IGNORE_CACHE = os.environ.get('IGNORE_CACHE', 'false').lower() == 'true'
if IGNORE_CACHE:
    print("[INFO] Cache lookup is DISABLED (cache will still be updated with new results)")
# Available Gemini models in priority order with their rate limits
# Format: (model_name, RPM, TPM, RPD)
GEMINI_MODELS = [
    "gemini-3-flash-preview",  # 5 RPM, 250K TPM, 20 RPD,
    'gemini-2.5-flash-lite',     # 10 RPM, 250K TPM, 20 RPD
    'gemini-2.5-flash' #,          # 5 RPM, 250K TPM, 20 RPD
    # "gemini-2.0-flash-001"      # 5 RPM, 100K TPM, 10 RPD
    # "gemini-2.0-flash-lite",  # 10 RPM, 100K TPM, 10 RPD
    #'gemini-3-flash',            # 5 RPM, 250K TPM, 20 RPD <- not available yet
]

SYSTEM_PROMPT = """
You are an expert OpenHAB configuration parser. 
Your goal is to analyze the provided OpenHAB Rules DSL code and identify every Item used.
For each item, infer the following attributes based on its usage, naming convention, and context:
1. name: The exact item name used in the code.
2. type: The most appropriate OpenHAB item type (e.g., Switch, Dimmer, Number, String, DateTime, Color, Player, Rollershutter).
3. label: A human-readable label derived from the name.
4. category: A suitable icon category.
5. tags: A list of tags.

Output strictly valid JSON array containing objects for each item found.
Do not include markdown formatting (like ```json).
"""


# --- Cache Helper Functions ---

def compute_hash(rules_content: str) -> str:
    """
    Compute a unique hash for the rules content.

    Args:
        rules_content: The rules content string

    Returns:
        SHA256 hash of the content
    """
    return hashlib.sha256(rules_content.encode('utf-8')).hexdigest()


def lookup_cache(content_hash: str) -> dict:
    """
    Look up cached results for a given content hash.

    Args:
        content_hash: SHA256 hash of the rules content

    Returns:
        Dictionary with cache hit info, or None if not found
    """
    try:
        with open(CACHE_INDEX_FILE, 'r', newline='') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row['hash'] == content_hash:
                    cache_file = CACHE_RESULTS_DIR / row['filename']
                    if cache_file.exists():
                        with open(cache_file, 'r') as cf:
                            items_data = json.load(cf)
                        print(f"[CACHE HIT] Found cached result: {row['filename']} ({row['item_count']} items, model: {row['model_used']})")
                        return {
                            'hit': True,
                            'items': items_data,
                            'filename': row['filename'],
                            'model_used': row['model_used'],
                            'timestamp': row['timestamp']
                        }
    except Exception as e:
        print(f"[WARN] Cache lookup failed: {e}")

    return None


def save_to_cache(content_hash: str, items_data: list, model_name: str):
    """
    Save API results to cache.

    Args:
        content_hash: SHA256 hash of the rules content
        items_data: The items data returned from Gemini
        model_name: Name of the model that was used
    """
    try:
        # Generate unique filename
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        filename = f"{content_hash[:16]}_{timestamp}.json"
        cache_file = CACHE_RESULTS_DIR / filename

        # Save results to JSON file
        with open(cache_file, 'w') as f:
            json.dump(items_data, f, indent=2)

        # Update cache index
        with open(CACHE_INDEX_FILE, 'a', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                content_hash,
                filename,
                timestamp,
                model_name,
                len(items_data)
            ])

        print(f"[CACHE SAVE] Stored result in cache: {filename} ({len(items_data)} items)")
    except Exception as e:
        print(f"[WARN] Failed to save to cache: {e}")


def get_last_successful_api_key_index() -> int:
    """
    Read the last successful API key index from file.

    Returns:
        Index (1-based) of the last successful API key, defaults to 1
    """
    try:
        with open(LAST_SUCCESSFUL_API_KEY_FILE, 'r') as f:
            index = int(f.read().strip())
            # Validate index is within range
            if 1 <= index <= len(API_KEYS):
                return index
            else:
                return 1
    except Exception as e:
        print(f"[WARN] Could not read last successful API key index: {e}")
        return 1


def save_last_successful_api_key_index(index: int):
    """
    Save the last successful API key index to file.

    Args:
        index: 1-based index of the successful API key
    """
    try:
        with open(LAST_SUCCESSFUL_API_KEY_FILE, 'w') as f:
            f.write(str(index))
        print(f"[INFO] Updated last successful API key index to: {index}")
    except Exception as e:
        print(f"[WARN] Could not save last successful API key index: {e}")


def reorder_api_keys_by_last_successful(api_keys: list, last_successful_index: int) -> list:
    """
    Reorder API keys to start with the last successful one.

    Args:
        api_keys: List of API keys
        last_successful_index: 1-based index of last successful key

    Returns:
        Reordered list of tuples (original_index, api_key)

    Example:
        If last_successful_index is 3 and we have 7 keys:
        Returns keys in order: 3, 4, 5, 6, 7, 1, 2
    """
    if not api_keys or last_successful_index < 1:
        # Return with 1-based indices
        return [(i + 1, key) for i, key in enumerate(api_keys)]

    # Convert to 0-based for array indexing
    start_idx = last_successful_index - 1

    # Reorder: start from last successful, wrap around
    reordered = []
    for i in range(len(api_keys)):
        idx = (start_idx + i) % len(api_keys)
        reordered.append((idx + 1, api_keys[idx]))  # Store 1-based index with key

    return reordered


def get_last_successful_model_index() -> int:
    """
    Read the last successful model index from file.

    Returns:
        Index (1-based) of the last successful model, defaults to 1
    """
    try:
        with open(LAST_SUCCESSFUL_MODEL_FILE, 'r') as f:
            index = int(f.read().strip())
            # Validate index is within range
            if 1 <= index <= len(GEMINI_MODELS):
                return index
            else:
                return 1
    except Exception as e:
        print(f"[WARN] Could not read last successful model index: {e}")
        return 1


def save_last_successful_model_index(index: int):
    """
    Save the last successful model index to file.

    Args:
        index: 1-based index of the successful model
    """
    try:
        with open(LAST_SUCCESSFUL_MODEL_FILE, 'w') as f:
            f.write(str(index))
        print(f"[INFO] Updated last successful model index to: {index}")
    except Exception as e:
        print(f"[WARN] Could not save last successful model index: {e}")


def reorder_models_by_last_successful(models: list, last_successful_index: int) -> list:
    """
    Reorder models to start with the last successful one.

    Args:
        models: List of model names
        last_successful_index: 1-based index of last successful model

    Returns:
        Reordered list of tuples (original_index, model_name)

    Example:
        If last_successful_index is 2 and we have 5 models:
        Returns models in order: 2, 3, 4, 5, 1
    """
    if not models or last_successful_index < 1:
        # Return with 1-based indices
        return [(i + 1, model) for i, model in enumerate(models)]

    # Convert to 0-based for array indexing
    start_idx = last_successful_index - 1

    # Reorder: start from last successful, wrap around
    reordered = []
    for i in range(len(models)):
        idx = (start_idx + i) % len(models)
        reordered.append((idx + 1, models[idx]))  # Store 1-based index with model

    return reordered


def try_generate_with_model(model_name: str, rules_content: str, api_key: str):
    """
    Try to generate content with a specific Gemini model and API key.

    Args:
        model_name: Name of the Gemini model to use
        rules_content: Rules content to process
        api_key: API key to use for this request

    Returns:
        Parsed JSON items data if successful

    Raises:
        Exception if the model fails
    """
    try:
        print(f"[INFO] Attempting with model: {model_name}")
        # Create client with the specified API key
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents=f"{SYSTEM_PROMPT}\n\nHere is the Rules File content:\n{rules_content}"
        )

        raw_text = response.text.strip()

        # Clean markdown formatting if present
        if raw_text.startswith("```json"):
            raw_text = raw_text[7:]
        if raw_text.startswith("```"):
            raw_text = raw_text[3:]
        if raw_text.endswith("```"):
            raw_text = raw_text[:-3]

        items_data = json.loads(raw_text)
        print(f"[SUCCESS] Model {model_name} returned {len(items_data)} items")
        return items_data

    except json.JSONDecodeError as e:
        print(f"[ERROR] Model {model_name} returned invalid JSON: {e}")
        raise Exception(f"JSON decode error: {e}")
    except Exception as e:
        error_str = str(e).lower()
        # Check for rate limit errors
        if 'rate limit' in error_str or 'quota' in error_str or '429' in error_str:
            print(f"[WARN] Model {model_name} hit rate limit")
        else:
            print(f"[ERROR] Model {model_name} failed: {e}")
        raise


@app.route('/convert', methods=['POST'])
def convert_rules():
    data = request.get_json()
    if not data or 'rules_content' not in data:
        return jsonify({"error": "Missing 'rules_content'"}), 400

    rules_content = data['rules_content']

    # Compute hash for caching
    content_hash = compute_hash(rules_content)
    print(f"[INFO] Content hash: {content_hash[:16]}...")

    # Check cache first (unless IGNORE_CACHE is enabled)
    if not IGNORE_CACHE:
        cached_result = lookup_cache(content_hash)
        if cached_result:
            return jsonify(cached_result['items'])
        print(f"[CACHE MISS] No cached result found, calling Gemini API...")
    else:
        print(f"[CACHE IGNORED] Bypassing cache lookup as requested (cache will still be updated)")

    # Get last successful API key index and reorder keys
    last_successful_index = get_last_successful_api_key_index()
    reordered_keys = reorder_api_keys_by_last_successful(API_KEYS, last_successful_index)

    # Get last successful model index and reorder models
    last_successful_model_index = get_last_successful_model_index()
    reordered_models = reorder_models_by_last_successful(GEMINI_MODELS, last_successful_model_index)

    print(f"[INFO] Starting with API Key {last_successful_index} (last successful)")
    print(f"[INFO] API Key order: {[idx for idx, _ in reordered_keys]}")
    print(f"[INFO] Starting with Model {last_successful_model_index} (last successful)")
    print(f"[INFO] Model order: {[idx for idx, _ in reordered_models]}")

    # Iterate through all available API keys in optimized order
    for api_key_index, api_key in reordered_keys:
        print(f"\n[INFO] ===== Trying API Key {api_key_index}/{len(API_KEYS)} =====")

        # Try each model in optimized order with current API key
        for model_index, model_name in reordered_models:
            try:
                items_data = try_generate_with_model(model_name, rules_content, api_key)
                # Success! Save last successful API key index and model index
                save_last_successful_api_key_index(api_key_index)
                save_last_successful_model_index(model_index)
                # Save to cache and return
                save_to_cache(content_hash, items_data, model_name)
                print(f"[SUCCESS] API Key {api_key_index} with model {model_name} (index {model_index}) succeeded")
                return jsonify(items_data)
            except Exception as e:
                # Wait 45 seconds before trying next model/key
                print(f"[INFO] Waiting {WAIT_BETWEEN_RETRIES_SECONDS} seconds before next attempt...")
                time.sleep(WAIT_BETWEEN_RETRIES_SECONDS)
                continue

        # All models failed with this API key
        print(f"[ERROR] API Key {api_key_index} exhausted")

        # Continue to next API key (if available)
        if api_key_index != reordered_keys[-1][0]:  # Not the last key in reordered list
            print(f"[INFO] Moving to next API key...")
        else:
            # This was the last API key
            print(f"[FATAL] All {len(API_KEYS)} API key(s) exhausted")

    # All API keys exhausted - return error
    print(f"[ERROR] All API keys and models failed. NOT caching this failure.")
    return jsonify({
        "error": f"All {len(API_KEYS)} API key(s) failed after retries",
        "models_tried": GEMINI_MODELS,
        "api_keys_tried": len(API_KEYS)
    }), 500


if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5001)
