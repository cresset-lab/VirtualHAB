import json


class OpenHabItemBuilder:
    """
    A builder class to fluently create OpenHAB item dictionaries
    matching the complex JSON structure.
    """
    def __init__(self, item_type, name, label):
        """
        Initialize the builder with the minimum required fields.
        """
        self.item = {
            "type": item_type,
            "name": name,
            "label": label,
            "category": None,
            "tags": [],
            "groupNames": [],
            "groupType": None,
            "function": None
        }


    @classmethod
    def from_json_str(cls, json_str):
        """
        Creates a builder instance from a JSON string.
        Useful for deserializing stored item definitions or API responses.
        """
        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON string: {e}")

        return OpenHabItemBuilder.from_json_data(data)


    @classmethod
    def from_json_data(cls, json_data):
        """
        Creates a builder instance from a JSON data.
        Useful for deserializing stored item definitions or API responses.
        """
        data = json_data
        # Handle if a list was passed (e.g. from a bulk fetch)
        if isinstance(data, list):
            if len(data) > 0:
                data = data[0]
            else:
                raise ValueError("JSON list is empty")

        # Extract core fields
        item_type = data.get("type", "Switch") # Default to Switch if type is missing
        name = data.get("name")
        label = data.get("label")

        if not name:
            raise ValueError("Item JSON must contain a 'name' field.")

        builder = cls(item_type, name, label)

        # Hydrate optional fields
        if "category" in data and data["category"]:
            builder.with_category(data["category"])

        if "tags" in data and data["tags"]:
            builder.with_tags(data["tags"])

        if "groupNames" in data and data["groupNames"]:
            builder.with_groups(data["groupNames"])

        if "groupType" in data and data["groupType"]:
            builder.with_group_type(data["groupType"])

        if "function" in data and data["function"]:
            func = data["function"]
            builder.with_function(func.get("name"), func.get("params"))

        return builder

    def with_category(self, category):
        """Adds a category to the item."""
        self.item["category"] = category
        return self # Return self for method chaining

    def with_tag(self, tag):
        """Adds a single tag to the item."""
        if tag not in self.item["tags"]:
            self.item["tags"].append(tag)
        return self

    def with_tags(self, tags_list):
        """Adds a list of tags to the item."""
        for tag in tags_list:
            self.with_tag(tag)
        return self

    def with_group(self, group_name):
        """Adds a single group name to the item."""
        if group_name not in self.item["groupNames"]:
            self.item["groupNames"].append(group_name)
        return self

    def with_groups(self, groups_list):
        """Adds a list of group names to the item."""
        for group in groups_list:
            self.with_group(group)
        return self
    
    def with_group_type(self, group_type):
        """Sets the group type (e.g., 'Switch', 'Number:AVG')."""
        self.item["groupType"] = group_type
        return self

    # Warning:(122, 33) Expected type 'None', got 'dict[str, list | Any]' instead
    def with_function(self, func_name, params_list=None):
        """
        Sets the aggregation function for a group item.
        Example: with_function("AVG", [])
        """
        self.item["function"] = {
            "name": func_name,
            "params": params_list if params_list is not None else []
        }
        return self

    def build(self):
        """
        Returns the final item dictionary.
        This method cleans up any None or empty list values for clarity.
        """
        final_item = self.item.copy()
        
        # Clean up optional fields that were not set
        if not final_item["category"]:
            del final_item["category"]
            
        if not final_item["tags"]:
            del final_item["tags"]
            
        if not final_item["groupNames"]:
            del final_item["groupNames"]
            
        if not final_item["groupType"]:
            del final_item["groupType"]
            
        if not final_item["function"]:
            del final_item["function"]
            
        # Return the item dictionary directly
        return final_item