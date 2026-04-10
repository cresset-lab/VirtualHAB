"""
Rules Binding Parser Module
Scrapes .rules files to identify OpenHAB bindings that are referenced.
Bindings are typically identified through:
- sendHttpPostRequest/sendHttpGetRequest calls (http binding)
- MQTT item references (mqtt binding)
- Astro references (astro binding)
- exec() calls (exec binding)
- And other binding-specific patterns
"""
import re
import sys
from typing import Set, Dict, List


class RuleFileBindingParser:
    """
    Parses .rules files to identify OpenHAB bindings that are used.
    """

    # Known binding patterns
    # Format: (binding_id, regex_pattern, description)
    BINDING_PATTERNS = [
        # HTTP binding - sendHttpPostRequest, sendHttpGetRequest, sendHttpPutRequest, sendHttpDeleteRequest
        ('http', re.compile(r'sendHttp(Post|Get|Put|Delete)Request\s*\('), 'HTTP actions (sendHttpPostRequest, etc.)'),

        # MQTT binding - MQTT channel references or mqtt: prefixes
        ('mqtt', re.compile(r'mqtt:[a-zA-Z0-9_]+:[a-zA-Z0-9_]+'), 'MQTT thing channels'),

        # Astro binding - astro: channel references
        ('astro', re.compile(r'astro:[a-zA-Z0-9_]+:[a-zA-Z0-9_]+'), 'Astro thing channels'),

        # NTP binding - ntp: channel references
        ('ntp', re.compile(r'ntp:[a-zA-Z0-9_]+:[a-zA-Z0-9_]+'), 'NTP thing channels'),

        # Exec binding - executeCommandLine calls
        ('exec', re.compile(r'executeCommandLine\s*\('), 'Exec actions (executeCommandLine)'),

        # Network binding - network: channel references
        ('network', re.compile(r'network:[a-zA-Z0-9_]+:[a-zA-Z0-9_]+'), 'Network thing channels'),

        # Telegram binding - telegram: or sendTelegram
        ('telegram', re.compile(r'(telegram:[a-zA-Z0-9_]+|sendTelegram\s*\()'), 'Telegram actions'),

        # Mail binding - sendMail action
        ('mail', re.compile(r'sendMail\s*\('), 'Mail actions (sendMail)'),

        # Serial binding - serial: channel references
        ('serial', re.compile(r'serial:[a-zA-Z0-9_]+:[a-zA-Z0-9_]+'), 'Serial thing channels'),

        # Modbus binding - modbus: channel references
        ('modbus', re.compile(r'modbus:[a-zA-Z0-9_]+:[a-zA-Z0-9_]+'), 'Modbus thing channels'),

        # KNX binding - knx: channel references
        ('knx', re.compile(r'knx:[a-zA-Z0-9_]+:[a-zA-Z0-9_]+'), 'KNX thing channels'),

        # ZWave binding - zwave: channel references
        ('zwave', re.compile(r'zwave:[a-zA-Z0-9_]+:[a-zA-Z0-9_]+'), 'Z-Wave thing channels'),

        # Zigbee binding - zigbee: channel references
        ('zigbee', re.compile(r'zigbee:[a-zA-Z0-9_]+:[a-zA-Z0-9_]+'), 'Zigbee thing channels'),

        # Hue binding - hue: channel references
        ('hue', re.compile(r'hue:[a-zA-Z0-9_]+:[a-zA-Z0-9_]+'), 'Philips Hue thing channels'),

        # Sonos binding - sonos: channel references
        ('sonos', re.compile(r'sonos:[a-zA-Z0-9_]+:[a-zA-Z0-9_]+'), 'Sonos thing channels'),

        # Chromecast binding - chromecast: channel references
        ('chromecast', re.compile(r'chromecast:[a-zA-Z0-9_]+:[a-zA-Z0-9_]+'), 'Chromecast thing channels'),

        # Weather binding - weather: channel references
        ('weather', re.compile(r'weather:[a-zA-Z0-9_]+:[a-zA-Z0-9_]+'), 'Weather thing channels'),

        # OpenWeatherMap binding - openweathermap: channel references
        ('openweathermap', re.compile(r'openweathermap:[a-zA-Z0-9_]+:[a-zA-Z0-9_]+'), 'OpenWeatherMap thing channels'),
    ]

    # Bindings that are built-in or cannot be installed via API
    # These will be marked as "Not Installable" in the results
    NON_INSTALLABLE_BINDINGS = {
        'exec',  # Built-in core action
        # Add more as needed based on OpenHAB documentation
    }

    def __init__(self, file_paths: List[str]):
        """
        Initialize the binding parser.

        Args:
            file_paths: List of .rules file paths to parse
        """
        self.file_paths = file_paths
        self.bindings_found: Dict[str, Set[str]] = {}  # {binding_id: set(file_paths)}
        self.binding_descriptions: Dict[str, str] = {}  # {binding_id: description}

    def parse_files(self) -> Dict[str, Dict[str, any]]:
        """
        Parse all rule files to identify bindings.

        Returns:
            Dictionary with binding information:
            {
                'binding_id': {
                    'files': [list of files using this binding],
                    'description': 'what pattern matched',
                    'installable': True/False
                }
            }
        """
        print(f"Parsing {len(self.file_paths)} rule file(s) for bindings...")

        for file_path in self.file_paths:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                    # Check each binding pattern
                    for binding_id, pattern, description in self.BINDING_PATTERNS:
                        if pattern.search(content):
                            if binding_id not in self.bindings_found:
                                self.bindings_found[binding_id] = set()
                                self.binding_descriptions[binding_id] = description
                            self.bindings_found[binding_id].add(file_path)

            except FileNotFoundError:
                print(f"  [WARN] File not found, skipping: {file_path}", file=sys.stderr)
            except Exception as e:
                print(f"  [ERROR] Could not parse {file_path}: {e}", file=sys.stderr)

        # Build result dictionary
        result = {}
        for binding_id, files in self.bindings_found.items():
            result[binding_id] = {
                'files': sorted(list(files)),
                'description': self.binding_descriptions[binding_id],
                'installable': binding_id not in self.NON_INSTALLABLE_BINDINGS
            }

        print(f"Parsing complete. Found {len(result)} unique binding(s).")
        return result

    def get_installable_bindings(self) -> List[str]:
        """
        Get list of binding IDs that can be installed.

        Returns:
            List of binding IDs that are installable
        """
        if not self.bindings_found:
            self.parse_files()

        return [
            binding_id for binding_id in self.bindings_found.keys()
            if binding_id not in self.NON_INSTALLABLE_BINDINGS
        ]

    def get_all_bindings(self) -> List[str]:
        """
        Get list of all binding IDs found.

        Returns:
            List of all binding IDs
        """
        if not self.bindings_found:
            self.parse_files()

        return sorted(list(self.bindings_found.keys()))

