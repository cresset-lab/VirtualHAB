from rules_rule_parser import DslRuleParser
from rules_rule_to_api_rule_mapper import map_rule_to_builder


def get_rule_builders_from_rules_dataset(files):

    parsed_rules_data = []

    for file_path in files:
        parser = DslRuleParser(file_path)
        parsed_rules_data.extend(parser.parse())

    if not parsed_rules_data:
        print("No rules found in rule files. Exiting.")
        return

    return [map_rule_to_builder(rule) for rule in parsed_rules_data]
