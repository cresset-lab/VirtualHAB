import re
import sys

from collections import defaultdict

class RuleFileItemParser:
    """
    Scrapes .rules files to find all item names and their usages.
    """

    # Regex patterns to find item usages

    # 1. Trigger: Item <ItemName> ...
    PAT_TRIGGER = re.compile(r"Item\s+([a-zA-Z0-9_]+)")

    # 2. Method: <ItemName>.sendCommand(...) or <ItemName>.postUpdate(...)
    PAT_METHOD = re.compile(r"([a-zA-Z0-9_]+)\.(sendCommand|postUpdate)\s*\((.*?)\)")

    # 3. Procedural: sendCommand(<ItemName>, ...) or postUpdate(<ItemName>, ...)
    #    Captures "sendCommand(LivingRoom_Lamp, ON)"
    PAT_PROCEDURAL = re.compile(r"(sendCommand|postUpdate)\s*\(\s*([a-zA-Z0-9_]+)\s*,")

    # 4. State: <ItemName>.state
    #    UPDATED: Negative lookbehind (?<![#:]) prevents matching things like "event"
    #    in "astro:sun:home:set#event.state"
    PAT_STATE = re.compile(r"(?<![#:])\b([a-zA-Z0-9_]+)\.state")

    # 5. Casting Detection (NEW): <ItemName>.state as <Type>
    #    Captures "OctoprintJobPrintTimeLeft.state as DecimalType" -> ('OctoprintJobPrintTimeLeft', 'DecimalType')
    PAT_CAST = re.compile(r"([a-zA-Z0-9_]+)\.state\s+as\s+([a-zA-Z0-9_]+)")

    # 6. Function: postUpdate(<ItemName>, ...) - covered by PAT_PROCEDURAL largely, but kept for safety
    PAT_FUNC = re.compile(r"postUpdate\(\s*([a-zA-Z0-9_]+)\s*,")

    def __init__(self, file_paths):
        self.file_paths = file_paths
        # Stores item usages:
        # {'ItemName': {
        #    'usages': {'sendCommand', 'state', 'trigger'},
        #    'commands': {'ON', 'OFF', 'new DateTimeType...'},
        #    'casts': {'DecimalType', 'StringType'}
        # }}
        self.item_data = defaultdict(lambda: defaultdict(set))

    def parse_files(self):
        """
        Reads all specified rule files and extracts item data.
        """
        print(f"Parsing {len(self.file_paths)} rule file(s)...")
        for file_path in self.file_paths:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                    # 1. Triggers
                    for item_name in self.PAT_TRIGGER.findall(content):
                        self.item_data[item_name]['usages'].add('trigger')

                    # 2. Method Calls (Item.sendCommand)
                    for item_name, method, args in self.PAT_METHOD.findall(content):
                        self.item_data[item_name]['usages'].add(method)
                        if args:
                            self.item_data[item_name]['commands'].add(args.upper())

                    # 3. Procedural Calls (sendCommand(Item, Value))
                    for method, item_name in self.PAT_PROCEDURAL.findall(content):
                        self.item_data[item_name]['usages'].add(method)
                        # Note: Extracting args from procedural is harder with regex,
                        # assuming Switch type for now based on method usage.

                    # 4. State Access
                    for item_name in self.PAT_STATE.findall(content):
                        # Double check we didn't accidentally catch a keyword
                        if item_name not in ["now", "String", "Math"]:
                            self.item_data[item_name]['usages'].add('state')

                    # 5. Explicit Casting (NEW)
                    for item_name, cast_type in self.PAT_CAST.findall(content):
                        self.item_data[item_name]['casts'].add(cast_type)

                    # 6. Legacy/Duplicate check
                    for item_name in self.PAT_FUNC.findall(content):
                        self.item_data[item_name]['usages'].add('postUpdate')

            except FileNotFoundError:
                print(f"  [WARN] File not found, skipping: {file_path}", file=sys.stderr)
            except Exception as e:
                print(f"  [ERROR] Could not parse {file_path}: {e}", file=sys.stderr)

        print(f"Parsing complete. Found {len(self.item_data)} unique items.")
        return self.item_data
