import json
import sys
import time
import requests

from constants import *

from openhab_api_client import OpenHabApiClient, OpenHabApiError
from openhab_api_item_builder import OpenHabItemBuilder
from openhab_api_rule_builder import OpenHabRuleBuilder


def get_all_items(print_em=False, logger=None):
    try:
        client = OpenHabApiClient(logger=logger)
        all_items = client.get_all_items()
        msg = f"\nFound {len(all_items)} items."
        if logger:
            logger.log_info(msg)
        else:
            print(msg)
        if print_em:
            for item in all_items:
                msg = f"  - {item.get('name')} ({item.get('type')})"
                if logger:
                    logger.log_info(msg)
                else:
                    print(msg)
        return all_items
    except (ValueError, OpenHabApiError) as e:
        msg = "Exception in getting items :("
        if logger:
            logger.log_error("GetItems", "get_all_items", "all", str(e))
        else:
            print(msg)


def check_connection():
    try:
        client = OpenHabApiClient()
        connection = client.check_connection()
        return connection
    except OpenHabApiError as e:
        print("Exception in checking connection :(", e)

def delete_all_resources(logger=None):
    try:
        client = OpenHabApiClient(logger=logger)
        client.cleanup_all_resources()
    except OpenHabApiError as e:
        if logger:
            logger.log_error("Cleanup", "delete_all_resources", "all", str(e))
        else:
            print(f"\n[ERROR] Could not delete stuff: {e}", file=sys.stderr)


def install_binding(binding_id: str, binding_info: dict, logger=None):
    """
    Install a binding via the OpenHAB API.

    Args:
        binding_id: The binding identifier (e.g., 'http', 'mqtt')
        binding_info: Dictionary with binding metadata including 'files' and 'installable'
        logger: Optional ExecutionLogger instance
    """
    try:
        # Check if binding is installable
        if not binding_info.get('installable', True):
            msg = f"Binding '{binding_id}' is not installable (built-in or core functionality)"
            if logger:
                logger.log_binding_installed(
                    binding_id,
                    "Not Installable",
                    binding_info.get('description', ''),
                    binding_info.get('files', [])
                )
                logger.log_info(f"  [BINDING] Skipped: {binding_id} - {msg}")
            else:
                print(f"  [BINDING] Skipped: {binding_id} - {msg}")
            return

        # Initialize the client
        client = OpenHabApiClient(logger=logger)

        # Attempt to install the binding
        success, status = client.install_addon(binding_id)

        # Log the result
        if logger:
            logger.log_binding_installed(
                binding_id,
                status,
                binding_info.get('description', ''),
                binding_info.get('files', [])
            )

        if success:
            msg = f"Binding '{binding_id}' {status.lower()}"
            if logger:
                logger.log_info(f"  [BINDING] Success: {msg}")
            else:
                print(f"  [BINDING] Success: {msg}")
        else:
            msg = f"Failed to install binding '{binding_id}': {status}"
            if logger:
                logger.log_warning(f"  [BINDING] {msg}")
            else:
                print(f"  [BINDING] {msg}", file=sys.stderr)

    except (ValueError, OpenHabApiError) as e:
        if logger:
            logger.log_binding_installed(
                binding_id,
                "Error",
                str(e),
                binding_info.get('files', [])
            )
            logger.log_error("BindingInstall", "install_binding", binding_id, str(e))
        else:
            print(f"  [ERROR] Could not install binding '{binding_id}': {e}", file=sys.stderr)


def wait_for_openhab(logger=None):
    msg = "Waiting for OpenHAB to start..."
    if logger:
        logger.log_info(msg)
    else:
        print(msg)

    for _ in range(RETRIES_FIRST_OPENHAB_API_CALL):
        try:
            client = OpenHabApiClient(logger=logger)
            all_items = client.get_all_items()
            # for item in all_items:
            #     msg = f"  - {item.get('name')} ({item.get('type')})"
            #     if logger:
            #         logger.log_info(msg)
            #     else:
            #         print(msg)
            if all_items:
                msg = f"Fetched - {len(all_items)} successfully."
                msg += "\n **** OpenHAB is ready! ****"
                if logger:
                    logger.log_info(msg)
                else:
                    print(msg)
                return True
        except (ValueError, OpenHabApiError) as e:
            msg = f"OpenHAB not ready yet... sleeping {SLEEP_WHILE_WAITING_FOR_OPENHAB} seconds"
            if logger:
                logger.log_info(msg)
            else:
                print(msg)
            pass
        time.sleep(SLEEP_WHILE_WAITING_FOR_OPENHAB)

    msg = "**** OpenHAB did not respond in time. ****"
    if logger:
        logger.log_error("Initialization", "wait_for_openhab", "OpenHAB", "Did not respond in time")
    else:
        print(msg)
    return False

