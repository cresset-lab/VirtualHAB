import re


from openhab_api_rule_builder import OpenHabRuleBuilder
from rules_rule_parser import ParsedDslRule

# TODO: THIS MAPPER IS DOING TOO MUCH - MAYBE SPLIT PARSER JOBS INTO OWN CLASSES

# Regex for "Item <name> changed [to <state>] [from <state>]"
TRIGGER_CHANGE_REGEX = re.compile(
    r"Item\s+([^\s]+)\s+changed"
    r"(?:\s+from\s+([^\s]+))?"
    r"(?:\s+to\s+([^\s]+))?",
    re.IGNORECASE
)
# Regex for "Item <name> received [command <command>]"
TRIGGER_COMMAND_REGEX = re.compile(
    r"Item\s+([^\s]+)\s+received"
    r"(?:\s+command\s+([^\s]+))?",
    re.IGNORECASE
)


# --- "Simple Rule" Regex (for parsing `then` block) ---

# Matches a `then` block that is *only* a single if-statement
# e.g., if (condition) { action }
IF_BLOCK_REGEX = re.compile(
    r"^\s*if\s*\((.*?)\)\s*\{(.*?)\}\s*$", re.DOTALL
)
# Matches a `then` block that is an if-statement without braces
# e.g., if (condition) action
IF_NO_BRACE_REGEX = re.compile(
    r"^\s*if\s*\((.*?)\)\s*(.*?)$", re.DOTALL
)

# --- Condition Parsing Regex (inside the `if`) ---
ITEM_STATE_REGEX = re.compile(
    r"([a-zA-Z0-9_]+)\.state\s*(==|!=)\s*([a-zA-Z0-9_]+)"
)
# e.g., now.getHourOfDay >= 17 || now.getHourOfDay <= 6
TIME_RANGE_REGEX = re.compile(
    r"now\.getHourOfDay\s*([<>=]+)\s*(\d+)\s*(&&|\|\|)\s*now\.getHourOfDay\s*([<>=]+)\s*(\d+)"
)
# e.g., now.getHourOfDay >= 19
TIME_SINGLE_REGEX = re.compile(
    r"now\.getHourOfDay\s*([<>=]+)\s*(\d+)"
)

# --- Action Parsing Regex (inside the `if` block) ---
ACTION_SENDCMD_REGEX = re.compile(
    r"([a-zA-Z0-9_]+)\.sendCommand\((.*?)\)"
)
ACTION_POSTUPD_REGEX = re.compile(
    r"([a-zA-Z0-9_]+)\.postUpdate\((.*?)\)"
)

def _map_trigger_dsl_to_builder(trigger_dsl: str, builder: OpenHabRuleBuilder):
    """
    Parses a single DSL trigger string and adds it to the builder.
    """
    # Try "changed" regex
    match_change = TRIGGER_CHANGE_REGEX.search(trigger_dsl)
    if match_change:
        item_name, old_state, new_state = match_change.groups()
        builder.add_item_state_change_trigger(
            item_name=item_name.strip(),
            new_state=new_state.strip() if new_state else None,
            old_state=old_state.strip() if old_state else None,
            label=trigger_dsl
        )
        return

    # Try "received command" regex
    match_command = TRIGGER_COMMAND_REGEX.search(trigger_dsl)
    if match_command:
        item_name, command = match_command.groups()
        builder.add_item_command_trigger(
            item_name=item_name.strip(),
            command=command.strip() if command else None,
            label=trigger_dsl
        )
        return

    print(f"  [WARN] Skipping unknown trigger format: '{trigger_dsl}'")


def _try_parse_simple_rule(builder: OpenHabRuleBuilder, action_dsl: str) -> bool:
    """
    Tries to parse the `then` block as a simple "if/then" rule.
    If successful, it adds conditions and actions to the builder and returns True.
    If the rule is complex, it returns False.
    """
    condition_text = None
    action_text = None

    # Try to match `if (...) { ... }`
    if_match = IF_BLOCK_REGEX.match(action_dsl)
    if if_match:
        condition_text, action_text = if_match.groups()
    else:
        # Try to match `if (...) ...` (no braces)
        if_no_brace_match = IF_NO_BRACE_REGEX.match(action_dsl)
        if if_no_brace_match:
            condition_text, action_text = if_no_brace_match.groups()

    if condition_text is None:
        # This is not a simple if-statement rule
        return False

    # We have a simple rule. Now parse its parts. ---
    try:
        # 1. Parse Conditions
        conditions_found = _parse_conditions(builder, condition_text.strip())

        # 2. Parse Actions
        actions_found = _parse_actions(builder, action_text.strip())

        # If we couldn't parse either part, it's not a simple rule
        if not conditions_found or not actions_found:
            return False

        return True

    except Exception as e:
        # Parsing failed, treat as complex rule
        print(f"  [DEBUG] Failed to parse simple rule: {e}")
        return False


