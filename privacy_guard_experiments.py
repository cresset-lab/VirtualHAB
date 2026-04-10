"""
Privacy Guard Experiments

Runs experiments on each app in the OpenHAB_dataset folder.
Each app consists of an items folder and a rules folder.
The script runs docker containers for each app and waits for completion.

Usage:
    python privacy_guard_experiments.py                          # Run all apps in both modes
    python privacy_guard_experiments.py --mode regex             # Run all apps in regex mode only
    python privacy_guard_experiments.py --mode gemini            # Run all apps in gemini mode only
    python privacy_guard_experiments.py --head 10                # Run first 10 apps only
    python privacy_guard_experiments.py --head 5 --mode regex    # Run first 5 apps in regex mode only
    python privacy_guard_experiments.py --test                   # Test mode: run first app only
    python privacy_guard_experiments.py --test <app_name>        # Test mode: run specific app
    python privacy_guard_experiments.py --test <app> --mode regex # Test specific app in regex mode only
    python privacy_guard_experiments.py --rerun <file.txt>       # Rerun experiments from file
    python privacy_guard_experiments.py --rerun <file.txt> --ignore-cache  # Rerun without using cache

    # Short flags:
    python privacy_guard_experiments.py -t                       # Test mode (short flag)
    python privacy_guard_experiments.py -t <app_name>            # Test specific app (short flag)
    python privacy_guard_experiments.py -m regex                 # Mode flag (short)
    python privacy_guard_experiments.py -h 10                    # Head flag (short) - first 10 apps
    python privacy_guard_experiments.py -r <file.txt>            # Rerun mode (short flag)

Mode Option:
    When using --mode or -m flag, only the specified mode will be run.
    - Valid values: 'regex' or 'gemini'
    - If not specified: both modes are run
    - Works with all other options (test, rerun, etc.)

    Examples:
    - python privacy_guard_experiments.py --mode regex           # All apps, regex only
    - python privacy_guard_experiments.py -t MyApp -m gemini     # Test MyApp with gemini only

Head Option:
    When using --head or -h flag with a number, only the first N apps will be processed.
    - Valid values: any positive integer
    - If not specified: all apps are processed
    - Works with --mode flag to limit both apps and mode

    Examples:
    - python privacy_guard_experiments.py --head 10              # First 10 apps, both modes
    - python privacy_guard_experiments.py -h 5 -m regex          # First 5 apps, regex only
    - python privacy_guard_experiments.py --head 20 --mode gemini # First 20 apps, gemini only

    This is useful for:
    - Testing changes on a subset of apps
    - Running partial experiments when time is limited
    - Debugging without processing the entire dataset

Test Mode:
    When using --test or -t flag, only one app will be processed.
    - If no app name is provided: runs the first app in the dataset
    - If app name is provided: runs the specified app (e.g., --test Elevator-AI-master)
    - If --mode is specified: runs only that mode; otherwise runs both modes

    The app will be run in both regex and gemini modes (unless --mode is specified).
    This is useful for:
    - Testing the experiment setup
    - Debugging issues with a single app
    - Verifying the docker configuration works correctly
    - Testing specific apps that may have failed

Rerun Mode:
    When using --rerun or -r flag, reruns experiments from a text file.
    The text file should contain one experiment name per line.
    Format: <app_name>_<mode> (e.g., "fully_gemini", "MyApp_regex")

    Example file (experiments_to_rerun.txt):
        fully_gemini
        openhab-config-master_3_gemini
        MyApp_regex

    The mode is inferred from the last word after the last underscore.
    Each experiment will be rerun with its original mode.

    This is useful for:
    - Retrying experiments that failed due to temporary issues
    - Resuming incomplete experiment runs
    - Focusing on specific apps without re-running all experiments

Ignore Cache Option:
    When using --ignore-cache flag with Gemini mode, the cache will be bypassed.
    - Cache is NOT read (forces fresh API calls)
    - Cache IS still updated with new results
    - Only affects Gemini mode (regex mode doesn't use cache)

    Usage:
    - python privacy_guard_experiments.py --test MyApp --mode gemini --ignore-cache
    - python privacy_guard_experiments.py --rerun failed.txt --ignore-cache

    This is useful for:
    - Forcing fresh API calls to verify current model behavior
    - Rerunning failed experiments without using potentially stale cached results
    - Testing if cached results were causing issues
    - Validating that new Gemini model versions produce different results

This will:
1. Find all apps in PrivacyGuard/OpenHAB_dataset/
2. For each app (or just first app in test mode, or specified apps in rerun mode):
   a. Copy the app's rules folder to rules_dataset/
   b. Run docker-compose with EXPERIMENT_MODE=regex or gemini
   c. Wait for execution to complete (complete.txt marker)
   d. Stop containers
   e. Run docker-compose with EXPERIMENT_MODE=gemini (if not already done)
   f. Wait for execution to complete
   g. Stop containers
3. Generate a summary of all experiments

Output:
- Execution logs saved to shared_data/<timestamp>_<mode>_<AppName>/
- Each execution creates:
  - execution_<timestamp>.log
  - items_created_<timestamp>.csv
  - rules_uploaded_<timestamp>.csv
  - bindings_installed_<timestamp>.csv
  - errors_<timestamp>.csv
  - summary_<timestamp>.csv
  - complete.txt (marker file)

Requirements:
- Docker and docker-compose must be installed and running
- Dataset must be in PrivacyGuard/OpenHAB_dataset/
- Each app folder must contain a rules/ subfolder
- Environment variables must be set (GEMINI_API_KEY, LOCAL_OPENHAB_API_TOKEN)
"""

