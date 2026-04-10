"""
Execution Logger Module

Handles structured logging of execution output to timestamped directories.
Creates CSV files for items, rules, errors, and summary along with a full execution log.
"""

import csv
import os
import sys
from datetime import datetime
from typing import Optional, List, Dict
import logging


class ExecutionLogger:
    """
    Manages structured logging for each execution run.
    Creates timestamped directory with log files and CSV outputs.
    """
    
    def __init__(self, base_dir: str = "shared_data", app_name: str = None, experiment_mode: str = None):
        """
        Initialize the execution logger.
        
        Args:
            base_dir: Base directory for all execution logs (default: shared_data)
            app_name: Optional app name to include in the directory name
            experiment_mode: Optional experiment mode to include in the directory name
        """
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.base_dir = base_dir
        self.app_name = app_name
        self.experiment_mode = experiment_mode

        # Build directory name: <timestamp>_<mode>_<app_name>
        dir_name = self.timestamp
        if experiment_mode:
            dir_name += f"_{experiment_mode}"
        if app_name:
            dir_name += f"_{app_name}"

        self.execution_dir = os.path.join(base_dir, dir_name)

        # Create directory structure
        os.makedirs(self.execution_dir, exist_ok=True)
        
        # Define file paths
        self.log_file = os.path.join(self.execution_dir, f"execution_{self.timestamp}.log")
        self.items_csv = os.path.join(self.execution_dir, f"items_created_{self.timestamp}.csv")
        self.rules_csv = os.path.join(self.execution_dir, f"rules_uploaded_{self.timestamp}.csv")
        self.bindings_csv = os.path.join(self.execution_dir, f"bindings_installed_{self.timestamp}.csv")
        self.errors_csv = os.path.join(self.execution_dir, f"errors_{self.timestamp}.csv")
        self.summary_csv = os.path.join(self.execution_dir, f"summary_{self.timestamp}.csv")
        
        # Setup logging to file and console
        self._setup_logging()
        
        # Initialize CSV files with headers
        self._initialize_csv_files()
        
        # Track metrics
        self.items_created = []
        self.items_updated = []
        self.rules_created = []
        self.rules_skipped = []
        self.bindings_installed = []
        self.bindings_failed = []
        self.bindings_not_installable = []
        self.errors = []
        self.start_time = datetime.now()
        self.execution_failed = False  # Track if execution failed due to critical error
        self.failure_reason = None  # Store reason for failure
        self.logger.info(f"Execution started at {self.start_time}")
        self.logger.info(f"Output directory: {self.execution_dir}")
        self.logger.info(f"Output directory: {self.execution_dir}")

    def _setup_logging(self):
        """Setup logging to both file and console."""
        # Create logger
        self.logger = logging.getLogger('OpenHabTester')
        self.logger.setLevel(logging.INFO)
        
        # Remove any existing handlers
        self.logger.handlers.clear()
        
        # File handler
        file_handler = logging.FileHandler(self.log_file)
        file_handler.setLevel(logging.INFO)
        file_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        file_handler.setFormatter(file_formatter)
        
        # Console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        console_formatter = logging.Formatter('%(message)s')
        console_handler.setFormatter(console_formatter)
        
        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)
    
    def _initialize_csv_files(self):
        """Initialize CSV files with headers."""
        # Items CSV
        with open(self.items_csv, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['Timestamp', 'Item Name', 'Item Type', 'Status', 'Message'])
        
        # Rules CSV
        with open(self.rules_csv, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['Timestamp', 'Rule UID', 'Rule Name', 'Status', 'Message'])
        
        # Bindings CSV
        with open(self.bindings_csv, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['Timestamp', 'Binding ID', 'Status', 'Message', 'Found In Files'])

        # Errors CSV
        with open(self.errors_csv, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['Timestamp', 'Error Type', 'Operation', 'Resource Name', 'Error Message'])
        
        # Summary will be written at the end
    
    def log_item_created(self, item_name: str, item_type: str, status: str, message: str = ""):
        """Log an item creation."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(self.items_csv, 'a', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([timestamp, item_name, item_type, status, message])
        
        if status == "Created":
            self.items_created.append(item_name)
        elif status == "Updated":
            self.items_updated.append(item_name)
        
        self.logger.info(f"[ITEM] {status}: {item_name} ({item_type}) - {message}")
    
    def log_rule_uploaded(self, rule_uid: str, rule_name: str, status: str, message: str = ""):
        """Log a rule upload."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(self.rules_csv, 'a', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([timestamp, rule_uid, rule_name, status, message])
        
        if status == "Created":
            self.rules_created.append(rule_uid)
        elif status == "Skipped":
            self.rules_skipped.append(rule_uid)
        
        self.logger.info(f"[RULE] {status}: {rule_uid} ({rule_name}) - {message}")

    def log_binding_installed(self, binding_id: str, status: str, message: str = "", files: List[str] = None):
        """
        Log a binding installation attempt.

        Args:
            binding_id: The binding identifier (e.g., 'http', 'mqtt')
            status: Status of installation ('Installed', 'Already Installed', 'Failed', 'Not Installable', 'Not Found')
            message: Additional message
            files: List of files where this binding was found
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        files_str = "; ".join(files) if files else ""

        with open(self.bindings_csv, 'a', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([timestamp, binding_id, status, message, files_str])

        if status in ["Installed", "Already Installed"]:
            self.bindings_installed.append(binding_id)
        elif status == "Not Installable":
            self.bindings_not_installable.append(binding_id)
        else:  # Failed, Not Found, Error, Timeout
            self.bindings_failed.append(binding_id)

        self.logger.info(f"[BINDING] {status}: {binding_id} - {message}")

    def log_error(self, error_type: str, operation: str, resource_name: str, error_message: str):
        """Log an error."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(self.errors_csv, 'a', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([timestamp, error_type, operation, resource_name, error_message])
        
        self.errors.append({
            'timestamp': timestamp,
            'error_type': error_type,
            'operation': operation,
            'resource_name': resource_name,
            'message': error_message
        })
        
        self.logger.error(f"[ERROR] {error_type} in {operation} for {resource_name}: {error_message}")
    
    def mark_as_failed(self, reason: str):
        """
        Mark the execution as failed with a reason.

        Args:
            reason: Description of why the execution failed
        """
        self.execution_failed = True
        self.failure_reason = reason
        self.logger.error(f"[EXECUTION FAILED] {reason}")

    def log_info(self, message: str):
        """Log an info message."""
        self.logger.info(message)
    
    def log_warning(self, message: str):
        """Log a warning message."""
        self.logger.warning(message)
    
    def finalize(self):
        """Finalize the execution and write summary."""
        end_time = datetime.now()
        duration = (end_time - self.start_time).total_seconds()
        
        self.logger.info(f"Execution completed at {end_time}")
        self.logger.info(f"Total duration: {duration:.2f} seconds")
        
        # Write summary CSV
        with open(self.summary_csv, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['Metric', 'Value'])
            writer.writerow(['Execution Start', self.start_time.strftime("%Y-%m-%d %H:%M:%S")])
            writer.writerow(['Execution End', end_time.strftime("%Y-%m-%d %H:%M:%S")])
            writer.writerow(['Duration (seconds)', f"{duration:.2f}"])
            writer.writerow(['Items Created', len(self.items_created)])
            writer.writerow(['Items Updated', len(self.items_updated)])
            writer.writerow(['Total Items', len(self.items_created) + len(self.items_updated)])
            writer.writerow(['Rules Created', len(self.rules_created)])
            writer.writerow(['Rules Skipped', len(self.rules_skipped)])
            writer.writerow(['Total Rules Processed', len(self.rules_created) + len(self.rules_skipped)])
            writer.writerow(['Bindings Installed', len(self.bindings_installed)])
            writer.writerow(['Bindings Failed', len(self.bindings_failed)])
            writer.writerow(['Bindings Not Installable', len(self.bindings_not_installable)])
            writer.writerow(['Total Bindings Processed', len(self.bindings_installed) + len(self.bindings_failed) + len(self.bindings_not_installable)])
            writer.writerow(['Errors', len(self.errors)])
            writer.writerow(['Success Rate', f"{self._calculate_success_rate():.2f}%"])
        
        self.logger.info(f"\n=== EXECUTION SUMMARY ===")
        self.logger.info(f"Items Created: {len(self.items_created)}")
        self.logger.info(f"Items Updated: {len(self.items_updated)}")
        self.logger.info(f"Rules Created: {len(self.rules_created)}")
        self.logger.info(f"Rules Skipped: {len(self.rules_skipped)}")
        self.logger.info(f"Bindings Installed: {len(self.bindings_installed)}")
        self.logger.info(f"Bindings Failed: {len(self.bindings_failed)}")
        self.logger.info(f"Bindings Not Installable: {len(self.bindings_not_installable)}")
        self.logger.info(f"Errors: {len(self.errors)}")
        self.logger.info(f"Success Rate: {self._calculate_success_rate():.2f}%")
        self.logger.info(f"\nAll logs saved to: {self.execution_dir}")

        # Create complete.txt marker file to signal completion
        complete_file = os.path.join(self.execution_dir, "complete.txt")
        with open(complete_file, 'w') as f:
            # Write status as first line for easy parsing
            status = "FAILED" if self.execution_failed else "SUCCESS"
            f.write(f"STATUS={status}\n")
            f.write(f"Execution completed at {end_time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Duration: {duration:.2f} seconds\n")
            if self.app_name:
                f.write(f"App: {self.app_name}\n")
            if self.experiment_mode:
                f.write(f"Mode: {self.experiment_mode}\n")
            if self.execution_failed and self.failure_reason:
                f.write(f"Failure Reason: {self.failure_reason}\n")

        if self.execution_failed:
            self.logger.error(f"Created completion marker with FAILED status: {complete_file}")
        else:
            self.logger.info(f"Created completion marker with SUCCESS status: {complete_file}")

    def _calculate_success_rate(self) -> float:
        """Calculate success rate based on operations and errors."""
        total_operations = (len(self.items_created) + len(self.items_updated) + 
                          len(self.rules_created) + len(self.rules_skipped) +
                          len(self.bindings_installed) + len(self.bindings_failed) +
                          len(self.bindings_not_installable))

        if total_operations == 0:
            return 0.0
        
        # Count successful operations (bindings_not_installable are still "successful" as they were identified correctly)
        successful_operations = (total_operations - len(self.errors) - len(self.bindings_failed))
        return (successful_operations / total_operations) * 100



