import os

RULES_DATASET_FOLDER_PATH="./rules_dataset"


# The hostname 'gemini-rules-converter' matches the container_name in docker-compose
GEMINI_API_URL = "http://gemini-rules-converter:5001/convert"

# Experiment mode: 'regex' or 'gemini'
EXPERIMENT_MODE = os.environ.get('EXPERIMENT_MODE', 'regex').lower()
USE_GEMINI = (EXPERIMENT_MODE == 'gemini')


# OpenHab Local run constants
RETRIES_FIRST_OPENHAB_API_CALL=20
SLEEP_WHILE_WAITING_FOR_OPENHAB=3