import os
import subprocess
import time
import shutil
from pathlib import Path
from typing import List, Dict


class PrivacyGuardExperiments:
    """
    Orchestrates experiments for Privacy Guard dataset.
    Runs docker containers for each app in the dataset.
    """

    def __init__(self, dataset_path: str = "PrivacyGuard/OpenHAB_dataset", ignore_cache: bool = False):
        """
        Initialize the experiment orchestrator.

        Args:
            dataset_path: Path to the OpenHAB_dataset folder containing apps
            ignore_cache: If True, bypass cache for Gemini mode (still updates cache)
        """
        self.dataset_path = Path(dataset_path)
        self.shared_data_path = Path("shared_data")
        self.experiments_completed = []
        self.experiments_failed = []
        self.ignore_cache = ignore_cache

        if not self.dataset_path.exists():
            raise FileNotFoundError(f"Dataset path not found: {self.dataset_path}")

    def get_apps(self) -> List[str]:
        """
        Get list of app folders in the dataset.
        Each app folder should contain 'items' and 'rules' subfolders.

        Returns:
            List of app folder names
        """
        apps = []
        for item in self.dataset_path.iterdir():
            if item.is_dir() and not item.name.startswith('.'):
                rules_path = item / "rules"
                if rules_path.exists() and rules_path.is_dir():
                    apps.append(item.name)
                else:
                    print(f"[WARN] Skipping {item.name}: no rules folder found")

        return sorted(apps)

    def prepare_rules_dataset(self, app_name: str) -> bool:
        """
        Copy the app's rules folder to the rules_dataset location for docker.

        Args:
            app_name: Name of the app

        Returns:
            True if successful, False otherwise
        """
        source_rules = self.dataset_path / app_name / "rules"
        target_rules = Path("rules_dataset")

        if not source_rules.exists():
            print(f"[ERROR] Rules folder not found for app: {app_name}")
            return False

        # Clear existing rules_dataset
        if target_rules.exists():
            shutil.rmtree(target_rules)

        # Copy rules to rules_dataset
        try:
            shutil.copytree(source_rules, target_rules)
            print(f"[INFO] Copied rules from {source_rules} to {target_rules}")
            return True
        except Exception as e:
            print(f"[ERROR] Failed to copy rules for {app_name}: {e}")
            return False

    def wait_for_completion(self, app_name: str, timeout: int = 600) -> bool:
        """
        Wait for the docker execution to complete.
        Checks for the existence of complete.txt file in the latest shared_data folder,
        and verifies the execution status.

        Args:
            app_name: Name of the app being processed
            timeout: Maximum time to wait in seconds (default: 600 = 10 minutes)

        Returns:
            True if completed successfully, False if timeout, error, or execution failed
        """
        print(f"[INFO] Waiting for docker completion for app: {app_name}")
        start_time = time.time()

        while (time.time() - start_time) < timeout:
            # Find the latest timestamp folder that contains the app name
            matching_folders = []
            for folder in self.shared_data_path.iterdir():
                if folder.is_dir() and app_name in folder.name:
                    matching_folders.append(folder)

            if matching_folders:
                # Check the most recent folder
                latest_folder = max(matching_folders, key=lambda f: f.stat().st_mtime)
                complete_file = latest_folder / "complete.txt"

                if complete_file.exists():
                    # Check the status in the complete.txt file
                    try:
                        with open(complete_file, 'r') as f:
                            first_line = f.readline().strip()
                            # First line should be STATUS=SUCCESS or STATUS=FAILED
                            if first_line.startswith("STATUS="):
                                status = first_line.split("=")[1]
                                if status == "SUCCESS":
                                    print(f"[SUCCESS] Docker execution completed successfully for {app_name}")
                                    print(f"[INFO] Output saved to: {latest_folder}")
                                    return True
                                elif status == "FAILED":
                                    print(f"[FAILURE] Docker execution failed for {app_name}")
                                    print(f"[INFO] Check logs at: {latest_folder}")
                                    # Read failure reason if available
                                    for line in f:
                                        if line.startswith("Failure Reason:"):
                                            print(f"[INFO] {line.strip()}")
                                            break
                                    return False
                    except Exception as e:
                        print(f"[WARN] Could not read status from complete.txt: {e}")
                        # Fall back to old behavior - assume success if file exists
                        print(f"[SUCCESS] Docker execution completed for {app_name}")
                        print(f"[INFO] Output saved to: {latest_folder}")
                        return True

            time.sleep(2)  # Check every 2 seconds

        print(f"[ERROR] Timeout waiting for completion of {app_name}")
        return False

    def cleanup_completion_marker(self, app_name: str):
        """
        Delete the complete.txt marker file after processing.

        Args:
            app_name: Name of the app
        """
        for folder in self.shared_data_path.iterdir():
            if folder.is_dir() and app_name in folder.name:
                complete_file = folder / "complete.txt"
                if complete_file.exists():
                    try:
                        complete_file.unlink()
                        print(f"[INFO] Deleted completion marker: {complete_file}")
                    except Exception as e:
                        print(f"[WARN] Could not delete completion marker: {e}")

    def cleanup_failed_experiment_folder(self, app_name: str, mode: str) -> bool:
        """
        Find and delete the latest failed experiment folder for the given app and mode.
        Uses exact pattern matching: YYYYMMDD_HHMMSS_<mode>_<app_name>

        Args:
            app_name: Name of the app
            mode: Experiment mode (regex or gemini)

        Returns:
            True if folder was found and deleted, False otherwise
        """
        # Find folders matching the exact pattern: YYYYMMDD_HHMMSS_<mode>_<app_name>
        # Example: 20260116_213647_gemini_fully
        matching_folders = []
        for folder in self.shared_data_path.iterdir():
            if folder.is_dir():
                # Split folder name: YYYYMMDD_HHMMSS_<mode>_<app_name>
                # Use split with limit 3 to get: [date, time_mode_app...]
                # Then split the remaining part to get mode and app_name
                parts = folder.name.split('_', 3)  # Split into max 4 parts

                # Check if format matches: exactly 4 parts (date, time, mode, app_name)
                if len(parts) >= 4:
                    folder_date = parts[0]      # YYYYMMDD
                    folder_time = parts[1]      # HHMMSS
                    folder_mode = parts[2]      # regex or gemini
                    folder_app_name = parts[3]  # app_name (may contain underscores)

                    # Exact match: mode and app_name must match exactly
                    if folder_mode == mode and folder_app_name == app_name:
                        matching_folders.append(folder)

        if matching_folders:
            # Get the most recent folder
            latest_folder = max(matching_folders, key=lambda f: f.stat().st_mtime)

            print(f"\n[WARN] Found existing experiment folder: {latest_folder.name}")
            print(f"[WARN] This folder will be deleted before rerunning the experiment.")

            # Ask for confirmation
            response = input("Delete this folder? (y/n): ").strip().lower()

            if response == 'y':
                try:
                    print(f"[INFO] Deleting folder: {latest_folder}")
                    shutil.rmtree(latest_folder)
                    print(f"[SUCCESS] Deleted folder: {latest_folder.name}")
                    return True
                except Exception as e:
                    print(f"[ERROR] Failed to delete folder {latest_folder}: {e}")
                    return False
            else:
                print(f"[INFO] Skipping deletion. Experiment will create a new folder.")
                return False
        else:
            print(f"[INFO] No existing experiment folder found for {app_name}_{mode}")
            return False

    def stop_docker_containers(self):
        """
        Stop all running docker containers from docker-compose.
        """
        print("[INFO] Stopping docker containers...")
        try:
            subprocess.run(
                ["docker-compose", "down"],
                check=True,
                capture_output=True,
                text=True
            )
            print("[SUCCESS] Docker containers stopped")
            time.sleep(2)  # Wait for containers to fully stop
        except subprocess.CalledProcessError as e:
            print(f"[ERROR] Failed to stop docker containers: {e}")
            print(f"STDOUT: {e.stdout}")
            print(f"STDERR: {e.stderr}")

    def run_docker_for_app(self, app_name: str, experiment_mode: str) -> bool:
        """
        Run docker-compose for a specific app.

        Args:
            app_name: Name of the app
            experiment_mode: Either 'regex' or 'gemini'

        Returns:
            True if successful, False otherwise
        """
        print(f"\n{'='*80}")
        print(f"[INFO] Starting docker for app: {app_name} (mode: {experiment_mode})")
        print(f"{'='*80}\n")

        # Prepare environment
        env = os.environ.copy()
        env["EXPERIMENT_MODE"] = experiment_mode
        env["APP_NAME"] = app_name
        env["IGNORE_CACHE"] = "true" if self.ignore_cache else "false"

        try:
            # Start docker-compose in detached mode
            result = subprocess.run(
                ["docker-compose", "up", "-d"],
                env=env,
                check=True,
                capture_output=True,
                text=True
            )
            print(f"[SUCCESS] Docker containers started for {app_name}")
            return True
        except subprocess.CalledProcessError as e:
            print(f"[ERROR] Failed to start docker for {app_name}")
            print(f"STDOUT: {e.stdout}")
            print(f"STDERR: {e.stderr}")
            return False

    def run_experiment_for_app(self, app_name: str, experiment_mode: str) -> bool:
        """
        Run a complete experiment for one app.

        Args:
            app_name: Name of the app
            experiment_mode: Either 'regex' or 'gemini'

        Returns:
            True if successful, False otherwise
        """
        experiment_id = f"{app_name}_{experiment_mode}"

        # Prepare rules dataset
        if not self.prepare_rules_dataset(app_name):
            self.experiments_failed.append(experiment_id)
            return False

        # Start docker
        if not self.run_docker_for_app(app_name, experiment_mode):
            self.experiments_failed.append(experiment_id)
            return False

        # Wait for completion
        if not self.wait_for_completion(app_name, timeout=600):
            self.experiments_failed.append(experiment_id)
            self.stop_docker_containers()
            return False

        # Wait 5 seconds after completion
        print(f"[INFO] Waiting 5 seconds before cleanup...")
        time.sleep(5)

        # Cleanup completion marker
        self.cleanup_completion_marker(app_name)

        # Stop docker containers
        self.stop_docker_containers()

        self.experiments_completed.append(experiment_id)
        print(f"\n[SUCCESS] Experiment completed: {experiment_id}\n")
        return True

    def run_all_experiments(self, modes: List[str] = None, head_count: int = None):
        """
        Run experiments for all apps in both regex and gemini modes.

        Args:
            modes: List of experiment modes to run (default: ['regex', 'gemini'])
            head_count: Optional limit on number of apps to process (default: None = all apps)
        """
        if modes is None:
            modes = ['regex', 'gemini']

        apps = self.get_apps()

        if not apps:
            print("[ERROR] No apps found in dataset")
            return

        # Limit apps if head_count is specified
        if head_count is not None and head_count > 0:
            apps = apps[:head_count]
            print(f"[INFO] Limiting to first {head_count} app(s)")

        print(f"\n{'='*80}")
        print(f"PRIVACY GUARD EXPERIMENTS")
        print(f"{'='*80}")
        print(f"Dataset path: {self.dataset_path}")
        print(f"Apps found: {len(apps)}")
        print(f"Modes: {', '.join(modes)}")
        # if USE_GEMINI_SELENIUM and 'gemini' in modes:
        #     print(f"Gemini Mode: Using Selenium (browser automation)")
        # elif 'gemini' in modes:
        print(f"Gemini Mode: Using API directly")
        print(f"Total experiments: {len(apps) * len(modes)}")
        print(f"{'='*80}\n")

        for app_name in apps:
            print(f"\n{'#'*80}")
            print(f"# Processing App: {app_name}")
            print(f"{'#'*80}\n")

            for mode in modes:
                self.run_experiment_for_app(app_name, mode)

        # Print summary
        self.print_summary()

    def print_summary(self):
        """
        Print a summary of all experiments.
        """
        print(f"\n{'='*80}")
        print(f"EXPERIMENTS SUMMARY")
        print(f"{'='*80}")
        print(f"Total completed: {len(self.experiments_completed)}")
        print(f"Total failed: {len(self.experiments_failed)}")

        if self.experiments_completed:
            print(f"\nCompleted experiments:")
            for exp in self.experiments_completed:
                print(f"  ✓ {exp}")

        if self.experiments_failed:
            print(f"\nFailed experiments:")
            for exp in self.experiments_failed:
                print(f"  ✗ {exp}")

        print(f"{'='*80}\n")


