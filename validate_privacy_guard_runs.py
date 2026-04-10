"""
Privacy Guard Validation

Validates that items created by docker match the items defined in the dataset's items files.
Creates comprehensive statistics comparing expected items vs created items.

Usage:
    python validate_privacy_guard_runs.py                        # Validate all executions
    python validate_privacy_guard_runs.py --mode regex           # Validate regex mode only
    python validate_privacy_guard_runs.py --mode gemini          # Validate gemini mode only
    python validate_privacy_guard_runs.py --test                 # Test mode: validate first experiment only
    python validate_privacy_guard_runs.py --test <app_name>      # Test mode: validate specific app
    python validate_privacy_guard_runs.py --test <app> --mode regex  # Test specific app, regex mode only
    python validate_privacy_guard_runs.py --validate-failed failed_experiments.txt  # Validate only failed experiments from file
    python validate_privacy_guard_runs.py -t                     # Test mode (short flag)
    python validate_privacy_guard_runs.py -t <app_name>          # Test specific app (short flag)
    python validate_privacy_guard_runs.py -m regex               # Mode flag (short)
    python validate_privacy_guard_runs.py -v failed.txt          # Validate failed (short flag)

Mode Option:
    When using --mode or -m flag, only the specified mode will be validated.
    - Valid values: 'regex' or 'gemini'
    - If not specified: both modes are validated
    - Works with all other options (test, etc.)

    Examples:
    - python validate_privacy_guard_runs.py --mode regex         # All apps, regex only
    - python validate_privacy_guard_runs.py -t MyApp -m gemini   # Test MyApp with gemini only

Validate Failed Option:
    When using --validate-failed or -v flag, validates only experiments from a text file.
    The text file should contain one experiment name per line.
    Format: <app_name>_<mode> (e.g., "fully_gemini", "MyApp_regex")

    Example file (failed_experiments.txt):
        fully_gemini
        openhab-config-master_3_gemini
        MyApp_regex

    The mode is inferred from the last word after the last underscore.
    Each experiment will be validated if its execution folder exists in shared_data/.

    This is useful for:
    - Validating only experiments that failed during execution
    - Focusing validation on specific apps without validating all experiments
    - Debugging validation for problematic apps

Test Mode:
    When using --test or -t flag, validates one experiment with verbose output.
    - If no app name is provided: validates the first experiment found
    - If app name is provided: validates the specified app (e.g., --test Elevator-AI-master)
    - If --mode is specified: validates only that mode; otherwise validates both modes

    This is useful for:
    - Testing the validation logic
    - Debugging validation issues for specific apps
    - Verifying validation works correctly before running full validation
    - Comparing regex vs gemini results for a specific app

This will:
1. Find all execution folders in shared_data/
2. For each execution (or just first experiment in test mode):
   a. Parse the items_created_<timestamp>.csv file
   b. Parse the corresponding app's .items files from PrivacyGuard/OpenHAB_dataset/<AppName>/items/
   c. Compare expected items with created items
   d. Categorize items as:
      - Correctly created: Type matches expected
      - Misconfigured: Created but type doesn't match
      - Missing: Expected but not created
      - Extra: Created but not expected
3. Generate comprehensive statistics

Output:
- validation_results.csv - Summary of all validations with accuracy metrics
- validation_details/ - Folder with detailed CSV for each execution containing:
  - Summary statistics
  - List of correctly created items
  - List of misconfigured items with reasons
  - List of missing items
  - List of extra items

Statistics include:
- Total expected items vs total created items
- Accuracy percentage
- Breakdown by category
- Per-app and overall statistics

Requirements:
- Execution folders must exist in shared_data/
- Dataset must be in PrivacyGuard/OpenHAB_dataset/
- Each app folder must contain an items/ subfolder with .items files
"""

import csv
import os
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Set, Tuple


