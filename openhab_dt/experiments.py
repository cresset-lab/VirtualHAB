from pathlib import Path

import requests

from rules_item_guesser import guess_item_type, get_category_from_name
from rules_rule_parser import DslRuleParser
from utils import get_rules_dataset_files

# Import your existing logic (adjust imports if filenames differ)
# Assuming auto_item_creator.py contains the RuleFileParser and logic

# --- Configuration ---
RULES_DIR = Path("/app/rules")
GEMINI_API_URL = "http://gemini-rules-converter:5001/convert"
REPORT_FILE = Path("/app/experiment_report.txt")

def run_regex_extraction(rule_files):
    """
    Runs the local Regex-based parser on the files.
    Returns a dict: { item_name: {type, category, source='regex'} }
    """
    print("[REGEX] Starting extraction...")
    file_paths = get_rules_dataset_files()
    parser = DslRuleParser(file_paths)
    parsed_data = parser.parse()

    results = {}
    for data in parsed_data:
        item_type = guess_item_type(data.name, data) # fix experiments - this does not expect data
        category = get_category_from_name(data.name, item_type)
        results[data.name] = {
            "type": item_type,
            "category": category,
            "label": f"Virtual: {data.name}"
        }
    print(f"[REGEX] Found {len(results)} items.")
    return results

def run_gemini_extraction(rule_files):
    """
    Calls the Gemini API for each file.
    Returns a dict: { item_name: {type, category, source='gemini'} }
    """
    print("[GEMINI] Starting extraction...")
    results = {}

    for rule_file in rule_files:
        try:
            with open(rule_file, "r", encoding="utf-8") as f:
                content = f.read()

            if not content.strip():
                continue

            response = requests.post(GEMINI_API_URL, json={"rules_content": content}, timeout=30)
            if response.status_code == 200:
                items = response.json()
                # Flatten list if needed
                if isinstance(items, dict): items = [items]

                for item in items:
                    name = item.get("name")
                    if name:
                        results[name] = {
                            "type": item.get("type", "Switch"),
                            "category": item.get("category"),
                            "label": item.get("label")
                        }
            else:
                print(f"  [GEMINI] Error converting {rule_file.name}: {response.text}")

        except Exception as e:
            print(f"  [GEMINI] Failed on {rule_file.name}: {e}")

    print(f"[GEMINI] Found {len(results)} items.")
    return results

def compare_results(regex_results, gemini_results):
    """
    Compares the two result sets and generates a report.
    """
    all_items = set(regex_results.keys()) | set(gemini_results.keys())

    report = []
    report.append("==================================================")
    report.append("          OPENHAB PARSER EXPERIMENT REPORT        ")
    report.append("==================================================")
    report.append(f"Total Unique Items Discovered: {len(all_items)}")
    report.append(f"Regex Found: {len(regex_results)}")
    report.append(f"Gemini Found: {len(gemini_results)}")
    report.append("")

    discrepancies = 0
    matches = 0
    regex_only = 0
    gemini_only = 0

    for name in sorted(all_items):
        reg = regex_results.get(name)
        gem = gemini_results.get(name)

        if reg and gem:
            # Both found it - compare details
            if reg['type'] == gem['type'] and reg['category'] == gem['category']:
                matches += 1
                # meaningful match line? maybe too verbose.
            else:
                discrepancies += 1
                report.append(f"[CONFLICT] Item: {name}")
                report.append(f"  Type:     Regex={reg['type']} vs Gemini={gem['type']}")
                report.append(f"  Category: Regex={reg['category']} vs Gemini={gem['category']}")
                report.append("")
        elif reg:
            regex_only += 1
            report.append(f"[REGEX ONLY] {name} ({reg['type']})")
        elif gem:
            gemini_only += 1
            report.append(f"[GEMINI ONLY] {name} ({gem['type']})")

    report.append("==================================================")
    report.append("                  SUMMARY                         ")
    report.append("==================================================")
    report.append(f"Perfect Matches: {matches}")
    report.append(f"Conflicts (Type/Category mismatch): {discrepancies}")
    report.append(f"Found ONLY by Regex: {regex_only}")
    report.append(f"Found ONLY by Gemini: {gemini_only}")

    return "\n".join(report)

def main():
    if not RULES_DIR.exists():
        print("Rules directory not found.")
        return

    rule_files = list(RULES_DIR.glob("*.rules"))
    if not rule_files:
        print("No rules files found.")
        return

    # 1. Run Regex
    regex_data = run_regex_extraction(rule_files)

    # 2. Run Gemini
    gemini_data = run_gemini_extraction(rule_files)

    # 3. Compare
    report_text = compare_results(regex_data, gemini_data)

    # 4. Output
    print(report_text)
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        f.write(report_text)
    print(f"\nReport saved to {REPORT_FILE}")

if __name__ == "__main__":
    main()