import os
import sys
from typing import Optional, List

import requests

from openhab_api_item_builder import OpenHabItemBuilder
from openhab_api_rule_builder import OpenHabRuleBuilder
from environment_variables import OPENHAB_HOST, OPENHAB_PORT, OPENHAB_API_TOKEN


class OpenHabApiError(Exception):
    """Custom exception for API-related errors."""
    pass

class OpenHabApiClient:
    """
    A simple client to create/update items in OpenHAB via the REST API.
    """
    def __init__(self, host=None, port=None, token=None, logger=None):
        """
        Initialize the client, reading from environment variables as defaults.
        
        Args:
            host: OpenHAB host (defaults to OPENHAB_HOST env var or "localhost")
            port: OpenHAB port (defaults to OPENHAB_PORT env var or "8080")
            token: OpenHAB API token (defaults to OPENHAB_API_TOKEN env var)
            logger: Optional ExecutionLogger instance for structured logging
        """
        self.host = host or os.environ.get(OPENHAB_HOST, "localhost")
        self.port = port or os.environ.get(OPENHAB_PORT, "8080")
        self.token = token or os.environ.get(OPENHAB_API_TOKEN)
        self.logger = logger

        if not self.token:
            raise ValueError("OPENHAB_API_TOKEN is not set.")

        self.base_url = f"http://{self.host}:{self.port}/rest"
        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
    
    def _log_info(self, message):
        """Log an info message using logger if available, otherwise print."""
        if self.logger:
            self.logger.log_info(message)
        else:
            print(message)
    
    def _log_error(self, error_type, operation, resource_name, error_message):
        """Log an error using logger if available, otherwise print to stderr."""
        if self.logger:
            self.logger.log_error(error_type, operation, resource_name, error_message)
        else:
            print(f"[ERROR] {error_type} in {operation} for {resource_name}: {error_message}", file=sys.stderr)

    def check_connection(self):
        """
        Efficiently checks if OpenHAB is up and running by querying the UUID endpoint.
        Returns True if reachable and auth works, False otherwise.
        """
        if not self.token:
            return False

        # /rest/uuid is a very lightweight text file
        url = f"{self.base_url}/uuid"
        try:
            # Short timeout for connectivity checks
            response = requests.get(url, headers=self.headers, timeout=5)
            return response.status_code == 200
        except requests.exceptions.ConnectionError:
            raise OpenHabApiError(f"Connection to {self.base_url} failed. Is OpenHAB running?")
        except requests.exceptions.RequestException as e:
            raise OpenHabApiError(f"An error occurred: {e}")

    def get_all_items(self):
        """
        Fetches all items from the OpenHAB API.

        Uses GET on /items.
        """
        url = f"{self.base_url}/items"

        try:
            response = requests.get(url, headers=self.headers, timeout=5)

            if response.status_code == 200: # 200 OK
                self._log_info(f"[API] Fetched all items successfully.")
                return response.json() # Returns a list of item dicts
            elif response.status_code == 401:
                raise OpenHabApiError("Authentication failed. Check your API token.")
            else:
                raise OpenHabApiError(
                    f"Failed to get items. "
                    f"Status: {response.status_code}, Response: {response.text}"
                )

        except requests.exceptions.ConnectionError:
            raise OpenHabApiError(f"Connection to {self.base_url} failed. Is OpenHAB running?")
        except requests.exceptions.RequestException as e:
            raise OpenHabApiError(f"An error occurred: {e}")

    def create_or_update_item(self, item_builder: OpenHabItemBuilder):
        """
        Takes an OpenHabItemBuilder instance, builds the item,
        and sends it to the OpenHAB API.

        Uses PUT on /items/{itemname}, which is idempotent.
        
        Returns: tuple (success: bool, status: str) where status is "Created", "Updated", or "Error"
        """
        # Build the item payload from the builder
        item_payload = item_builder.build()
        item_name = item_payload.get("name")
        item_type = item_payload.get("type")

        if not item_name:
            raise OpenHabApiError("Item payload must have a 'name'.")

        url = f"{self.base_url}/items/{item_name}"

        try:
            response = requests.put(url, headers=self.headers, json=item_payload, timeout=5)

            if response.status_code == 201: # 201 Created
                self._log_info(f"[API] Created new item: {item_name}")
                if self.logger:
                    self.logger.log_item_created(item_name, item_type, "Created", "Successfully created item")
                return True, "Created"
            elif response.status_code == 200: # 200 OK (updated existing)
                self._log_info(f"[API] Updated existing item: {item_name}")
                if self.logger:
                    self.logger.log_item_created(item_name, item_type, "Updated", "Successfully updated item")
                return True, "Updated"
            elif response.status_code == 401:
                raise OpenHabApiError("Authentication failed. Check your API token.")
            else:
                raise OpenHabApiError(
                    f"Failed to create/update {item_builder.item}. "
                    f"Status: {response.status_code}, Response: {response.text}"
                )

        except requests.exceptions.ConnectionError:
            raise OpenHabApiError(f"Connection to {self.base_url} failed. Is OpenHAB running?")
        except requests.exceptions.RequestException as e:
            raise OpenHabApiError(f"An error occurred: {e}")

    def create_or_update_rule(self, rule_builder: OpenHabRuleBuilder):
        """
        Takes an OpenHabRuleBuilder instance, builds the rule,
        and sends it to the OpenHAB API.

        Uses POST on /rules (creates or fails).
        
        Returns: tuple (success: bool, status: str) where status is "Created", "Skipped", or "Error"
        """
        rule_payload = rule_builder.build()
        rule_uid = rule_payload.get("uid")
        rule_name = rule_payload.get("name", "Unnamed Rule")

        if not rule_uid:
            raise OpenHabApiError("Rule payload must have a 'uid'.")

        # The correct endpoint for creating/updating rules from a payload
        # is POST /rules. The UID is in the payload.
        url = f"{self.base_url}/rules"

        try:
            response = requests.post(url, headers=self.headers, json=rule_payload, timeout=5)

            if response.status_code == 201: # 201 Created
                self._log_info(f"  [API] Created new rule: {rule_uid}")
                if self.logger:
                    self.logger.log_rule_uploaded(rule_uid, rule_name, "Created", "Successfully created rule")
                return True, "Created"
            elif response.status_code == 409: # Creation of the rule is refused. Rule with the same UID already exists.
                self._log_info(f"[API] Rule with {rule_uid} already exists. Ignoring rule creation.")
                self._log_info("To update rule, delete existing rule first")
                if self.logger:
                    self.logger.log_rule_uploaded(rule_uid, rule_name, "Skipped", "Rule already exists")
                return True, "Skipped"
            elif response.status_code == 400: # 400 Error
                raise OpenHabApiError("Creation of the rule is refused. Missing required parameter.")
            else:
                raise OpenHabApiError(
                    f"Failed to create/update {rule_builder.rule}. "
                    f"Status: {response.status_code}, Response: {response.text}"
                )

        except requests.exceptions.ConnectionError:
            raise OpenHabApiError(f"Connection to {self.base_url} failed. Is OpenHAB running?")
        except requests.exceptions.RequestException as e:
            raise OpenHabApiError(f"An error occurred: {e}")

    def get_all_rules(self) -> List[dict]:
        """
        Fetches all rules from the OpenHAB API.

        Uses GET on /rules. Returns a list of rule dictionaries.
        """
        url = f"{self.base_url}/rules"
        try:
            response = requests.get(url, headers=self.headers, timeout=5)
            if response.status_code == 200:
                self._log_info("[API] Fetched all rules successfully.")
                return response.json()
            elif response.status_code == 401:
                raise OpenHabApiError("Authentication failed. Check your API token.")
            else:
                raise OpenHabApiError(
                    f"Failed to get rules. Status: {response.status_code}, Response: {response.text}"
                )
        except requests.exceptions.RequestException as e:
            raise OpenHabApiError(f"An error occurred: {e}")

    def delete_all_items(self, tag_filter: Optional[str] = None):
        """
        Deletes all items from OpenHAB.

        If 'tag_filter' is provided (e.g., 'Migrated'), only items
        with that tag will be deleted.
        """
        self._log_info(f"\n--- Deleting All Items ---")
        try:
            all_items = self.get_all_items()
            items_to_delete = all_items

            if tag_filter:
                items_to_delete = [
                    item for item in all_items
                    if tag_filter in item.get("tags", [])
                ]
                self._log_info(f"Filter: Found {len(items_to_delete)} items with tag '{tag_filter}'.")
            else:
                self._log_info(f"[WARN] No filter specified. Deleting all {len(all_items)} items.")

            if not items_to_delete:
                self._log_info("No items to delete.")
                return

            deleted_count = 0
            failed_count = 0
            for item in items_to_delete:
                item_name = item.get("name")
                if not item_name:
                    continue

                delete_url = f"{self.base_url}/items/{item_name}"
                try:
                    del_response = requests.delete(delete_url, headers=self.headers, timeout=3)
                    if del_response.status_code == 200:
                        self._log_info(f"  [DELETED] Item: {item_name}")
                        deleted_count += 1
                    else:
                        self._log_error("DeleteItem", "delete_all_items", item_name, 
                                      f"Status code: {del_response.status_code}")
                        failed_count += 1
                except requests.exceptions.RequestException as e:
                    self._log_error("DeleteItem", "delete_all_items", item_name, str(e))
                    failed_count += 1

            self._log_info(f"Deleted {deleted_count} items, failed {failed_count}.")

        except OpenHabApiError as e:
            self._log_error("DeleteItems", "delete_all_items", "all", str(e))

    def delete_all_rules(self, tag_filter: Optional[str] = None):
        """
        Deletes all rules from OpenHAB.

        If 'tag_filter' is provided (e.g., 'Migrated'), only rules
        with that tag will be deleted.
        """
        self._log_info(f"\n--- Deleting All Rules ---")
        try:
            all_rules = self.get_all_rules()
            rules_to_delete = all_rules

            if tag_filter:
                rules_to_delete = [
                    rule for rule in all_rules
                    if tag_filter in rule.get("tags", [])
                ]
                self._log_info(f"Filter: Found {len(rules_to_delete)} rules with tag '{tag_filter}'.")
            else:
                self._log_info(f"[WARN] No filter specified. Deleting all {len(all_rules)} rules.")

            if not rules_to_delete:
                self._log_info("No rules to delete.")
                return

            deleted_count = 0
            failed_count = 0
            for rule in rules_to_delete:
                rule_uid = rule.get("uid")
                if not rule_uid:
                    continue

                delete_url = f"{self.base_url}/rules/{rule_uid}"
                try:
                    del_response = requests.delete(delete_url, headers=self.headers, timeout=3)
                    if del_response.status_code == 200:
                        self._log_info(f"  [DELETED] Rule: {rule_uid}")
                        deleted_count += 1
                    else:
                        self._log_error("DeleteRule", "delete_all_rules", rule_uid, 
                                      f"Status code: {del_response.status_code}")
                        failed_count += 1
                except requests.exceptions.RequestException as e:
                    self._log_error("DeleteRule", "delete_all_rules", rule_uid, str(e))
                    failed_count += 1

            self._log_info(f"Deleted {deleted_count} rules, failed {failed_count}.")

        except OpenHabApiError as e:
            self._log_error("DeleteRules", "delete_all_rules", "all", str(e))

    def get_all_addons(self) -> List[dict]:
        """
        Fetches all installed addons from the OpenHAB API.

        Uses GET on /addons. Returns a list of addon dictionaries.
        """
        url = f"{self.base_url}/addons"
        try:
            response = requests.get(url, headers=self.headers, timeout=5)
            if response.status_code == 200:
                self._log_info("[API] Fetched all addons successfully.")
                return response.json()
            elif response.status_code == 401:
                raise OpenHabApiError("Authentication failed. Check your API token.")
            else:
                raise OpenHabApiError(
                    f"Failed to get addons. Status: {response.status_code}, Response: {response.text}"
                )
        except requests.exceptions.RequestException as e:
            raise OpenHabApiError(f"An error occurred: {e}")

    def install_addon(self, addon_id: str) -> tuple[bool, str]:
        """
        Install an OpenHAB addon (binding).

        Args:
            addon_id: The addon ID to install (e.g., 'binding-http', 'binding-mqtt')

        Returns:
            tuple (success: bool, message: str)
        """
        # OpenHAB expects the full addon ID format: "binding-{binding_name}"
        if not addon_id.startswith('binding-'):
            addon_id = f"binding-{addon_id}"

        url = f"{self.base_url}/addons/{addon_id}/install"

        try:
            response = requests.post(url, headers=self.headers, timeout=10)

            if response.status_code == 200:
                self._log_info(f"[API] Successfully installed addon: {addon_id}")
                return True, "Installed"
            elif response.status_code == 404:
                error_msg = f"Addon {addon_id} not found in available addons"
                self._log_error("AddonInstall", "install_addon", addon_id, error_msg)
                return False, "Not Found"
            elif response.status_code == 409:
                # Already installed
                self._log_info(f"[API] Addon {addon_id} is already installed")
                return True, "Already Installed"
            else:
                error_msg = f"Status: {response.status_code}, Response: {response.text}"
                self._log_error("AddonInstall", "install_addon", addon_id, error_msg)
                return False, "Failed"

        except requests.exceptions.Timeout:
            error_msg = "Installation timed out (may still be installing in background)"
            self._log_error("AddonInstall", "install_addon", addon_id, error_msg)
            return False, "Timeout"
        except requests.exceptions.RequestException as e:
            self._log_error("AddonInstall", "install_addon", addon_id, str(e))
            return False, "Error"

    def is_addon_installed(self, addon_id: str) -> bool:
        """
        Check if an addon is installed.

        Args:
            addon_id: The addon ID to check

        Returns:
            True if installed, False otherwise
        """
        # OpenHAB expects the full addon ID format
        if not addon_id.startswith('binding-'):
            addon_id = f"binding-{addon_id}"

        try:
            addons = self.get_all_addons()
            for addon in addons:
                if addon.get('uid') == addon_id and addon.get('installed'):
                    return True
            return False
        except OpenHabApiError:
            return False

    def cleanup_all_resources(self): #, tag_filter: Optional[str] = 'Migrated'):
        """
        Deletes all rules and items created by this script.

        By default, only deletes items/rules with the 'Migrated' tag.
        Set tag_filter=None to delete EVERYTHING.
        """
        self._log_info(f"\n--- Starting Resource Cleanup ---")
        # if tag_filter:
        #     self._log_info(f"Targeting resources with tag: '{tag_filter}'")
        # else:
        #     self._log_info(f"[!!! WARNING !!!] No tag filter set. Will delete ALL rules and items.")
        #     # safety delay
        #     try:
        #         self._log_info("Continuing in 5 seconds...")
        #         time.sleep(5)
        #     except ImportError:
        #         pass # Continue without delay if time module isn't available

        # # Delete rules first, as they may depend on items
        # self.delete_all_rules(tag_filter=tag_filter)

        self._log_info("\n--- Cleaning Migrated Rules ---")
        self.delete_all_rules() #tag_filter='Migrated')

        self._log_info("\n--- Cleaning AutoCreated Items ---")
        self.delete_all_items() #tag_filter='AutoCreated')

        self._log_info("\n--- Cleanup Complete ---")
