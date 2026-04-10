from rules_item_guesser import guess_item_type, get_category_from_name
from openhab_api_item_builder import OpenHabItemBuilder
#
# class RulesItemToOpenHabApiItemMapper:
#     def __init__(self, parsed_item):
#         self.parsed_item = parsed_item


def _rules_item_to_openhab_api_item_mapper(parsed_rules_item_name, parsed_rules_item_data):
    """
    maps parsed rules' item from rule file to item builder that openhab api client accepts

    :param parsed_rules_item_name:
    :param parsed_rules_item_data:
    :return:
    """
    # Add name to data for better type guessing
    parsed_rules_item_data['name'] = parsed_rules_item_name
    item_type = guess_item_type(parsed_rules_item_data)
    item_label = f"Virtual: {parsed_rules_item_name.replace('_', ' ')}"
    item_category = get_category_from_name(parsed_rules_item_name, item_type)

    print(f"- Creating '{parsed_rules_item_name}' (Type: {item_type}, Category: {item_category})")

    builder = OpenHabItemBuilder(item_type, parsed_rules_item_name, item_label) \
        .with_tag("VirtualItem") \
        .with_tag("AutoCreated")

    if item_category:
        builder.with_category(item_category)

    return builder

def rules_items_to_openhab_api_items_mapper(parsed_rule_items):
    """
    maps parsed rules' items from rule files to item builder that openhab api client accepts

    :param parsed_rule_items:
    :return: list(OpenHabItemBuilder)
    """
    parsed_rule_item_names = set(parsed_rule_items.keys())
    api_item_builders = []
    print(parsed_rule_items)

    for parsed_rule_item_name in parsed_rule_item_names:
        parsed_rule_item_data = parsed_rule_items[parsed_rule_item_name]
        builder = _rules_item_to_openhab_api_item_mapper(parsed_rule_item_name, parsed_rule_item_data)
        api_item_builders.append(builder)

    return api_item_builders