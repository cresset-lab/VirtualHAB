import os
import re
import sys

from typing import List

class ParsedDslRule:
    """
    A data class to hold the components of a single rule
    parsed from a .rules file.
    """
    def __init__(self, name: str, uid: str, triggers_dsl: List[str], actions_dsl: str):
        self.name = name
        self.uid = uid
        self.triggers_dsl = triggers_dsl
        self.actions_dsl = actions_dsl

    def __repr__(self) -> str:
        return f"ParsedDslRule(name='{self.name}', uid='{self.uid}')"

class DslRuleParser:
    """
    Parses a .rules file and extracts a list of ParsedDslRule objects.
    """
    # Regex to find a complete rule block
    RULE_BLOCK_REGEX = re.compile(
        r"rule\s+\"([^\"]+)\"\s*\n" # 1: Rule Name
        r"\s*when\s*\n"
        r"(.*?)"                     # 2: Trigger block
        r"\s*then\s*\n"
        r"(.*?)"                     # 3: Action block
        r"\s*end\b",                 # Needs \b to not match "vendor"
        re.DOTALL | re.IGNORECASE
    )

    # Regex to find individual triggers
    TRIGGER_REGEX = re.compile(r"Item\s+(.*?)(?:changed|received|updated)", re.IGNORECASE)

    def __init__(self, file_path: str):
        self.file_path = file_path
        self.file_basename = os.path.splitext(os.path.basename(file_path))[0]

    def parse(self) -> List[ParsedDslRule]:
        """
        Reads the file content and returns a list of parsed rule objects.
        """
        print(f"Parsing rule file: {self.file_path}")
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except FileNotFoundError:
            print(f"  [ERROR] File not found: {self.file_path}", file=sys.stderr)
            return []
        except Exception as e:
            print(f"  [ERROR] Could not read file {self.file_path}: {e}", file=sys.stderr)
            return []

        parsed_rules = []
        for i, match in enumerate(self.RULE_BLOCK_REGEX.finditer(content), 1):
            rule_name, trigger_block, action_block = match.groups()

            # Sanitize blocks
            trigger_block_cleaned = self._clean_block(trigger_block)
            action_block_cleaned = self._clean_block(action_block)

            # Extract individual triggers
            triggers_dsl = [
                trigger.strip() for trigger in trigger_block_cleaned.split('\n')
                if self.TRIGGER_REGEX.search(trigger)
            ]

            # Generate a unique UID
            sane_name = re.sub(r'[^a-zA-Z0-9_]', '', rule_name.replace(' ', '_'))
            uid = f"{self.file_basename}_{sane_name}_{i}"

            parsed_rules.append(
                ParsedDslRule(
                    name=rule_name,
                    uid=uid,
                    triggers_dsl=triggers_dsl,
                    actions_dsl=action_block_cleaned
                )
            )

        print(f"  Parsed {len(parsed_rules)} rules.")
        return parsed_rules

    def _clean_block(self, block_content: str) -> str:
        """Removes comments and excess whitespace from a rule block."""
        lines = []
        for line in block_content.split('\n'):
            line_without_comment = line.split('//')[0].strip()
            if line_without_comment:
                lines.append(line_without_comment)
        return "\n".join(lines)