def test_first_app(app_name: str = None, mode: str = None, ignore_cache: bool = False):
    """
    Test mode: Run experiments on the first app (or specified app) in both regex and gemini modes.
    Useful for testing and debugging the experiment setup.

    Args:
        app_name: Optional specific app name to test. If None, uses first app in dataset.
        mode: Optional mode to run ('regex' or 'gemini'). If None, runs both modes.
        ignore_cache: If True, bypass cache for Gemini mode (still updates cache)
    """
    if app_name:
        print(f"\n{'#'*80}")
        print(f"# TEST MODE: Running App '{app_name}'")
        if mode:
            print(f"# Mode: {mode.upper()} only")
        print(f"{'#'*80}\n")
    else:
        print(f"\n{'#'*80}")
        print(f"# TEST MODE: Running First App Only")
        if mode:
            print(f"# Mode: {mode.upper()} only")
        print(f"{'#'*80}\n")

    orchestrator = None
    try:
        orchestrator = PrivacyGuardExperiments(ignore_cache=ignore_cache)

        # Determine modes to run
        if mode:
            if mode.lower() not in ['regex', 'gemini']:
                print(f"[ERROR] Invalid mode '{mode}'. Must be 'regex' or 'gemini'")
                return
            modes = [mode.lower()]
        else:
            modes = ['regex', 'gemini']

        apps = orchestrator.get_apps()

        if not apps:
            print("[ERROR] No apps found in dataset")
            return

        # Use specified app or first app
        if app_name:
            if app_name not in apps:
                print(f"[ERROR] App '{app_name}' not found in dataset")
                print(f"[INFO] Available apps: {', '.join(apps[:10])}{'...' if len(apps) > 10 else ''}")
                return
            target_app = app_name
            print(f"[INFO] Testing app: {target_app}")
        else:
            target_app = apps[0]
            print(f"[INFO] First app found: {target_app}")

        print(f"[INFO] Will run in modes: {', '.join(modes)}")
        print(f"[INFO] Total experiments: {len(modes)}\n")

        for mode_name in modes:
            print(f"\n{'='*80}")
            print(f"# Test Experiment: {target_app} - {mode_name.upper()} mode")
            print(f"{'='*80}\n")

            success = orchestrator.run_experiment_for_app(target_app, mode_name)

            if success:
                print(f"[SUCCESS] Test experiment completed: {target_app}_{mode_name}")
            else:
                print(f"[FAILED] Test experiment failed: {target_app}_{mode_name}")

        # Print summary
        orchestrator.print_summary()

        print(f"\n{'='*80}")
        print(f"TEST MODE COMPLETE")
        print(f"{'='*80}")
        print(f"To run full experiments on all apps, use:")
        print(f"  python privacy_guard_experiments.py")
        print(f"{'='*80}\n")

    except KeyboardInterrupt:
        print("\n[INFO] Test interrupted by user")
        if orchestrator:
            orchestrator.stop_docker_containers()
    except Exception as e:
        print(f"[ERROR] Test failed: {e}")
        import traceback
        traceback.print_exc()


