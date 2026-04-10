import openhab_api_butler
import rules_item_butler
import rules_rule_butler
import rules_binding_butler
import utils

import os
import time

from environment_variables import RUN_STRATEGY
from constants import SLEEP_WHILE_WAITING_FOR_OPENHAB, USE_GEMINI, EXPERIMENT_MODE
from rules_item_gemini_api_converter import convert_rule_file
from run_strategy import RunStrategy
from execution_logger import ExecutionLogger

def main():
    # Get app name from environment variable
    app_name = os.environ.get('APP_NAME', None)

    # Initialize execution logger with optional app name and experiment mode
    logger = ExecutionLogger(app_name=app_name, experiment_mode=EXPERIMENT_MODE)

    try:
        # Log experiment configuration
        logger.log_info(f"=== Experiment Configuration ===")
        logger.log_info(f"EXPERIMENT_MODE: {EXPERIMENT_MODE}")
        logger.log_info(f"USE_GEMINI: {USE_GEMINI}")
        logger.log_info(f"================================")

        run_strategy = RunStrategy(os.environ.get(RUN_STRATEGY, RunStrategy.DELETE_FIRST.value))

        # extra_wait(3)
        logger.log_info("Waiting for OpenHAB to start...")
        openhab_api_butler.wait_for_openhab(logger)

        # delete resources before running anything
        if run_strategy == RunStrategy.DELETE_FIRST:
            logger.log_info("Run strategy: DELETE_FIRST - cleaning existing resources")
            openhab_api_butler.delete_all_resources(logger)
        else:
            logger.log_info("Run strategy: NO_DELETES - keeping existing resources")

        # ## Uncomment if you need demo data with items and rules instead of items/rules from rule files
        # demo_data()


        file_paths = utils.get_rules_dataset_files()

        #creating items
        logger.log_info(f"\n--- Extracting Items from {len(file_paths)} Rule Files ---")

        try:
            item_builders_from_rules_dataset = create_items_from_rules_dataset(file_paths, logger)
        except RuntimeError as e:
            # Gemini API failed - log error and mark as failed
            logger.log_error("GeminiAPIFailure", "ItemExtraction", "Gemini API", str(e))
            logger.mark_as_failed(f"Gemini API failed: {e}")
            logger.log_info(f"[FATAL] Experiment failed due to Gemini API error: {e}")
            raise  # Re-raise to ensure experiment fails

        if item_builders_from_rules_dataset:
            logger.log_info(f"\n--- Creating {len(item_builders_from_rules_dataset)} Items ---")

            for item_builder in item_builders_from_rules_dataset:
                openhab_api_butler.create_item_from_builder(item_builder, logger)
        else:
            logger.log_info("\n--- No items found in rules dataset ---")

        # Scrape and install bindings
        logger.log_info("\n--- Scraping Bindings from Rules ---")
        bindings_data = rules_binding_butler.get_bindings_from_rules_dataset(file_paths)

        if bindings_data:
            logger.log_info(f"Found {len(bindings_data)} unique binding(s) referenced in rules")

            # Log what was found
            for binding_id, info in bindings_data.items():
                files_count = len(info.get('files', []))
                logger.log_info(f"  - {binding_id}: {info.get('description', 'Unknown')} (in {files_count} file(s))")

            logger.log_info(f"\n--- Installing Bindings ---")
            for binding_id, binding_info in bindings_data.items():
                openhab_api_butler.install_binding(binding_id, binding_info, logger)
        else:
            logger.log_info("No bindings found in rules dataset")

        #creating rules
        rule_builders_from_rules_dataset = rules_rule_butler.get_rule_builders_from_rules_dataset(file_paths)

        if rule_builders_from_rules_dataset:
            logger.log_info(f"\n--- Creating {len(rule_builders_from_rules_dataset)} Rules ---")

            for rule_builder in rule_builders_from_rules_dataset:
                openhab_api_butler.create_rule_from_builder(rule_builder, logger)
        else:
            logger.log_info("\n--- No rules found in rules dataset ---")

        logger.log_info("All operations complete - going into STAND BY ...")
        # # comment out if docker is not working (not required, but would save time):
        # if True:
        #     logger.log_info("Keeping the docker container alive for 5 mins")
        #     extra_wait(5*20, logger)
    finally:
        # Finalize and write summary
        logger.finalize()

def create_items_from_rules_dataset(file_paths, logger):
    item_builders = []
    if USE_GEMINI:
        logger.log_info(f"[Gemini Mode] Using Gemini API to extract items from {len(file_paths)} rule files")

        for json_items in rules_item_butler.create_items_using_gemini_api(file_paths).values():
            print(json_items)
            # json_items_to_item_builders expects the full list and returns a list
            item_builders.extend(rules_item_butler.json_items_to_item_builders(json_items))
    else:
        logger.log_info(f"[Regex Mode] Using Regex to extract items from {len(file_paths)} rule files")
        # creating items
        item_builders = rules_item_butler.get_item_builders_from_rules_dataset(file_paths)

    logger.log_info(f"[Extraction Complete] Found {len(item_builders)} items")
    return item_builders


def demo_data():
    # # create temporary devices for testing
    openhab_api_butler.setup_tester_devices()
    # create temporary rule for testing
    openhab_api_butler.setup_tester_rules()


def extra_wait(seconds, logger=None):
    # wait for openhab for 9 ish seconds
    for _ in range(seconds):
        msg = f"Sleeping {SLEEP_WHILE_WAITING_FOR_OPENHAB} seconds to wait for OpenHab container"
        if logger:
            logger.log_info(msg)
        else:
            print(msg)
        time.sleep(SLEEP_WHILE_WAITING_FOR_OPENHAB)


if __name__ =='__main__':
    main()