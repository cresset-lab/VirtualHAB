from typing import Optional


class OpenHabRuleBuilder:
    """
    A builder class to fluently create OpenHAB rule dictionaries
    for the /rules API endpoint.
    """
    def __init__(self, uid, name):
        """
        Initialize the builder with the minimum required fields for a rule.
        """
        self.rule = {
            "uid": uid,
            "name": name,
            "triggers": [],
            "conditions": [],
            "actions": [],
            "tags": [],
            "visibility": "VISIBLE",
            "description": None,
            "configuration": {},
        }
        self.trigger_count = 0
        self.action_count = 0
        self.condition_count = 0

    def with_description(self, description):
        """Adds an optional description to the rule."""
        self.rule["description"] = description
        return self

    def with_visibility(self, visibility):
        """Sets the rule visibility (e.g., 'VISIBLE', 'HIDDEN')."""
        self.rule["visibility"] = visibility
        return self

    def with_tag(self, tag):
        """Adds a single tag to the rule."""
        if tag not in self.rule["tags"]:
            self.rule["tags"].append(tag)
        return self

    def with_tags(self, tags_list):
        """Adds a list of tags to the rule."""
        for tag in tags_list:
            self.with_tag(tag)
        return self

    def with_configuration(self, config_dict):
        """Sets the rule's top-level configuration object."""
        self.rule["configuration"] = config_dict
        return self

    def _next_id(self, type_prefix: str) -> str:
        """Generates a unique ID for a module within the rule."""
        if type_prefix == "trigger":
            self.trigger_count += 1
            return f"{type_prefix}_{self.trigger_count}"
        elif type_prefix == "action":
            self.action_count += 1
            return f"{type_prefix}_{self.action_count}"
        elif type_prefix == "condition":
            self.condition_count += 1
            return f"{type_prefix}_{self.condition_count}"
        return f"unknown_{self.trigger_count + self.action_count + self.condition_count}"

    def add_item_command_trigger(self, item_name: str, command: Optional[str] = None, label: Optional[str] = None, id: Optional[str] = None):
        """Helper to add a common 'Item received command' trigger."""
        config = {"itemName": item_name}
        if command:
            config["command"] = command

        trigger = {
            "id": id or self._next_id("trigger"),
            "type": "core.ItemCommandTrigger",
            "label": label or f"{item_name} received command",
            "configuration": config
        }
        self.rule["triggers"].append(trigger)
        return self

    def add_item_state_change_trigger(self, item_name: str, new_state: Optional[str] = None, old_state: Optional[str] = None, label: Optional[str] = None, id: Optional[str] = None):
        """Helper to add a common 'Item changed state' trigger."""
        config = {"itemName": item_name}
        if new_state:
            config["state"] = new_state
        if old_state:
            config["previousState"] = old_state

        trigger = {
            "id": id or self._next_id("trigger"),
            "type": "core.ItemStateChangeTrigger",
            "label": label or f"{item_name} changed",
            "configuration": config
        }
        self.rule["triggers"].append(trigger)
        return self

    # --- New Condition Helpers ---

    def add_item_state_condition(self, item_name: str, state: str, label: Optional[str] = None, id: Optional[str] = None):
        """Helper to add an 'Item has state' condition."""
        condition = {
            "id": id or self._next_id("condition"),
            "type": "core.ItemStateCondition",
            "label": label or f"{item_name} is {state}",
            "configuration": {
                "itemName": item_name,
                "state": state,
                "operator": "="
            }
        }
        self.rule["conditions"].append(condition)
        return self

    def add_time_of_day_condition(self, start_time: str, end_time: str, label: Optional[str] = None, id: Optional[str] = None):
        """Helper to add a 'Time of day' condition."""
        condition = {
            "id": id or self._next_id("condition"),
            "type": "core.TimeOfDayCondition",
            "label": label or f"Time is between {start_time} and {end_time}",
            "configuration": {
                "startTime": start_time, # "HH:MM"
                "endTime": end_time      # "HH:MM"
            }
        }
        self.rule["conditions"].append(condition)
        return self

    # --- Action Helpers ---

    def add_script_action(self, script_text: str, script_type: str = "application/vnd.openhab.dsl.rule", label: Optional[str] = None, id: Optional[str] = None):
        """Helper to add a 'run script' action."""
        action = {
            "id": id or self._next_id("action"),
            "type": "script.ScriptAction",
            "label": label or "Run script",
            "configuration": {
                "type": script_type,
                "script": script_text
            }
        }
        self.rule["actions"].append(action)
        return self

    def add_item_command_action(self, item_name: str, command: str, label: Optional[str] = None, id: Optional[str] = None):
        """Helper to add an 'Item send command' action."""
        action = {
            "id": id or self._next_id("action"),
            "type": "core.ItemCommandAction",
            "label": label or f"Send {command} to {item_name}",
            "configuration": {
                "itemName": item_name,
                "command": command
            }
        }
        self.rule["actions"].append(action)
        return self

    def add_item_post_update_action(self, item_name: str, state: str, label: Optional[str] = None, id: Optional[str] = None):
        """Helper to add an 'Item post update' action."""
        action = {
            "id": id or self._next_id("action"),
            "type": "core.ItemStateUpdateAction",
            "label": label or f"Update {item_name} to {state}",
            "configuration": {
                "itemName": item_name,
                "state": state
            }
        }
        self.rule["actions"].append(action)
        return self

    def add_trigger(self, trigger_dict: dict):
        """Adds a fully-formed trigger dictionary."""
        if "id" not in trigger_dict:
            trigger_dict["id"] = self._next_id("trigger")
        self.rule["triggers"].append(trigger_dict)
        return self

    def add_condition(self, condition_dict: dict):
        """Adds a fully-formed condition dictionary."""
        if "id" not in condition_dict:
            condition_dict["id"] = self._next_id("condition")
        self.rule["conditions"].append(condition_dict)
        return self

    def add_action(self, action_dict: dict):
        """Adds a fully-formed action dictionary."""
        if "id" not in action_dict:
            action_dict["id"] = self._next_id("action")
        self.rule["actions"].append(action_dict)
        return self

    def build(self) -> dict:
        """
        Returns the final rule dictionary.
        This method cleans up any None or empty list values for clarity.
        """
        final_rule = {k: v for k, v in self.rule.items() if v} # Remove None/empty

        # Ensure minimum structure
        if "uid" not in final_rule: final_rule["uid"] = "default_uid"
        if "name" not in final_rule: final_rule["name"] = "Default Name"

        return final_rule