def rerun_experiments(experiments_file: str, ignore_cache: bool = False):
    """
    Rerun experiments from a text file.

    The text file should contain one experiment name per line.
    Format: <app_name>_<mode> (e.g., "fully_gemini", "MyApp_regex")

    Args:
        experiments_file: Path to text file containing experiment names to rerun
        ignore_cache: If True, bypass cache for Gemini mode (still updates cache)
    """
    print(f"\n{'#'*80}")
    print(f"# RERUN MODE: Rerunning Experiments from File")
    print(f"{'#'*80}\n")

    orchestrator = None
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

        print(f"[INFO] Found {len(experiments_list)} experiment(s) to rerun\n")

        # Parse each experiment to extract app name and mode
        experiments_to_run = []
        for experiment_name in experiments_list:
            # Format: <app_name>_<mode>
            # Mode is the last word after the last underscore
            parts = experiment_name.rsplit('_', 1)

            if len(parts) == 2:
                app_name = parts[0]
                mode = parts[1].lower()

                if mode in ['regex', 'gemini']:
                    experiments_to_run.append((app_name, mode))
                    print(f"  • {app_name} (mode: {mode})")
                else:
                    print(f"  [WARN] Skipping '{experiment_name}': unknown mode '{mode}'")
            else:
                print(f"  [WARN] Skipping '{experiment_name}': cannot parse format")

        if not experiments_to_run:
            print("\n[ERROR] No valid experiments to run")
            return

        print(f"\n[INFO] Will rerun {len(experiments_to_run)} experiment(s)\n")

        # Initialize orchestrator
        orchestrator = PrivacyGuardExperiments(ignore_cache=ignore_cache)

        # Run each experiment
        for idx, (app_name, mode) in enumerate(experiments_to_run, 1):
            print(f"\n{'='*80}")
            print(f"# Rerun [{idx}/{len(experiments_to_run)}]: {app_name} - {mode.upper()} mode")
            print(f"{'='*80}\n")

            # Clean up the existing failed experiment folder before rerunning
            orchestrator.cleanup_failed_experiment_folder(app_name, mode)

            success = orchestrator.run_experiment_for_app(app_name, mode)

            if success:
                print(f"[SUCCESS] Rerun completed: {app_name}_{mode}")
            else:
                print(f"[FAILED] Rerun failed: {app_name}_{mode}")

        # Print summary
        orchestrator.print_summary()

        print(f"\n{'='*80}")
        print(f"RERUN MODE COMPLETE")
        print(f"{'='*80}")
        print(f"Total experiments rerun: {len(experiments_to_run)}")
        print(f"Successful: {len(orchestrator.experiments_completed)}")
        print(f"Failed: {len(orchestrator.experiments_failed)}")
        print(f"{'='*80}\n")

    except KeyboardInterrupt:
        print("\n[INFO] Rerun interrupted by user")
        if orchestrator:
            orchestrator.stop_docker_containers()
    except Exception as e:
        print(f"[ERROR] Rerun failed: {e}")
        import traceback
        traceback.print_exc()