def _parse_conditions(builder: OpenHabRuleBuilder, condition_text: str) -> bool:
    """Parses condition string and adds to builder. Returns True if successful."""
    found_any = False

    # Split conditions by "&&"
    # Note: This is a simple parser, doesn't handle complex "||" logic well
    # unless it's part of a time range.
    dsl_conditions = [c.strip() for c in condition_text.split("&&")]

    for cond in dsl_conditions:
        cond = cond.strip("()") # Clean up parenthesis

        # Try Item State: e.g., NightState.state == ON
        state_match = ITEM_STATE_REGEX.search(cond)
        if state_match:
            item, op, state = state_match.groups()
            if op == "==": # Only support "==" for now
                builder.add_item_state_condition(item, state, label=cond)
                found_any = True
                continue # Go to next condition

        # Try Time Range: e.g., now.getHourOfDay >= 17 || now.getHourOfDay <= 6
        range_match = TIME_RANGE_REGEX.search(cond)
        if range_match:
            op1, h1, logic, op2, h2 = range_match.groups()
            # Check for "between X and Y"
            if (op1 in (">", ">=") and op2 in ("<", "<=")) or \
                    (op2 in (">", ">=") and op1 in ("<", "<=")):
                start_h = h1 if (op1 in (">", ">=")) else h2
                end_h = h2 if (op2 in ("<", "<=")) else h1
                builder.add_time_of_day_condition(f"{int(start_h):02d}:00", f"{int(end_h):02d}:00", label=cond)
                found_any = True
                continue

        # Try Single Time: e.g., now.getHourOfDay >= 19
        single_time_match = TIME_SINGLE_REGEX.search(cond)
        if single_time_match:
            op, hour = single_time_match.groups()
            if op in (">", ">="):
                builder.add_time_of_day_condition(f"{int(hour):02d}:00", "23:59", label=cond)
                found_any = True
            elif op in ("<", "<="):
                builder.add_time_of_day_condition("00:00", f"{int(hour):02d}:00", label=cond)
                found_any = True
            continue

    return found_any

def _parse_actions(builder: OpenHabRuleBuilder, action_text: str) -> bool:
    """Parses action string and adds to builder. Returns True if successful."""
    found_any = False

    # Find all sendCommand actions
    for item, command in ACTION_SENDCMD_REGEX.findall(action_text):
        builder.add_item_command_action(item, command)
        found_any = True

    # Find all postUpdate actions
    for item, state in ACTION_POSTUPD_REGEX.findall(action_text):
        builder.add_item_post_update_action(item, state)
        found_any = True

    return found_any

def map_rule_to_builder(parsed_rule: ParsedDslRule) -> OpenHabRuleBuilder:
    """
    Converts a single ParsedDslRule into a configured OpenHabRuleBuilder.
    """
    builder = OpenHabRuleBuilder(uid=parsed_rule.uid, name=parsed_rule.name)
    builder.with_description(f"Migrated from .rules file. Original name: {parsed_rule.name}")
    builder.with_tag("Migrated")

    #  Map Triggers
    for trigger_dsl in parsed_rule.triggers_dsl:
        _map_trigger_dsl_to_builder(trigger_dsl, builder)

    if not builder.rule["triggers"]:
        print(f"  [WARN] No map-able triggers found for rule '{parsed_rule.name}'.")

    # Try to parse simple Conditions/Actions
    is_simple_rule = _try_parse_simple_rule(builder, parsed_rule.actions_dsl)

    if is_simple_rule:
        print(f"  [INFO] Successfully migrated as 'simple' rule with native conditions/actions.")
    else:
        # Fallback for complex rules
        print(f"  [INFO] Migrating as 'complex' rule (wrapping 'then' block in a script).")
        builder.add_script_action(
            script_text=parsed_rule.actions_dsl,
            script_type="application/vnd.openhab.dsl.rule",
            label="Run migrated DSL script"
        )

    return builder

