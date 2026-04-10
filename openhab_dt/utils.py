"""
Utility Functions Module
Common utility functions used across multiple modules.
"""
import os
from typing import List
from constants import RULES_DATASET_FOLDER_PATH


def get_rules_dataset_files() -> List[str]:
    """
    Get all .rules files from the rules dataset folder.

    Returns:
        List of full file paths to .rules files
    """
    files_full_paths = []

    for name in os.listdir(RULES_DATASET_FOLDER_PATH):
        if name.endswith('.rules'):
            files_full_paths.append(os.path.join(RULES_DATASET_FOLDER_PATH, name))

    return files_full_paths