def main(mode: str = None, head_count: int = None, ignore_cache: bool = False):
    """
    Main function to run all experiments.

    Args:
        mode: Either 'regex' or 'gemini' to run only one mode, or None for both
        head_count: Number of apps to process (None = all apps)
        ignore_cache: If True, bypass cache for Gemini mode (still updates cache)
    """
    orchestrator = None
    try:
        orchestrator = PrivacyGuardExperiments(ignore_cache=ignore_cache)

        # Determine modes to run
        if mode:
            if mode.lower() not in ['regex', 'gemini']:
                print(f"[ERROR] Invalid mode '{mode}'. Must be 'regex' or 'gemini'")
                return
            modes = [mode.lower()]
        else:
            modes = None  # None means run both modes

        orchestrator.run_all_experiments(modes, head_count)
    except KeyboardInterrupt:
        print("\n[INFO] Experiments interrupted by user")
        if orchestrator:
            orchestrator.stop_docker_containers()
    except Exception as e:
        print(f"[ERROR] Unexpected error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    import sys

    # Parse command line arguments
    mode = None
    head_count = None
    ignore_cache = False
    args = sys.argv[1:]  # All arguments except script name

    # Check for --ignore-cache flag
    if '--ignore-cache' in args:
        args.remove('--ignore-cache')
        ignore_cache = True
        print("[INFO] Cache will be ignored for Gemini experiments (cache will still be updated)")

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

    # Check for --head or -h flag
    if '--head' in args:
        head_index = args.index('--head')
        if head_index + 1 < len(args):
            try:
                head_count = int(args[head_index + 1])
                # Remove --head and its value from args
                args.pop(head_index)  # Remove --head
                args.pop(head_index)  # Remove count value
            except ValueError:
                print(f"[ERROR] Invalid value for --head. Must be a positive integer.")
                sys.exit(1)
    elif '-h' in args:
        head_index = args.index('-h')
        if head_index + 1 < len(args):
            try:
                head_count = int(args[head_index + 1])
                # Remove -h and its value from args
                args.pop(head_index)  # Remove -h
                args.pop(head_index)  # Remove count value
            except ValueError:
                print(f"[ERROR] Invalid value for -h. Must be a positive integer.")
                sys.exit(1)

    # Check if rerun mode is requested
    if len(args) > 1 and args[0] in ['--rerun', '-r', 'rerun']:
        experiments_file = args[1]
        rerun_experiments(experiments_file, ignore_cache=ignore_cache)
    # Check if test mode is requested
    elif len(args) > 0 and args[0] in ['--test', '-t', 'test']:
        # Check if optional app name is provided
        app_name = args[1] if len(args) > 1 else None
        test_first_app(app_name, mode, ignore_cache=ignore_cache)
    else:
        main(mode, head_count, ignore_cache=ignore_cache)




