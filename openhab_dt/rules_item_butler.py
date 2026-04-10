from openhab_api_item_builder import OpenHabItemBuilder
from rules_item_gemini_api_converter import convert_rule_file
from rules_item_parser import RuleFileItemParser
from rules_item_to_api_item_mapper import rules_items_to_openhab_api_items_mapper
from utils import get_rules_dataset_files


def get_item_builders_from_rules_dataset(file_paths):
    parser = RuleFileItemParser(file_paths)
    parsed_items_data = parser.parse_files()

    if not parsed_items_data:
        print("No items found in rule files. Exiting.")
        return

    return rules_items_to_openhab_api_items_mapper(parsed_items_data)



def create_items_using_gemini_api(rule_files: list[str]) -> dict:
    print("Starting Rule Conversion via Gemini API")

    print(f"Found {len(rule_files)} rule files to convert.")

    gemini_items = dict()
    failed_files = []

    for rule_file in rule_files:
        json_items = convert_rule_file(rule_file)
        if json_items is not None:
            gemini_items[rule_file] = json_items
        else:
            # Track failed conversions
            failed_files.append(rule_file)
            print(f"[ERROR] Gemini API failed to convert: {rule_file}")

    # If any files failed to convert, raise an exception to fail the experiment
    if failed_files:
        error_msg = f"Gemini API failed to convert {len(failed_files)} file(s): {', '.join(failed_files)}"
        print(f"[FATAL] {error_msg}")
        raise RuntimeError(error_msg)

    print("GEMINI Conversion Job Complete")

    return gemini_items

def json_items_to_item_builders(json_items):
    """
    Convert list of JSON item objects (dicts) to OpenHabItemBuilder instances.

    Args:
        json_items: List of item dictionaries from Gemini API

    Returns:
        List of OpenHabItemBuilder instances
    """
    return [OpenHabItemBuilder.from_json_data(json_item) for json_item in json_items]

def _get_nested_types(data):
    """
    Recursively gets the instance types of all elements in a nested dictionary
    or list, returning a new structure with type names.
    """
    if isinstance(data, dict):
        # Recursively process dictionary items
        return {key: _get_nested_types(value) for key, value in data.items()}
    elif isinstance(data, list):
        # Recursively process list items
        return [_get_nested_types(item) for item in data]
    else:
        # Return the type name for non-container elements
        return type(data).__name__