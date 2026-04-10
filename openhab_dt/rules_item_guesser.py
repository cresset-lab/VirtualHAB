# TODO: Guesser can be replaced with an AI api call to figure out item type and category maybe

def guess_item_type(data):
    """
    Makes an educated guess about the item type based on its usages, casts, and name patterns.

    Priority order (highest to lowest):
    1. Constructor commands (NEW DateTimeType, etc.)
    2. Explicit casts (as DateTimeType, etc.)
    3. OPEN/CLOSED commands → Contact
    4. Specific name patterns (kontakt, zeitpunkt, farbe, etc.)
    5. Mode/State patterns → String (unless ON/OFF present)
    6. Dimmer patterns (decke, lautstaerke, spots, _w suffix for lights)
    7. Number patterns (power, chatid, index, animation, battery)
    8. Player/Rollershutter commands
    9. ON/OFF commands → Switch
    10. Fallback based on usage
    """
    usages = data.get('usages', set())
    commands = data.get('commands', set())
    casts = data.get('casts', set())
    item_name = data.get('name', '')
    name_lower = item_name.lower()

    # --- PRIORITY 1: Constructor Commands (Strongest Signal) ---
    for cmd in commands:
        if "NEW DATETIMETYPE" in cmd:
            return "DateTime"
        if "NEW HSBTYPE" in cmd:
            return "Color"
        if "NEW PERCENTTYPE" in cmd:
            return "Dimmer"
        if "NEW STRINGTYPE" in cmd:
            return "String"
        if "NEW DECIMALTYPE" in cmd:
            return "Number"

    # --- PRIORITY 2: Explicit Casts (Strong Signal) ---
    if 'DateTimeType' in casts:
        return "DateTime"
    if 'HSBType' in casts:
        return "Color"
    if 'PercentType' in casts:
        return "Dimmer"
    if 'StringType' in casts:
        return "String"
    if 'OnOffType' in casts:
        return "Switch"
    if 'DecimalType' in casts or 'Number' in casts:
        return "Number"

    # --- PRIORITY 3: OPEN/CLOSED Commands (Definitive Contact) ---
    if commands.intersection({'OPEN', 'CLOSED'}):
        return "Contact"

    # --- PRIORITY 4: Contact Patterns (German: Kontakt, Tuer=door, Fenster=window) ---
    if ('kontakt' in name_lower or '_contact' in name_lower or
        'tuer_' in name_lower or '_tuer' in name_lower or
        'fenster_' in name_lower or '_fenster' in name_lower or
        ('door' in name_lower and ('_' in name_lower or 'Door' in item_name)) or
        ('window' in name_lower and '_' in name_lower)):
        return "Contact"

    # --- PRIORITY 5: DateTime Patterns ---
    # zeitpunkt = point in time (German), endezeit = end time, startzeit = start time
    if (name_lower.endswith('_date') or name_lower.endswith('_time') or
        '_last_update' in name_lower or '_timestamp' in name_lower or
        'zeitpunkt' in name_lower or 'endezeit' in name_lower or 'startzeit' in name_lower):
        # Exception: measurement times without _date are Number:Time dimension
        if (('_start_time' in name_lower or '_end_time' in name_lower or 'runtime' in name_lower)
            and '_date' not in name_lower and 'zeitpunkt' not in name_lower):
            return "Number"
        return "DateTime"

    # --- PRIORITY 6: Color Patterns ---
    # German: Farbe = color, Lichtfarbe = light color
    if (('_farbe' in name_lower or 'farbe_' in name_lower or 'lichtfarbe' in name_lower or
         '_color' in name_lower or 'color_' in name_lower or
         '_rgbw' in name_lower or 'rgbw_' in name_lower or
         ('_rgb' in name_lower and not '_rgb_' in name_lower)) and  # _rgb but not _rgb_something
        '_animation' not in name_lower and '_hell' not in name_lower and
        '_index' not in name_lower):  # but not animation, brightness, or index variants
        return "Color"

    # --- PRIORITY 7: Group Type ---
    if (item_name == 'HomBot' or item_name.endswith('_Group') or item_name.endswith('_Gruppe') or
        item_name.endswith('_group') or item_name.endswith('_gruppe') or
        (item_name.startswith('g') and len(item_name) > 1 and item_name[1].isupper() and
         not item_name.startswith('garten'))):  # gItemName pattern but not garden
        return "Group"

    # --- PRIORITY 8: Mode/State/Status String Patterns ---
    # German: Modus = mode, Status = status, Anzeige = display
    if ('_mode' in name_lower or '_modus' in name_lower or 'mode_' in name_lower or
        '_status' in name_lower or 'status_' in name_lower or
        'display' in name_lower or 'anzeige' in name_lower or
        '_text' in name_lower or '_message' in name_lower or '_nachricht' in name_lower or
        '_command' in name_lower or '_request' in name_lower or '_cmd' in name_lower or
        'ical' in name_lower or 'calendar' in name_lower or
        '_error' in name_lower or 'error_' in name_lower or 'fehler' in name_lower):
        # If it has ON/OFF commands, it's a Switch
        if commands.intersection({'ON', 'OFF'}):
            return "Switch"
        return "String"

    # State pattern needs special handling - could be String, Number, or Switch
    if '_state' in name_lower or '_zustand' in name_lower or 'state_' in name_lower:
        # If it has ON/OFF, it's a Switch
        if commands.intersection({'ON', 'OFF'}):
            return "Switch"
        # Connection/error states are often String enums or Number codes
        if ('connection' in name_lower or 'verbindung' in name_lower):
            return "String"  # Connection states are usually String enums
        # Otherwise default to String for state enums
        return "String"

    # --- PRIORITY 9: Number Patterns (Measurements, IDs, Indices) - CHECK BEFORE DIMMER ---
    # German: Batterie = battery, Energie = energy, Leistung = power, Qualität = quality
    # NOTE: This must come before Dimmer patterns to avoid K_ room prefix conflicts
    if (# Power/Energy measurements
        '_power' in name_lower or 'power_' in name_lower or 'leistung' in name_lower or
        '_energie' in name_lower or 'energie_' in name_lower or 'energy_' in name_lower or
        '_watt' in name_lower or 'watt_' in name_lower or '_kwh' in name_lower or
        # Battery levels
        'batterie' in name_lower or 'battery' in name_lower or '_akku' in name_lower or
        # IDs and indices
        'chatid' in name_lower or 'chat_id' in name_lower or '_id' in name_lower.split('_')[-1] or
        '_index' in name_lower or 'index_' in name_lower or
        '_number' in name_lower or 'number_' in name_lower or
        # Animations and counters
        '_animation' in name_lower or 'animation_' in name_lower or
        '_counter' in name_lower or 'counter_' in name_lower or '_count' in name_lower or
        # Quality measurements
        ('quality' in name_lower and ('air' in name_lower or 'luft' in name_lower)) or
        'qualitaet' in name_lower or 'qualität' in name_lower or
        'airquality' in name_lower or 'luftqualitaet' in name_lower or
        # Temperature, humidity, etc without explicit type
        ('temp' in name_lower and '_' in name_lower and not name_lower.startswith('temp')) or
        ('humidity' in name_lower or 'feucht' in name_lower or 'feuchte' in name_lower) or
        ('lux' in name_lower and '_' in name_lower) or
        # Setpoints and actuals (German: Soll = target/setpoint, Ist = actual)
        '_soll' in name_lower or 'soll_' in name_lower or '_setpoint' in name_lower or
        '_ist' in name_lower or 'ist_' in name_lower or '_actual' in name_lower or
        # Thresholds and limits (German: Schwellwert = threshold, Grenzwert = limit)
        '_threshold' in name_lower or 'threshold_' in name_lower or
        'schwellwert' in name_lower or 'grenzwert' in name_lower or
        '_limit' in name_lower or 'limit_' in name_lower or
        '_min' in name_lower or '_max' in name_lower or
        # Flow, pressure, distance
        '_flow' in name_lower or 'flow_' in name_lower or
        '_pressure' in name_lower or 'pressure_' in name_lower or 'druck' in name_lower or
        '_distance' in name_lower or 'distance_' in name_lower or 'abstand' in name_lower or
        # Percentage values (not dimmer)
        ('_percent' in name_lower or 'percent_' in name_lower or '_prozent' in name_lower) and
        not any(x in name_lower for x in ['dimm', 'bright', 'volume', 'laut'])):
        return "Number"

    # --- PRIORITY 10: Dimmer Patterns for Lights and Volume ---
    # German: Decke = ceiling, Lautstaerke = volume, Helligkeit = brightness
    # Lampe = lamp, Licht = light, Beleuchtung = lighting, Spots = spots
    if (# Ceiling lights with room prefixes
        ('decke' in name_lower and ('_w' in name_lower or 'licht' in name_lower or
         name_lower.startswith('eg_') or name_lower.startswith('og_') or
         name_lower.startswith('k_') or name_lower.startswith('dg_'))) or
        # Volume/brightness controls
        'lautstaerke' in name_lower or 'lautstärke' in name_lower or
        'helligkeit' in name_lower or 'brightness' in name_lower or
        '_volume' in name_lower or 'volume_' in name_lower or
        # Light fixtures
        'spots' in name_lower or 'spot_' in name_lower or
        ('lamp' in name_lower and ('dimm' in name_lower or '_w' in name_lower)) or
        # Specific light types that are dimmable
        ('licht' in name_lower and ('insel' in name_lower or 'haengeschrank' in name_lower or
         'strip' in name_lower or 'schrank' in name_lower or 'treppe' in name_lower)) or
        # _W suffix for watt/white lights (often dimmable)
        (name_lower.endswith('_w') and ('eg_' in name_lower or 'og_' in name_lower or 'k_' in name_lower)) or
        # Dimmer keyword
        'dimmer' in name_lower or '_dim' in name_lower or
        # Bypass/Damper patterns
        '_bypass' in name_lower or 'bypass_' in name_lower or
        '_damper' in name_lower or 'damper_' in name_lower or
        # Level controls
        '_level' in name_lower or 'level_' in name_lower):
        return "Dimmer"

    # --- PRIORITY 10.5: Rollershutter/Blind Patterns ---
    # German: Rolladen = shutter, Jalousie = blind, Rollo = roller blind
    if ('rolladen' in name_lower or 'jalousie' in name_lower or 'rollo' in name_lower or
        'rollershutter' in name_lower or 'roller_shutter' in name_lower or
        ('blind' in name_lower and '_' in name_lower) or
        ('shutter' in name_lower and '_' in name_lower) or
        'sonnenschutz' in name_lower or  # sun protection
        ('shade' in name_lower and '_' in name_lower)):
        return "Rollershutter"

    # --- PRIORITY 11: Player/Rollershutter Commands ---
    if commands.intersection({'PLAY', 'PAUSE', 'NEXT', 'PREVIOUS'}):
        return "Player"
    if commands.intersection({'UP', 'DOWN', 'STOP', 'MOVE'}):
        return "Rollershutter"

    # --- PRIORITY 12: ON/OFF Commands → Switch ---
    if commands.intersection({'ON', 'OFF'}):
        return "Switch"

    # --- PRIORITY 13: String Inference from Usage ---
    if 'postUpdate' in usages:
        for cmd in commands:
            if "STRING::FORMAT" in cmd or ".TOSTRING" in cmd or '"' in cmd or "'" in cmd:
                return "String"

    # --- PRIORITY 14: Fallback Based on State Access ---
    if 'state' in usages:
        # Items with Auge (eye/sensor), Sensor, Melder (detector) are often switches or numbers
        if ('auge' in name_lower or 'sensor' in name_lower or 'melder' in name_lower or
            'detector' in name_lower or 'motion' in name_lower or 'presence' in name_lower or
            'praesenz' in name_lower):
            return "Switch"
        # Default for state access is Number (for comparisons/math)
        return "Number"

    # --- PRIORITY 14.5: Switch Patterns (Timers, Buttons, Simple Controls) ---
    # German: Timer, Schalter = switch, Taste = button, Knopf = button
    if ('_timer' in name_lower or 'timer_' in name_lower or
        '_button' in name_lower or 'button_' in name_lower or
        '_taste' in name_lower or 'taste_' in name_lower or
        '_knopf' in name_lower or 'knopf_' in name_lower or
        '_schalter' in name_lower or 'schalter_' in name_lower or
        '_relay' in name_lower or 'relay_' in name_lower or
        '_valve' in name_lower or 'valve_' in name_lower or 'ventil' in name_lower or
        '_pump' in name_lower or 'pump_' in name_lower or 'pumpe' in name_lower or
        '_heater' in name_lower or 'heater_' in name_lower or 'heizung' in name_lower or
        '_fan' in name_lower or 'fan_' in name_lower or 'luefter' in name_lower or
        # Presence/occupancy
        '_occupied' in name_lower or 'occupied_' in name_lower or
        '_active' in name_lower or 'active_' in name_lower or
        '_enabled' in name_lower or 'enabled_' in name_lower or
        # Alarm/alert patterns
        '_alarm' in name_lower or 'alarm_' in name_lower or
        '_alert' in name_lower or 'alert_' in name_lower or
        # Simple light switches (not dimmable)
        ('light' in name_lower and not any(x in name_lower for x in ['dimm', 'level', 'bright']))):
        return "Switch"

    # --- PRIORITY 15: Absolute Fallback ---
    return "Switch"


def get_category_from_name(item_name, item_type):
    """
    Tries to guess a category icon from the item name.
    """
    name_lower = item_name.lower()
    if "light" in name_lower or "luz" in name_lower or "lamp" in name_lower:
        return "light"
    if "temp" in name_lower:
        return "temperature"
    if "lock" in name_lower:
        return "lock"
    if "motion" in name_lower or "presenca" in name_lower:
        return "motion"
    if "door" in name_lower:
        return "door"
    if "print" in name_lower:
        return "printer"
    if "time" in name_lower or "date" in name_lower:
        return "time"

    # Default category based on type
    if item_type == "Switch":
        return "switch"
    if item_type == "Number":
        return "number"
    if item_type == "DateTime":
        return "time"

    return None # No category