def create_item_from_builder(item_builder: OpenHabItemBuilder, logger=None):
    try:
        # Initialize the client with logger
        client = OpenHabApiClient(logger=logger)

        # Send the item to the API (logging happens in client)
        success, status = client.create_or_update_item(item_builder)

    except (ValueError, OpenHabApiError) as e:
        if logger:
            logger.log_error("ItemCreation", "create_item_from_builder",
                           item_builder.item.get("name", "Unknown"), str(e))
        else:
            print(f"\n[ERROR] Could not run Item API example: {e}", file=sys.stderr)

def setup_tester_devices():

    print("--- Part 1: Building Item Payloads ---")

    # 1. Item: Light Switch
    light_switch_builder = OpenHabItemBuilder("Switch", "LivingRoom_Light", "Living Room Light") \
        .with_category("light") \
        .with_tag("Lighting") \
        .with_group("gLivingRoom") \
        .with_group("gAllLights")

    print("\n--- Simple Light Switch (JSON) ---")
    print(json.dumps(light_switch_builder.build(), indent=2))

    # 2. Item: Group item
    temp_group_builder = OpenHabItemBuilder("Group", "gAverageTemperature", "Average Temperature") \
        .with_category("temperature") \
        .with_group_type("Number:Temperature") \
        .with_function("AVG") \
        .with_tag("Measurement")

    print("\n--- Group Item with Function (JSON) ---")
    print(json.dumps(temp_group_builder.build(), indent=2))

    # 3. Item: Motion Sensor (used in rules later)
    motion_sensor_builder = OpenHabItemBuilder("Switch", "Sensor_Motion", "Motion Sensor") \
        .with_category("motion") \
        .with_tag("Sensor") \
        .with_group("gLivingRoom")

    print("\n--- Motion Sensor Item (JSON) ---")
    print(json.dumps(motion_sensor_builder.build(), indent=2))
    #  End New Item

    print("\n\n--- Sending JSON Items to OpenHAB API ---")

    create_item_from_builder(light_switch_builder)
    create_item_from_builder(temp_group_builder)
    create_item_from_builder(motion_sensor_builder)

def create_rule_from_builder(rule_builder: OpenHabRuleBuilder, logger=None):
    try:
        # Initialize the client with logger
        client = OpenHabApiClient(logger=logger)

        # Send the rule to the API (logging happens in client)
        success, status = client.create_or_update_rule(rule_builder)

    except (ValueError, OpenHabApiError) as e:
        if logger:
            logger.log_error("RuleCreation", "create_rule_from_builder",
                           rule_builder.rule.get("uid", "Unknown"), str(e))
        else:
            print(f"\n[ERROR] Could not run Rule API example: {e}", file=sys.stderr)

def setup_tester_rules():
    print("\n\n--- Building and Sending Rules ---")

    # Example: Rule to turn on LivingRoom_Light when a motion sensor receives command ON
    # (Assumes an item named "Sensor_Motion" exists)
    rule_builder = OpenHabRuleBuilder(uid="Auto_Light_On_001", name="Auto Light On") \
        .with_description("Turns on the living room light when motion is detected.") \
        .with_tag("Automation") \
        .add_item_command_trigger(item_name="Sensor_Motion", command="ON", label="Motion Sensor ON") \
        .add_script_action(
            script_text="LivingRoom_Light.sendCommand(ON)",
            label="Turn on Living Room Light"
        )

    print("\n--- Example Rule (JSON) ---")
    print(json.dumps(rule_builder.build(), indent=2))

    print("\n--- Sending Rule to OpenHAB API ---")
    create_rule_from_builder(rule_builder)