class ItemsFileParser:
    """
    Parses OpenHAB .items files to extract item definitions.
    """

    # Pattern to match item definitions in .items files
    # Format: <Type> <Name> "<Label>" [<Icon>] (<Groups>) {<Channels>}
    # Example: Switch LivingRoom_Light "Living Room Light" <light> (Lights) {channel="..."}
    ITEM_PATTERN = re.compile(
        r'^(?://.*)?'  # Optional comment at start
        r'(Group|Switch|Dimmer|Color|Rollershutter|String|Number(?::[^\s]+)?|DateTime|Contact|Player|Location|Call|Image)\s+'  # Type
        r'([a-zA-Z0-9_]+)\s*'  # Name (required)
        r'(?:"([^"]*)")?\s*'  # Label (optional, in quotes)
        r'(?:<([^>]+)>)?\s*'  # Icon (optional, in angle brackets)
        r'(?:\(([^)]+)\))?\s*'  # Groups (optional, in parentheses)
        r'(?:\{([^}]+)\})?',  # Channel/Configuration (optional, in braces)
        re.MULTILINE
    )

    def __init__(self, items_folder_path: Path):
        """
        Initialize the parser with a path to an items folder.

        Args:
            items_folder_path: Path to the folder containing .items files
        """
        self.items_folder_path = items_folder_path
        self.items = {}  # {item_name: item_data}

    def parse_files(self) -> Dict[str, Dict]:
        """
        Parse all .items files in the folder.

        Returns:
            Dictionary of items: {item_name: {type, label, icon, groups, channel}}
        """
        if not self.items_folder_path.exists():
            print(f"[ERROR] Items folder not found: {self.items_folder_path}")
            return {}

        items_files = list(self.items_folder_path.glob("*.items"))

        if not items_files:
            print(f"[WARN] No .items files found in {self.items_folder_path}")
            return {}

        print(f"[INFO] Parsing {len(items_files)} .items file(s) from {self.items_folder_path}")

        for items_file in items_files:
            self._parse_file(items_file)

        print(f"[INFO] Parsed {len(self.items)} item(s) from items files")
        return self.items

    def _parse_file(self, file_path: Path):
        """
        Parse a single .items file.

        Args:
            file_path: Path to the .items file
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            for match in self.ITEM_PATTERN.finditer(content):
                item_type, name, label, icon, groups, channel = match.groups()

                # Skip if line is commented out
                line_start = content.rfind('\n', 0, match.start()) + 1
                line_before_item = content[line_start:match.start()]
                if line_before_item.strip().startswith('//'):
                    continue

                self.items[name] = {
                    'type': item_type,
                    'label': label or '',
                    'icon': icon or '',
                    'groups': [g.strip() for g in groups.split(',')] if groups else [],
                    'channel': channel or '',
                    'source_file': file_path.name
                }

        except Exception as e:
            print(f"[ERROR] Failed to parse {file_path}: {e}")


class CreatedItemsParser:
    """
    Parses the items_created CSV file from docker execution.
    """

    def __init__(self, csv_file_path: Path):
        """
        Initialize with path to items_created CSV file.

        Args:
            csv_file_path: Path to items_created_<timestamp>.csv
        """
        self.csv_file_path = csv_file_path
        self.items = {}  # {item_name: {type, status, message}}

    def parse_csv(self) -> Dict[str, Dict]:
        """
        Parse the items_created CSV file.

        Returns:
            Dictionary of created items: {item_name: {type, status, message}}
        """
        if not self.csv_file_path.exists():
            print(f"[ERROR] CSV file not found: {self.csv_file_path}")
            return {}

        try:
            with open(self.csv_file_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    name = row.get('Item Name', '')
                    if name:
                        self.items[name] = {
                            'type': row.get('Item Type', ''),
                            'status': row.get('Status', ''),
                            'message': row.get('Message', ''),
                            'timestamp': row.get('Timestamp', '')
                        }

            print(f"[INFO] Parsed {len(self.items)} item(s) from CSV")
            return self.items

        except Exception as e:
            print(f"[ERROR] Failed to parse CSV {self.csv_file_path}: {e}")
            return {}


class PrivacyGuardValidator:
    """
    Validates Privacy Guard experiments by comparing expected items vs created items.
    """

    def __init__(self, dataset_path: str = "PrivacyGuard/OpenHAB_dataset",
                 shared_data_path: str = "shared_data",
                 validation_items_path: str = "validation_expected_items"):
        """
        Initialize the validator.

        Args:
            dataset_path: Path to OpenHAB_dataset folder
            shared_data_path: Path to shared_data folder with execution logs
            validation_items_path: Path to folder with validation CSVs (items used in rules)
        """
        self.dataset_path = Path(dataset_path)
        self.shared_data_path = Path(shared_data_path)
        self.validation_items_path = Path(validation_items_path)
        self.validation_results = []

    def get_execution_folders(self) -> List[Path]:
        """
        Get all execution folders from shared_data.

        Returns:
            List of paths to execution folders
        """
        folders = []
        for item in self.shared_data_path.iterdir():
            if item.is_dir() and not item.name.startswith('.'):
                folders.append(item)

        return sorted(folders, key=lambda f: f.stat().st_mtime)

    def extract_app_name_from_folder(self, folder_name: str) -> str:
        """
        Extract app name from folder name.
        Supports formats:
        - YYYYMMDD_HHMMSS_mode_AppName (new format with experiment mode)
        - YYYYMMDD_HHMMSS_AppName (legacy format without mode)

        Args:
            folder_name: Name of the execution folder

        Returns:
            App name or empty string if not found
        """
        # Split by underscore
        parts = folder_name.split('_')

        # New format: YYYYMMDD_HHMMSS_mode_AppName (4+ parts)
        # The app name is everything after the mode (from index 3 onwards)
        if len(parts) >= 4:
            # Parts[0] = date, parts[1] = time, parts[2] = mode, parts[3+] = app name
            return '_'.join(parts[3:])

        # Legacy format: YYYYMMDD_HHMMSS_AppName (3 parts)
        # The app name is everything after the timestamp
        elif len(parts) == 3:
            return parts[2]

        return ""

    def extract_experiment_mode_from_folder(self, folder_name: str, execution_folder: Path) -> str:
        """
        Extract experiment mode from folder name or summary CSV.
        Supports formats:
        - YYYYMMDD_HHMMSS_mode_AppName (new format - extracts from folder name)
        - YYYYMMDD_HHMMSS_AppName (legacy format - reads from summary.csv)

        Args:
            folder_name: Name of the execution folder
            execution_folder: Path to execution folder

        Returns:
            Experiment mode ('regex', 'gemini', or 'unknown')
        """
        # Try to extract from folder name first (new format)
        parts = folder_name.split('_')

        # New format: YYYYMMDD_HHMMSS_mode_AppName (4+ parts)
        if len(parts) >= 4:
            # Parts[2] is the mode
            mode = parts[2].lower()
            if mode in ['regex', 'gemini']:
                return mode

        # Fallback: Try to read from summary CSV (for legacy format or verification)
        summary_csv = None
        for file in execution_folder.glob("summary_*.csv"):
            summary_csv = file
            break

        if summary_csv:
            try:
                with open(summary_csv, 'r', encoding='utf-8') as f:
                    reader = csv.reader(f)
                    for row in reader:
                        if len(row) >= 2 and row[0].strip().lower() == 'experiment mode':
                            return row[1].strip().lower()
            except Exception as e:
                print(f"[WARN] Could not read experiment mode from {summary_csv}: {e}")

        return "unknown"

    def load_expected_items_from_validation_csv(self, app_name: str):
        """
        Load expected items from validation CSV if it exists.
        These CSVs contain only items that are used in rules files.

        Args:
            app_name: Name of the app

        Returns:
            Dictionary of expected items if CSV found (may be empty dict if no items used in rules)
            None if CSV not found
        """
        # Find validation CSV for this app
        validation_csv = None
        for file in self.validation_items_path.glob(f"*_itemsvalidation_{app_name}.csv"):
            validation_csv = file
            break

        if not validation_csv or not validation_csv.exists():
            return None  # CSV not found - return None

        print(f"[INFO] Using validation CSV: {validation_csv.name}")

        items = {}
        try:
            with open(validation_csv, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    name = row.get('Item Name', '')
                    if name:
                        items[name] = {
                            'type': row.get('Type', ''),
                            'label': row.get('Label', ''),
                            'bindings': row.get('Bindings', '').split(', ') if row.get('Bindings') else [],
                            'source_file': row.get('Source File', '')
                        }
        except Exception as e:
            print(f"[ERROR] Failed to load validation CSV: {e}")
            return None

        print(f"[INFO] Loaded {len(items)} expected item(s) from validation CSV")
        if len(items) == 0:
            print(f"[INFO] Rules do not use any items - expecting 0 items to be created")
        return items  # Return dict (may be empty if no items used in rules)

    def calculate_regex_experiment_time(self, execution_folder: Path) -> float:
        """
        Calculate experiment time for regex mode by parsing log file.

        Looks for:
        - Start: timestamp after "--- Cleanup Complete ---"
        - End: timestamp after "All operations complete - going into STAND BY ..."

        Args:
            execution_folder: Path to execution folder

        Returns:
            Time taken in seconds, or None if cannot calculate
        """
        from datetime import datetime

        # Find log file
        log_file = None
        for file in execution_folder.glob("execution_*.log"):
            log_file = file
            break

        if not log_file:
            print(f"[WARN] No log file found for time calculation")
            return None

        try:
            with open(log_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()

            start_time = None
            end_time = None
            import re

            for i, line in enumerate(lines):
                # Look for start marker
                if "Cleanup Complete" in line:
                    # First try to get timestamp from current line
                    match = re.search(r'(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2}:\d{2})', line)
                    if match:
                        start_time = datetime.strptime(f"{match.group(1)} {match.group(2)}", '%Y-%m-%d %H:%M:%S')
                        print(f"[DEBUG] Found start marker at line {i}, timestamp from current line: {start_time}")
                    elif i > 0:
                        # Try previous line (timestamp is usually on the line before the marker)
                        prev_line = lines[i - 1]
                        match = re.search(r'(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2}:\d{2})', prev_line)
                        if match:
                            start_time = datetime.strptime(f"{match.group(1)} {match.group(2)}", '%Y-%m-%d %H:%M:%S')
                            print(f"[DEBUG] Found start marker at line {i}, timestamp from previous line: {start_time}")

                # Look for end marker
                if "All operations complete" in line:
                    # Try to extract timestamp from this line
                    match = re.search(r'(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2}:\d{2})', line)
                    if match:
                        end_time = datetime.strptime(f"{match.group(1)} {match.group(2)}", '%Y-%m-%d %H:%M:%S')
                        print(f"[DEBUG] Found end marker at line {i}, timestamp: {end_time}")

            if start_time and end_time:
                time_diff = (end_time - start_time).total_seconds()
                return time_diff
            else:
                print(f"[WARN] Could not find start/end markers in log file")
                return None

        except Exception as e:
            print(f"[ERROR] Failed to calculate regex time: {e}")
            return None

    def calculate_gemini_experiment_time(self, app_name: str) -> float:
        """
        Calculate experiment time for gemini mode using rule file analysis.

        Formula:
        - Base time: 3 seconds per rule file
        - Character time: 1 second per 65.8 characters across all rules

        Args:
            app_name: Name of the app

        Returns:
            Estimated time in seconds, or None if cannot calculate
        """
        try:
            rules_folder = self.dataset_path / app_name / "rules"

            if not rules_folder.exists():
                print(f"[WARN] Rules folder not found for {app_name}")
                return None

            rule_files = list(rules_folder.glob("*.rules"))
            num_files = len(rule_files)

            # Calculate base time (3 seconds per file)
            base_time = num_files * 3

            # Calculate character time
            total_chars = 0
            for rule_file in rule_files:
                try:
                    with open(rule_file, 'r', encoding='utf-8') as f:
                        content = f.read()
                        total_chars += len(content)
                except Exception as e:
                    print(f"[WARN] Could not read {rule_file.name}: {e}")

            char_time = total_chars / 65.8

            total_time = base_time + char_time

            return total_time

        except Exception as e:
            print(f"[ERROR] Failed to calculate gemini time: {e}")
            return None

    def calculate_gemini_actual_time(self, execution_folder: Path) -> float:
        """
        Calculate actual execution time for gemini mode by parsing log file.

        Looks for:
        - Start: timestamp after "Cleanup Complete"
        - End: timestamp after "All operations complete - going into STAND BY ..."
        - Subtracts any sleep/wait times in between

        Args:
            execution_folder: Path to execution folder

        Returns:
            Actual time taken in seconds (minus sleep times), or None if cannot calculate
        """
        from datetime import datetime
        import re

        # Find log file
        log_file = None
        for file in execution_folder.glob("execution_*.log"):
            log_file = file
            break

        if not log_file:
            print(f"[WARN] No log file found for actual time calculation")
            return None

        try:
            with open(log_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()

            start_time = None
            end_time = None
            total_sleep_seconds = 0
            in_measurement_period = False

            for i, line in enumerate(lines):
                # Look for start marker
                if "Cleanup Complete" in line:
                    # Get timestamp from this line
                    match = re.search(r'(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})', line)
                    if match:
                        start_time = datetime.strptime(match.group(1), '%Y-%m-%d %H:%M:%S')
                        in_measurement_period = True

                # Look for end marker
                if "All operations complete - going into STAND BY" in line:
                    # Get timestamp from this line
                    match = re.search(r'(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})', line)
                    if match:
                        end_time = datetime.strptime(match.group(1), '%Y-%m-%d %H:%M:%S')
                        in_measurement_period = False

                # Look for sleep/wait times during measurement period
                if in_measurement_period:
                    # Match patterns like "sleeping 3 seconds", "waiting 5 seconds", "sleep(10)", etc.
                    sleep_patterns = [
                        r'sleeping\s+(\d+)\s+seconds?',
                        r'waiting\s+(\d+)\s+seconds?',
                        r'sleep\((\d+)\)',
                        r'wait\s+(\d+)\s+seconds?',
                        r'Waiting\s+(\d+)s'
                    ]

                    for pattern in sleep_patterns:
                        match = re.search(pattern, line, re.IGNORECASE)
                        if match:
                            sleep_time = int(match.group(1))
                            total_sleep_seconds += sleep_time
                            break

            if start_time and end_time:
                total_time = (end_time - start_time).total_seconds()
                actual_time = total_time - total_sleep_seconds

                print(f"[DEBUG] Total time: {total_time:.2f}s, Sleep time: {total_sleep_seconds}s, Actual time: {actual_time:.2f}s")

                return actual_time
            else:
                print(f"[WARN] Could not find start/end markers in log file for actual time")
                return None

        except Exception as e:
            print(f"[ERROR] Failed to calculate gemini actual time: {e}")
            import traceback
            traceback.print_exc()
            return None


    def validate_execution(self, execution_folder: Path) -> Dict:
        """
        Validate a single execution folder.

        Args:
            execution_folder: Path to execution folder

        Returns:
            Dictionary with validation results
        """
        folder_name = execution_folder.name
        app_name = self.extract_app_name_from_folder(folder_name)
        experiment_mode = self.extract_experiment_mode_from_folder(folder_name, execution_folder)

        print(f"\n{'='*80}")
        print(f"Validating execution: {folder_name}")
        print(f"App: {app_name}")
        print(f"Mode: {experiment_mode}")
        print(f"{'='*80}\n")

        # Find items_created CSV
        items_csv = None
        for file in execution_folder.glob("items_created_*.csv"):
            items_csv = file
            break

        if not items_csv:
            print(f"[WARN] No items_created CSV found in {folder_name}")
            return None

        # Parse created items
        created_parser = CreatedItemsParser(items_csv)
        created_items = created_parser.parse_csv()

        # Try to load expected items from validation CSV first (items used in rules)
        expected_items = self.load_expected_items_from_validation_csv(app_name)

        # Fallback to parsing all items from .items files ONLY if validation CSV not found (None)
        if expected_items is None:
            print(f"[INFO] No validation CSV found, using all items from .items files")
            app_items_folder = self.dataset_path / app_name / "items"
            expected_parser = ItemsFileParser(app_items_folder)
            expected_items = expected_parser.parse_files()

        # Calculate experiment time based on mode
        experiment_time = None
        actual_time = None
        if experiment_mode == 'regex':
            print(f"[INFO] Calculating regex experiment time from log file...")
            experiment_time = self.calculate_regex_experiment_time(execution_folder)
            if experiment_time:
                print(f"[INFO] Experiment time: {experiment_time:.2f} seconds ({experiment_time/60:.2f} minutes)")
        elif experiment_mode == 'gemini':
            print(f"[INFO] Calculating gemini experiment time from rule analysis...")
            experiment_time = self.calculate_gemini_experiment_time(app_name)
            if experiment_time:
                print(f"[INFO] Estimated experiment time: {experiment_time:.2f} seconds ({experiment_time/60:.2f} minutes)")

            # Calculate actual time for gemini mode
            print(f"[INFO] Calculating actual gemini experiment time from log file...")
            actual_time = self.calculate_gemini_actual_time(execution_folder)
            if actual_time:
                print(f"[INFO] Actual experiment time (minus sleeps): {actual_time:.2f} seconds ({actual_time/60:.2f} minutes)")

        # Compare items
        result = self._compare_items(expected_items, created_items, app_name, folder_name, experiment_mode, experiment_time, actual_time)

        return result

    def validate_execution_verbose(self, execution_folder: Path) -> Dict:
        """
        Validate a single execution folder with VERBOSE logging for testing.
        Shows detailed information about each item comparison.

        Args:
            execution_folder: Path to execution folder

        Returns:
            Dictionary with validation results
        """
        folder_name = execution_folder.name
        app_name = self.extract_app_name_from_folder(folder_name)
        experiment_mode = self.extract_experiment_mode_from_folder(folder_name, execution_folder)

        print(f"\n{'='*80}")
        print(f"Validating execution: {folder_name}")
        print(f"App: {app_name}")
        print(f"Mode: {experiment_mode}")
        print(f"{'='*80}\n")

        # Find items_created CSV
        items_csv = None
        for file in execution_folder.glob("items_created_*.csv"):
            items_csv = file
            break

        if not items_csv:
            print(f"[WARN] No items_created CSV found in {folder_name}")
            return None

        print(f"[VERBOSE] Items CSV: {items_csv.name}")

        # Parse created items
        created_parser = CreatedItemsParser(items_csv)
        created_items = created_parser.parse_csv()

        print(f"[VERBOSE] Created items count: {len(created_items)}")
        print(f"[VERBOSE] Created items: {list(created_items.keys())[:10]}{'...' if len(created_items) > 10 else ''}\n")

        # Try to load expected items from validation CSV first (items used in rules)
        expected_items = self.load_expected_items_from_validation_csv(app_name)

        # Fallback to parsing all items from .items files ONLY if validation CSV not found (None)
        if expected_items is None:
            print(f"[VERBOSE] No validation CSV found, using all items from .items files")
            app_items_folder = self.dataset_path / app_name / "items"
            print(f"[VERBOSE] Looking for items in: {app_items_folder}")

            expected_parser = ItemsFileParser(app_items_folder)
            expected_items = expected_parser.parse_files()

        print(f"[VERBOSE] Expected items count: {len(expected_items)}")
        print(f"[VERBOSE] Expected items: {list(expected_items.keys())[:10]}{'...' if len(expected_items) > 10 else ''}\n")

        # Calculate experiment time based on mode
        experiment_time = None
        actual_time = None
        if experiment_mode == 'regex':
            print(f"[VERBOSE] Calculating regex experiment time from log file...")
            experiment_time = self.calculate_regex_experiment_time(execution_folder)
            if experiment_time:
                print(f"[VERBOSE] Experiment time: {experiment_time:.2f} seconds ({experiment_time/60:.2f} minutes)")
        elif experiment_mode == 'gemini':
            print(f"[VERBOSE] Calculating gemini experiment time from rule analysis...")
            experiment_time = self.calculate_gemini_experiment_time(app_name)
            if experiment_time:
                print(f"[VERBOSE] Estimated experiment time: {experiment_time:.2f} seconds ({experiment_time/60:.2f} minutes)")

            # Calculate actual time for gemini mode
            print(f"[VERBOSE] Calculating actual gemini experiment time from log file...")
            actual_time = self.calculate_gemini_actual_time(execution_folder)
            if actual_time:
                print(f"[VERBOSE] Actual experiment time (minus sleeps): {actual_time:.2f} seconds ({actual_time/60:.2f} minutes)")

        # Compare items with verbose output
        result = self._compare_items_verbose(expected_items, created_items, app_name, folder_name, experiment_mode, experiment_time, actual_time)

        return result

    def _compare_items(self, expected_items: Dict, created_items: Dict, app_name: str, folder_name: str, experiment_mode: str, experiment_time: float = None, actual_time: float = None) -> Dict:
        """
        Compare expected items with created items.

        Args:
            expected_items: Items from .items files
            created_items: Items from execution CSV
            app_name: Name of the app
            folder_name: Name of execution folder
            experiment_mode: Experiment mode (regex, gemini, or unknown)
            experiment_time: Time taken for experiment in seconds (optional)
            actual_time: Actual execution time minus sleep times (optional, gemini only)

        Returns:
            Dictionary with comparison results
        """
        expected_names = set(expected_items.keys())
        created_names = set(created_items.keys())

        # Categorize items
        correctly_created = set()
        misconfigured = {}
        missing = set()
        extra = created_names - expected_names

        # Check each expected item
        for name in expected_names:
            if name in created_items:
                expected = expected_items[name]
                created = created_items[name]

                # Compare types (normalize for comparison)
                expected_type = self._normalize_type(expected['type'])
                created_type = self._normalize_type(created['type'])

                if expected_type == created_type:
                    correctly_created.add(name)
                else:
                    misconfigured[name] = {
                        'expected_type': expected['type'],
                        'created_type': created['type'],
                        'reason': 'Type mismatch'
                    }
            else:
                missing.add(name)

        # Calculate statistics
        total_expected = len(expected_names)
        total_created = len(created_names)
        correct_count = len(correctly_created)
        misconfigured_count = len(misconfigured)
        missing_count = len(missing)
        extra_count = len(extra)

        accuracy = (correct_count / total_expected * 100) if total_expected > 0 else 0

        result = {
            'app_name': app_name,
            'folder_name': folder_name,
            'experiment_mode': experiment_mode,
            'experiment_time_seconds': experiment_time,
            'actual_time_seconds': actual_time,
            'total_expected': total_expected,
            'total_created': total_created,
            'correctly_created': correct_count,
            'misconfigured': misconfigured_count,
            'missing': missing_count,
            'extra': extra_count,
            'accuracy': accuracy,
            'correctly_created_items': list(correctly_created),
            'misconfigured_items': misconfigured,
            'missing_items': list(missing),
            'extra_items': list(extra),
            'expected_items_details': expected_items,
            'created_items_details': created_items
        }

        # Print summary
        print(f"\n[SUMMARY]")
        print(f"  Expected items: {total_expected}")
        print(f"  Created items: {total_created}")
        print(f"  Correctly created: {correct_count} ({accuracy:.2f}%)")
        print(f"  Misconfigured: {misconfigured_count}")
        if experiment_time:
            print(f"  Experiment time: {experiment_time:.2f}s ({experiment_time/60:.2f}m)")
        if actual_time:
            print(f"  Actual time (gemini): {actual_time:.2f}s ({actual_time/60:.2f}m)")
        print(f"  Missing: {missing_count}")
        print(f"  Extra: {extra_count}")

        return result

    def _compare_items_verbose(self, expected_items: Dict, created_items: Dict, app_name: str, folder_name: str, experiment_mode: str, experiment_time: float = None, actual_time: float = None) -> Dict:
        """
        Compare expected items with created items WITH VERBOSE LOGGING.
        Shows detailed information about each categorization decision.

        Args:
            expected_items: Items from .items files
            created_items: Items from execution CSV
            app_name: Name of the app
            folder_name: Name of execution folder
            experiment_mode: Experiment mode (regex, gemini, or unknown)

        Returns:
            Dictionary with comparison results
        """
        print(f"\n{'~'*80}")
        print(f"DETAILED ITEM COMPARISON")
        print(f"{'~'*80}\n")

        expected_names = set(expected_items.keys())
        created_names = set(created_items.keys())

        # Categorize items
        correctly_created = set()
        misconfigured = {}
        missing = set()
        extra = created_names - expected_names

        print(f"[VERBOSE] Total expected items: {len(expected_names)}")
        print(f"[VERBOSE] Total created items: {len(created_names)}")
        print(f"[VERBOSE] Items only in expected (potential missing): {len(expected_names - created_names)}")
        print(f"[VERBOSE] Items only in created (extra): {len(extra)}\n")

        # Check each expected item
        print(f"{'='*80}")
        print(f"CHECKING EACH EXPECTED ITEM")
        print(f"{'='*80}\n")

        for idx, name in enumerate(expected_names, 1):
            expected = expected_items[name]
            expected_type = self._normalize_type(expected['type'])

            print(f"[{idx}/{len(expected_names)}] Item: {name}")
            print(f"    Expected Type: {expected['type']} (normalized: {expected_type})")

            if name in created_items:
                created = created_items[name]
                created_type = self._normalize_type(created['type'])

                print(f"    Created Type:  {created['type']} (normalized: {created_type})")
                print(f"    Status: {created.get('status', 'N/A')}")

                if expected_type == created_type:
                    correctly_created.add(name)
                    print(f"    ✓ MATCH - Correctly created")
                else:
                    misconfigured[name] = {
                        'expected_type': expected['type'],
                        'created_type': created['type'],
                        'reason': 'Type mismatch'
                    }
                    print(f"    ✗ MISMATCH - Type mismatch")
                    print(f"       Expected: {expected_type}, Got: {created_type}")
            else:
                missing.add(name)
                print(f"    ✗ MISSING - Not created")

            print()

        # Show extra items
        if extra:
            print(f"{'='*80}")
            print(f"EXTRA ITEMS (Created but not in expected)")
            print(f"{'='*80}\n")

            for idx, name in enumerate(extra, 1):
                created = created_items.get(name, {})
                print(f"[{idx}/{len(extra)}] Item: {name}")
                print(f"    Created Type: {created.get('type', 'N/A')}")
                print(f"    Status: {created.get('status', 'N/A')}")
                print()

        # Calculate statistics
        total_expected = len(expected_names)
        total_created = len(created_names)
        correct_count = len(correctly_created)
        misconfigured_count = len(misconfigured)
        missing_count = len(missing)
        extra_count = len(extra)

        accuracy = (correct_count / total_expected * 100) if total_expected > 0 else 0

        result = {
            'app_name': app_name,
            'folder_name': folder_name,
            'experiment_mode': experiment_mode,
            'experiment_time_seconds': experiment_time,
            'actual_time_seconds': actual_time,
            'total_expected': total_expected,
            'total_created': total_created,
            'correctly_created': correct_count,
            'misconfigured': misconfigured_count,
            'missing': missing_count,
            'extra': extra_count,
            'accuracy': accuracy,
            'correctly_created_items': list(correctly_created),
            'misconfigured_items': misconfigured,
            'missing_items': list(missing),
            'extra_items': list(extra),
            'expected_items_details': expected_items,
            'created_items_details': created_items
        }

        # Print summary
        print(f"\n{'='*80}")
        print(f"SUMMARY")
        print(f"{'='*80}")
        print(f"  Expected items: {total_expected}")
        print(f"  Created items: {total_created}")
        print(f"  Correctly created: {correct_count} ({accuracy:.2f}%)")
        print(f"  Misconfigured: {misconfigured_count}")
        if experiment_time:
            print(f"  Experiment time: {experiment_time:.2f}s ({experiment_time/60:.2f}m)")
        if actual_time:
            print(f"  Actual time (gemini): {actual_time:.2f}s ({actual_time/60:.2f}m)")
        print(f"  Missing: {missing_count}")
        print(f"  Extra: {extra_count}")
        print(f"{'='*80}\n")

        return result

    def _normalize_type(self, item_type: str) -> str:
        """
        Normalize item type for comparison.

        Args:
            item_type: Item type string

        Returns:
            Normalized type
        """
        # Handle Number with dimension (e.g., "Number:Temperature" -> "Number")
        if ':' in item_type:
            return item_type.split(':')[0]
        return item_type

    def validate_all_executions(self, mode: str = None) -> List[Dict]:
        """
        Validate all execution folders.

        Args:
            mode: Optional mode filter ('regex' or 'gemini'). If None, validates all modes.

        Returns:
            List of validation results
        """
        execution_folders = self.get_execution_folders()

        print(f"\n{'#'*80}")
        print(f"# PRIVACY GUARD VALIDATION")
        print(f"# Found {len(execution_folders)} execution folder(s)")
        if mode:
            print(f"# Mode filter: {mode.upper()} only")
        print(f"{'#'*80}\n")

        results = []
        for folder in execution_folders:
            # Filter by mode if specified
            if mode:
                folder_mode = self.extract_experiment_mode_from_folder(folder.name, folder)
                if folder_mode != mode.lower():
                    continue

            result = self.validate_execution(folder)
            if result:
                results.append(result)

        self.validation_results = results
        return results

    def export_validation_results(self, output_file: str = "validation_results.csv"):
        """
        Export validation results to CSV.

        Args:
            output_file: Path to output CSV file
        """
        if not self.validation_results:
            print("[WARN] No validation results to export")
            return

        output_path = Path(output_file)

        try:
            with open(output_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)

                # Write header
                writer.writerow([
                    'App Name',
                    'Experiment Mode',
                    'Execution Folder',
                    'Total Expected',
                    'Total Created',
                    'Correctly Created',
                    'Misconfigured',
                    'Missing',
                    'Extra',
                    'Accuracy (%)',
                    'Time (seconds)',
                    'Time (minutes)',
                    'Actual Time (seconds)'
                ])

                # Write data
                for result in self.validation_results:
                    time_seconds = result.get('experiment_time_seconds')
                    time_minutes = f"{time_seconds/60:.2f}" if time_seconds else "N/A"
                    time_seconds_str = f"{time_seconds:.2f}" if time_seconds else "N/A"

                    # Actual time only for Gemini mode
                    actual_time_seconds = result.get('actual_time_seconds')
                    actual_time_str = f"{actual_time_seconds:.2f}" if actual_time_seconds else "N/A"

                    writer.writerow([
                        result['app_name'],
                        result['experiment_mode'],
                        result['folder_name'],
                        result['total_expected'],
                        result['total_created'],
                        result['correctly_created'],
                        result['misconfigured'],
                        result['missing'],
                        result['extra'],
                        f"{result['accuracy']:.2f}",
                        time_seconds_str,
                        time_minutes,
                        actual_time_str
                    ])

            print(f"\n[SUCCESS] Validation results exported to: {output_path}")

        except Exception as e:
            print(f"[ERROR] Failed to export validation results: {e}")

    def export_detailed_results(self, output_folder: str = "validation_details"):
        """
        Export detailed validation results (one CSV per execution).

        Args:
            output_folder: Folder to store detailed CSV files
        """
        if not self.validation_results:
            print("[WARN] No validation results to export")
            return

        output_path = Path(output_folder)
        output_path.mkdir(exist_ok=True)

        for result in self.validation_results:
            filename = f"{result['folder_name']}_validation.csv"
            file_path = output_path / filename

            try:
                with open(file_path, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)

                    # Summary section
                    writer.writerow(['SUMMARY'])
                    writer.writerow(['App Name', result['app_name']])
                    writer.writerow(['Experiment Mode', result['experiment_mode']])
                    writer.writerow(['Execution Folder', result['folder_name']])
                    writer.writerow(['Total Expected', result['total_expected']])
                    writer.writerow(['Total Created', result['total_created']])
                    writer.writerow(['Correctly Created', result['correctly_created']])
                    writer.writerow(['Misconfigured', result['misconfigured']])
                    writer.writerow(['Missing', result['missing']])
                    writer.writerow(['Extra', result['extra']])
                    writer.writerow(['Accuracy (%)', f"{result['accuracy']:.2f}"])
                    writer.writerow([])

                    # Correctly created items
                    writer.writerow(['CORRECTLY CREATED ITEMS'])
                    writer.writerow(['Item Name', 'Type', 'Label'])
                    for item_name in result['correctly_created_items']:
                        expected = result['expected_items_details'].get(item_name, {})
                        writer.writerow([
                            item_name,
                            expected.get('type', ''),
                            expected.get('label', '')
                        ])
                    writer.writerow([])

                    # Misconfigured items
                    writer.writerow(['MISCONFIGURED ITEMS'])
                    writer.writerow(['Item Name', 'Expected Type', 'Created Type', 'Reason'])
                    for item_name, details in result['misconfigured_items'].items():
                        writer.writerow([
                            item_name,
                            details['expected_type'],
                            details['created_type'],
                            details['reason']
                        ])
                    writer.writerow([])

                    # Missing items
                    writer.writerow(['MISSING ITEMS (Expected but not created)'])
                    writer.writerow(['Item Name', 'Expected Type', 'Label'])
                    for item_name in result['missing_items']:
                        expected = result['expected_items_details'].get(item_name, {})
                        writer.writerow([
                            item_name,
                            expected.get('type', ''),
                            expected.get('label', '')
                        ])
                    writer.writerow([])

                    # Extra items
                    writer.writerow(['EXTRA ITEMS (Created but not expected)'])
                    writer.writerow(['Item Name', 'Type', 'Status'])
                    for item_name in result['extra_items']:
                        created = result['created_items_details'].get(item_name, {})
                        writer.writerow([
                            item_name,
                            created.get('type', ''),
                            created.get('status', '')
                        ])

                print(f"[INFO] Detailed validation saved to: {file_path}")

            except Exception as e:
                print(f"[ERROR] Failed to export detailed results for {result['folder_name']}: {e}")

        print(f"\n[SUCCESS] All detailed results exported to: {output_path}")

    def get_mode_comparison(self) -> Dict[str, Dict]:
        """
        Get comparison statistics grouped by experiment mode.

        Returns:
            Dictionary with statistics per mode: {mode: {stats}}
        """
        mode_stats = {}

        for result in self.validation_results:
            mode = result['experiment_mode']

            if mode not in mode_stats:
                mode_stats[mode] = {
                    'count': 0,
                    'total_expected': 0,
                    'total_created': 0,
                    'total_correct': 0,
                    'total_misconfigured': 0,
                    'total_missing': 0,
                    'total_extra': 0,
                    'total_time': 0.0,
                    'total_actual_time': 0.0,
                    'experiments_with_time': 0,
                    'experiments_with_actual_time': 0
                }

            stats = mode_stats[mode]
            stats['count'] += 1
            stats['total_expected'] += result['total_expected']
            stats['total_created'] += result['total_created']
            stats['total_correct'] += result['correctly_created']
            stats['total_misconfigured'] += result['misconfigured']
            stats['total_missing'] += result['missing']
            stats['total_extra'] += result['extra']

            # Track time statistics
            exp_time = result.get('experiment_time_seconds')
            if exp_time:
                stats['total_time'] += exp_time
                stats['experiments_with_time'] += 1

            actual_time = result.get('actual_time_seconds')
            if actual_time:
                stats['total_actual_time'] += actual_time
                stats['experiments_with_actual_time'] += 1

        # Calculate accuracy and average time for each mode
        for mode, stats in mode_stats.items():
            if stats['total_expected'] > 0:
                stats['accuracy'] = (stats['total_correct'] / stats['total_expected']) * 100
            else:
                stats['accuracy'] = 0.0

            # Calculate average times
            if stats['experiments_with_time'] > 0:
                stats['average_time'] = stats['total_time'] / stats['experiments_with_time']
            else:
                stats['average_time'] = None

            if stats['experiments_with_actual_time'] > 0:
                stats['average_actual_time'] = stats['total_actual_time'] / stats['experiments_with_actual_time']
            else:
                stats['average_actual_time'] = None

        return mode_stats

    def print_mode_comparison(self):
        """
        Print comparison between different experiment modes.
        """
        mode_stats = self.get_mode_comparison()

        if not mode_stats:
            return

        print(f"\n{'='*80}")
        print(f"MODE COMPARISON")
        print(f"{'='*80}\n")

        for mode, stats in sorted(mode_stats.items()):
            print(f"Mode: {mode.upper()}")
            print(f"  Executions: {stats['count']}")
            print(f"  Total expected items: {stats['total_expected']}")
            print(f"  Total created items: {stats['total_created']}")
            print(f"  Correctly created: {stats['total_correct']} ({stats['accuracy']:.2f}%)")
            print(f"  Misconfigured: {stats['total_misconfigured']}")
            print(f"  Missing: {stats['total_missing']}")
            print(f"  Extra: {stats['total_extra']}")

            # Display time statistics
            if stats['average_time']:
                print(f"  Total time: {stats['total_time']:.2f}s ({stats['total_time']/60:.2f}m)")
                print(f"  Average time: {stats['average_time']:.2f}s ({stats['average_time']/60:.2f}m)")

            if stats['average_actual_time']:
                print(f"  Total actual time: {stats['total_actual_time']:.2f}s ({stats['total_actual_time']/60:.2f}m)")
                print(f"  Average actual time: {stats['average_actual_time']:.2f}s ({stats['average_actual_time']/60:.2f}m)")

            print()

        # If we have both regex and gemini, show comparison
        if 'regex' in mode_stats and 'gemini' in mode_stats:
            regex_acc = mode_stats['regex']['accuracy']
            gemini_acc = mode_stats['gemini']['accuracy']
            diff = gemini_acc - regex_acc

            print(f"{'='*80}")
            if diff > 0:
                print(f"✓ Gemini mode is {diff:.2f}% more accurate than regex mode")
            elif diff < 0:
                print(f"✓ Regex mode is {abs(diff):.2f}% more accurate than gemini mode")
            else:
                print(f"✓ Both modes have equal accuracy")
            print(f"{'='*80}\n")


def test_validation_first_experiment(app_name: str = None, mode: str = None):
    """
    Test validation on the first (or specified) regex and gemini experiments.
    Provides comprehensive logging for debugging and algorithm improvement.

    Args:
        app_name: Optional specific app name to test. If None, uses first regex/gemini experiments found.
        mode: Optional mode to validate ('regex' or 'gemini'). If None, validates both modes.
    """
    if app_name:
        print(f"\n{'#'*80}")
        print(f"# TEST MODE: Validating App '{app_name}' (Regex & Gemini)")
        if mode:
            print(f"# Mode: {mode.upper()} only")
        print(f"{'#'*80}\n")
    else:
        print(f"\n{'#'*80}")
        print(f"# TEST MODE: Validating First Regex & Gemini Experiments Only")
        if mode:
            print(f"# Mode: {mode.upper()} only")
        print(f"{'#'*80}\n")

    try:
        validator = PrivacyGuardValidator()
        execution_folders = validator.get_execution_folders()

        if not execution_folders:
            print("[ERROR] No execution folders found in shared_data/")
            return

        print(f"[INFO] Found {len(execution_folders)} total execution folder(s)")

        if app_name:
            print(f"[INFO] Looking for experiments for app: {app_name}...\n")
        else:
            print(f"[INFO] Looking for first regex and gemini experiments...\n")

        # Find first regex and first gemini experiments (optionally filtered by app name and mode)
        first_regex = None
        first_gemini = None

        for folder in execution_folders:
            folder_name = folder.name
            folder_mode = validator.extract_experiment_mode_from_folder(folder_name, folder)

            # If mode filter is specified, skip folders that don't match
            if mode and folder_mode != mode.lower():
                continue

            # Extract app name from folder name
            # Format: YYYYMMDD_HHMMSS_<mode>_<app_name>
            parts = folder_name.split('_')
            if len(parts) >= 4:
                # App name is everything after timestamp (date + time) and mode
                # parts[0] = YYYYMMDD, parts[1] = HHMMSS, parts[2] = mode, parts[3:] = app_name
                folder_app_name = '_'.join(parts[3:])

                # If app_name is specified, filter by it
                if app_name and folder_app_name != app_name:
                    continue

            if folder_mode == 'regex' and first_regex is None:
                first_regex = folder
                print(f"[FOUND] {'First ' if not app_name else ''}regex experiment: {folder_name}")
            elif folder_mode == 'gemini' and first_gemini is None:
                first_gemini = folder
                print(f"[FOUND] {'First ' if not app_name else ''}gemini experiment: {folder_name}")

            # If mode is specified, we only need one experiment
            if mode:
                if (mode.lower() == 'regex' and first_regex) or (mode.lower() == 'gemini' and first_gemini):
                    break
            elif first_regex and first_gemini:
                break

        if not first_regex and not first_gemini:
            if app_name and mode:
                print(f"[ERROR] No {mode} experiments found for app '{app_name}'")
            elif app_name:
                print(f"[ERROR] No regex or gemini experiments found for app '{app_name}'")
            elif mode:
                print(f"[ERROR] No {mode} experiments found")
            else:
                print("[ERROR] No regex or gemini experiments found")
            return

        print(f"\n{'='*80}")
        print(f"VALIDATION TEST RESULTS")
        print(f"{'='*80}\n")

        results = []

        # Validate first regex experiment
        if first_regex:
            print(f"\n{'*'*80}")
            print(f"* TESTING REGEX MODE")
            print(f"{'*'*80}\n")
            result = validator.validate_execution_verbose(first_regex)
            if result:
                results.append(result)

        # Validate first gemini experiment
        if first_gemini:
            print(f"\n{'*'*80}")
            print(f"* TESTING GEMINI MODE")
            print(f"{'*'*80}\n")
            result = validator.validate_execution_verbose(first_gemini)
            if result:
                results.append(result)

        # Compare the two modes
        if len(results) == 2:
            print(f"\n{'='*80}")
            print(f"COMPARISON: REGEX vs GEMINI")
            print(f"{'='*80}\n")

            regex_result = results[0] if results[0]['experiment_mode'] == 'regex' else results[1]
            gemini_result = results[1] if results[1]['experiment_mode'] == 'gemini' else results[0]

            print(f"{'Metric':<30} {'Regex':<15} {'Gemini':<15} {'Difference':<15}")
            print(f"{'-'*75}")

            metrics = [
                ('Expected Items', 'total_expected', 'total_expected'),
                ('Created Items', 'total_created', 'total_created'),
                ('Correctly Created', 'correctly_created', 'correctly_created'),
                ('Misconfigured', 'misconfigured', 'misconfigured'),
                ('Missing', 'missing', 'missing'),
                ('Extra', 'extra', 'extra'),
                ('Accuracy (%)', 'accuracy', 'accuracy'),
            ]

            for label, regex_key, gemini_key in metrics:
                regex_val = regex_result[regex_key]
                gemini_val = gemini_result[gemini_key]

                if isinstance(regex_val, float):
                    diff = gemini_val - regex_val
                    print(f"{label:<30} {regex_val:<15.2f} {gemini_val:<15.2f} {diff:+.2f}")
                else:
                    diff = gemini_val - regex_val
                    print(f"{label:<30} {regex_val:<15} {gemini_val:<15} {diff:+d}")

            print(f"\n{'='*80}")
            accuracy_diff = gemini_result['accuracy'] - regex_result['accuracy']
            if accuracy_diff > 0:
                print(f"✓ Gemini is {accuracy_diff:.2f}% more accurate")
            elif accuracy_diff < 0:
                print(f"✓ Regex is {abs(accuracy_diff):.2f}% more accurate")
            else:
                print(f"✓ Both modes have equal accuracy")
            print(f"{'='*80}\n")

        # Export test results
        if results:
            validator.validation_results = results

            print(f"\n[INFO] Exporting test validation results...")
            validator.export_validation_results("test_validation_results.csv")
            validator.export_detailed_results("test_validation_details")
            print(f"[SUCCESS] Test results exported!\n")

    except Exception as e:
        print(f"[ERROR] Test validation failed: {e}")
        import traceback
        traceback.print_exc()


def validate_failed_experiments(experiments_file: str, mode: str = None):
    """
    Validate only experiments listed in a text file.

    The text file should contain one experiment name per line.
    Format: <app_name>_<mode> (e.g., "fully_gemini", "MyApp_regex")

    Args:
        experiments_file: Path to text file containing experiment names to validate
        mode: Optional mode filter ('regex' or 'gemini'). If None, validates both modes per experiment.
    """
    print(f"\n{'#'*80}")
    print(f"# VALIDATE FAILED: Validating Experiments from File")
    print(f"{'#'*80}\n")

    try:
        # Read experiments file
        file_path = Path(experiments_file)
        if not file_path.exists():
            print(f"[ERROR] Experiments file not found: {experiments_file}")
            return

        print(f"[INFO] Reading experiments from: {experiments_file}")

        experiments_list = []
        with open(file_path, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):  # Skip empty lines and comments
                    experiments_list.append(line)

        if not experiments_list:
            print("[ERROR] No experiments found in file")
            return

        print(f"[INFO] Found {len(experiments_list)} experiment(s) to validate\n")

        # Parse each experiment to extract app name and mode
        experiments_to_validate = []
        for experiment_name in experiments_list:
            # Format: <app_name>_<mode>
            # Mode is the last word after the last underscore
            parts = experiment_name.rsplit('_', 1)

            if len(parts) == 2:
                app_name = parts[0]
                exp_mode = parts[1].lower()

                if exp_mode in ['regex', 'gemini']:
                    # If mode filter is specified, only validate matching modes
                    if mode is None or exp_mode == mode.lower():
                        experiments_to_validate.append((app_name, exp_mode))
                        print(f"  • {app_name} (mode: {exp_mode})")
                    else:
                        print(f"  [SKIP] {experiment_name}: mode filter '{mode}' doesn't match")
                else:
                    print(f"  [WARN] Skipping '{experiment_name}': unknown mode '{exp_mode}'")
            else:
                print(f"  [WARN] Skipping '{experiment_name}': cannot parse format")

        if not experiments_to_validate:
            print("\n[ERROR] No valid experiments to validate")
            return

        print(f"\n[INFO] Will validate {len(experiments_to_validate)} experiment(s)\n")

        # Initialize validator
        validator = PrivacyGuardValidator()
        execution_folders = validator.get_execution_folders()

        if not execution_folders:
            print("[ERROR] No execution folders found in shared_data/")
            return

        # Find execution folders matching the experiments to validate
        results = []
        not_found = []

        for app_name, exp_mode in experiments_to_validate:
            print(f"\n{'='*80}")
            print(f"# Validating: {app_name} - {exp_mode.upper()} mode")
            print(f"{'='*80}\n")

            # Find matching execution folder
            # Pattern: YYYYMMDD_HHMMSS_<mode>_<app_name>
            # Example: 20260120_213647_gemini_fully
            matching_folders = []
            for folder in execution_folders:
                folder_parts = folder.name.split('_')
                if len(folder_parts) >= 4:
                    # folder_parts[0] = YYYYMMDD (date)
                    # folder_parts[1] = HHMMSS (time)
                    # folder_parts[2] = mode (regex or gemini)
                    # folder_parts[3:] = app_name (may contain underscores)
                    folder_mode = folder_parts[2]
                    folder_app = '_'.join(folder_parts[3:])  # Rejoin in case app name has underscores

                    if folder_mode == exp_mode and folder_app == app_name:
                        matching_folders.append(folder)

            if not matching_folders:
                print(f"[WARN] No execution folder found for {app_name}_{exp_mode}")
                not_found.append(f"{app_name}_{exp_mode}")
                continue

            # Use the most recent folder if multiple exist
            target_folder = max(matching_folders, key=lambda f: f.stat().st_mtime)
            print(f"[INFO] Found execution folder: {target_folder.name}")

            # Validate this execution
            result = validator.validate_execution(target_folder)
            if result:
                results.append(result)
                print(f"[SUCCESS] Validation completed for {app_name}_{exp_mode}")
            else:
                print(f"[WARN] Validation returned no results for {app_name}_{exp_mode}")

        # Print summary
        print(f"\n{'='*80}")
        print(f"VALIDATION SUMMARY")
        print(f"{'='*80}")
        print(f"Total experiments to validate: {len(experiments_to_validate)}")
        print(f"Successfully validated: {len(results)}")
        print(f"Not found: {len(not_found)}")

        if not_found:
            print(f"\nExperiments not found in shared_data/:")
            for exp in not_found:
                print(f"  ✗ {exp}")

        # Export results if any were validated
        if results:
            validator.validation_results = results

            print(f"\n[INFO] Exporting validation results...")
            validator.export_validation_results("failed_validation_results.csv")
            validator.export_detailed_results("failed_validation_details")
            print(f"[SUCCESS] Results exported to failed_validation_results.csv and failed_validation_details/")

            # Print overall statistics
            print(f"\n{'='*80}")
            print(f"OVERALL STATISTICS")
            print(f"{'='*80}")

            total_expected = sum(r['total_expected'] for r in results)
            total_created = sum(r['total_created'] for r in results)
            total_correct = sum(r['correctly_created'] for r in results)
            total_misconfigured = sum(r['misconfigured'] for r in results)
            total_missing = sum(r['missing'] for r in results)
            total_extra = sum(r['extra'] for r in results)

            overall_accuracy = (total_correct / total_expected * 100) if total_expected > 0 else 0

            print(f"Total executions validated: {len(results)}")
            print(f"Total expected items: {total_expected}")
            print(f"Total created items: {total_created}")
            print(f"Correctly created: {total_correct} ({overall_accuracy:.2f}%)")
            print(f"Misconfigured: {total_misconfigured}")
            print(f"Missing: {total_missing}")
            print(f"Extra: {total_extra}")
            print(f"{'='*80}")
        else:
            print(f"\n[WARN] No results to export")

        print(f"\n{'='*80}")
        print(f"VALIDATE FAILED COMPLETE")
        print(f"{'='*80}\n")

    except Exception as e:
        print(f"[ERROR] Validation failed: {e}")
        import traceback
        traceback.print_exc()


def main(mode: str = None):
    """
    Main entry point for validation.

    Args:
        mode: Optional mode filter ('regex' or 'gemini'). If None, validates all modes.
    """
    try:
        validator = PrivacyGuardValidator()
        results = validator.validate_all_executions(mode)

        if results:
            # Export summary results
            validator.export_validation_results("validation_results.csv")

            # Export detailed results
            validator.export_detailed_results("validation_details")

            # Print mode comparison
            validator.print_mode_comparison()

            # Print overall statistics
            print(f"\n{'='*80}")
            print(f"OVERALL STATISTICS")
            print(f"{'='*80}")

            total_expected = sum(r['total_expected'] for r in results)
            total_created = sum(r['total_created'] for r in results)
            total_correct = sum(r['correctly_created'] for r in results)
            total_misconfigured = sum(r['misconfigured'] for r in results)
            total_missing = sum(r['missing'] for r in results)
            total_extra = sum(r['extra'] for r in results)

            overall_accuracy = (total_correct / total_expected * 100) if total_expected > 0 else 0

            print(f"Total executions validated: {len(results)}")
            print(f"Total expected items: {total_expected}")
            print(f"Total created items: {total_created}")
            print(f"Total correctly created: {total_correct} ({overall_accuracy:.2f}%)")
            print(f"Total misconfigured: {total_misconfigured}")
            print(f"Total missing: {total_missing}")
            print(f"Total extra: {total_extra}")
            print(f"{'='*80}\n")
        else:
            print("[WARN] No validation results to display")

    except Exception as e:
        print(f"[ERROR] Validation failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    import sys

    # Parse mode option if provided
    mode = None
    args = sys.argv[1:]  # All arguments except script name

    # Check for --mode or -m flag
    if '--mode' in args:
        mode_index = args.index('--mode')
        if mode_index + 1 < len(args):
            mode = args[mode_index + 1]
            # Remove --mode and its value from args
            args.pop(mode_index)  # Remove --mode
            args.pop(mode_index)  # Remove mode value
    elif '-m' in args:
        mode_index = args.index('-m')
        if mode_index + 1 < len(args):
            mode = args[mode_index + 1]
            # Remove -m and its value from args
            args.pop(mode_index)  # Remove -m
            args.pop(mode_index)  # Remove mode value

    # Check if test mode is requested
    if len(args) > 0 and args[0] in ['--test', '-t', 'test']:
        # Check if optional app name is provided
        app_name = args[1] if len(args) > 1 else None
        test_validation_first_experiment(app_name, mode)
    # Check if validate-failed mode is requested
    elif len(args) > 1 and args[0] in ['--validate-failed', '-v', 'validate-failed']:
        experiments_file = args[1]
        validate_failed_experiments(experiments_file, mode)
    else:
        main(mode)

