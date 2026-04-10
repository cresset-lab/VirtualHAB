"""
Rules Binding Butler Module
Manages binding operations including parsing, installation, and tracking.
"""
from typing import List, Dict
from rules_binding_parser import RuleFileBindingParser
from utils import get_rules_dataset_files


def get_bindings_from_rules_dataset(file_paths: List[str]) -> Dict[str, Dict[str, any]]:
    """
    Parse rules files and extract binding information.

    Args:
        file_paths: List of .rules file paths

    Returns:
        Dictionary with binding information
    """
    parser = RuleFileBindingParser(file_paths)
    bindings_data = parser.parse_files()

    if not bindings_data:
        print("No bindings found in rule files.")
        return {}

    return bindings_data


def get_installable_bindings(file_paths: List[str]) -> List[str]:
    """
    Get list of installable binding IDs from rules files.

    Args:
        file_paths: List of .rules file paths

    Returns:
        List of installable binding IDs
    """
    parser = RuleFileBindingParser(file_paths)
    parser.parse_files()
    return parser.get_installable_bindings()

