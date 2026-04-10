# Overview

This project automatically creates OpenHAB items (virtual devices) from rules files using two methods:
- **Regex Mode**: Pattern-based item extraction
- **Gemini Mode**: AI-powered item inference with automatic model fallback

1. This project sets up 3 docker applications: Openhab Local (openhab_local), Openhab Digital Twin (openhab_dt), and gemini_pro_api
2. The Openhab local creates a local instance of openhab running on [http://localhost:8080/](http://localhost:8080/)
3. The Openhab Digital Twin picks the [rules_dataset](archive_runs/rules_dataset) and creates items (devices) needed by the rules virtually in the locally running openhab

# Prerequisites
- Docker Desktop running
- **Gemini API Key(s)**: Set in `.env` file (supports up to 10 keys for fallback)
  - Copy `.env.example` to `.env`
  - Set `GEMINI_API_KEY` (required for Gemini mode)
  - Optionally set `GEMINI_API_KEY_2` through `GEMINI_API_KEY_10` for automatic fallback
  - When one key hits rate limits, the system automatically tries the next key
- `LOCAL_OPENHAB_API_TOKEN` set in `.env` file

# Steps to re-create this in a MacOS system:

## Docker steps
(prerequisite: make sure Docker Desktop is running)
1. Copy `.env.example` to `.env` and add your API keys
2. Run `docker-compose up -d` from the main repo folder
3. Go to [http://localhost:8080/](http://localhost:8080/) to access OpenHAB GUI
4. Create new admin user, click on your profile and create new API token
5. Add token to `.env` file as `LOCAL_OPENHAB_API_TOKEN`
6. Restart: `docker-compose down && docker-compose up -d`

Voilà!

## Alternative Non-docker steps [unstable]
(involves Python/OpenHAB manual install)

If docker isn't working, follow these steps:
1. Make sure OpenHAB is running on localhost, port 8080
    1. Install OpenHAB: https://www.openhab.org/docs/installation/macos.html
    2. Unzip
    3. Run `./start.sh` from root unzipped folder
2. Go to [http://localhost:8080/](http://localhost:8080/), create new admin user, click on your profile and create new API token
3. Make sure OpenHAB API token is set as env variable: `OPENHAB_API_TOKEN`
    1. `export OPENHAB_API_TOKEN="<TOKEN_HERE>"`
4. Create Python virtual environment
    1. `python3 -m venv py_venv`
    2. `source py_venv/bin/activate`
5. Install requirements
    1. `pip install -r openhab_dt/requirements.txt`
6. Run digital twin
    1. `cd openhab_dt`
    2. `python main.py`

## Running Experiments (requires Docker)

### All Apps (Full Run)
```bash
python privacy_guard_experiments.py
```
Runs all 116 apps in both regex and gemini modes (232 experiments).

### Run All Apps with Single Mode
```bash
# Regex mode only
python privacy_guard_experiments.py --mode regex

# Gemini mode only
python privacy_guard_experiments.py --mode gemini
```
Runs all apps in specified mode only (faster than running both modes).

### Test Mode (Single App)
```bash
# First app, both modes
python privacy_guard_experiments.py --test

# Specific app, both modes
python privacy_guard_experiments.py --test Elevator-AI-master

# Specific app, specific mode
python privacy_guard_experiments.py --test Elevator-AI-master --mode regex
```
Runs single app for quick testing. Add `--mode` to test only one mode.

### Rerun Failed/Specific Experiments
```bash
# Rerun experiments from file
python privacy_guard_experiments.py --rerun experiments.txt

# Rerun with fresh API calls (ignore cache)
python privacy_guard_experiments.py --rerun experiments.txt --ignore-cache
```
Reruns experiments listed in file (one per line: `app_name_mode`).

### Run First N Apps
```bash
# First 10 apps, both modes
python privacy_guard_experiments.py --head 10

# First 5 apps, gemini mode only
python privacy_guard_experiments.py --head 5 --mode gemini
```

## Validating Results

### Validate All Runs
```bash
# Both modes
python validate_privacy_guard_runs.py

# Single mode only
python validate_privacy_guard_runs.py --mode regex
```

### Test Validation
```bash
# First experiment, both modes
python validate_privacy_guard_runs.py --test

# Specific app, both modes
python validate_privacy_guard_runs.py --test Elevator-AI-master

# Specific app, specific mode
python validate_privacy_guard_runs.py --test Elevator-AI-master --mode gemini
```

### Validate Failed Experiments
```bash
# Validate only failed experiments from file
python validate_privacy_guard_runs.py --validate-failed failed_experiments.txt
```

Validation compares expected items (from dataset) with created items, reporting:
- ✓ Correctly created
- ✗ Misconfigured (wrong type)
- ⚠ Missing (not created)
- ⊕ Extra (unexpected)

## Output Structure

Each experiment creates a timestamped directory:
```
shared_data/<timestamp>_<mode>_<AppName>/
├── execution_<timestamp>.log         # Detailed logs
├── items_created_<timestamp>.csv     # Items created
├── rules_uploaded_<timestamp>.csv    # Rules processed
├── bindings_installed_<timestamp>.csv # Bindings found
├── errors_<timestamp>.csv            # Errors encountered
├── summary_<timestamp>.csv           # Overall stats
└── complete.txt                      # Completion marker
```

## Key Features

### Multi-API Key Support
Supports up to 10 API keys with automatic fallback when rate limits are hit.

### Smart Model Selection
Automatically tries models in priority order and remembers last successful model:
1. `gemini-3-flash-preview` (Priority 1)
2. `gemini-2.5-flash` (Priority 2)  
3. `gemini-2.5-flash-lite` (Priority 3)

Waits 45 seconds between attempts, falls back to next key if all models fail.

### Smart Item Type Inference
Uses name-based patterns for accurate type guessing:
- `*_date`, `*_time` → DateTime
- `*_mode`, `*_state` → String
- `*_bypass` → Dimmer

### Binding Detection
Automatically scrapes and installs OpenHAB bindings referenced in rules.

## ChangeLog

- **[CHANGELOG.md](CHANGELOG.md)** - Version history

## Dataset Structure

Place apps in `PrivacyGuard/OpenHAB_dataset/`:
```
PrivacyGuard/OpenHAB_dataset/
├── AppName1/
│   ├── items/    # .items files
│   └── rules/    # .rules files
├── AppName2/
│   ├── items/
│   └── rules/
...
```

## Development

### Manual Docker Run
```bash
# Regex mode
EXPERIMENT_MODE=regex docker-compose up -d

# Gemini mode
EXPERIMENT_MODE=gemini docker-compose up -d
```

### Non-Docker Setup
```bash
python3 -m venv py_venv
source py_venv/bin/activate
pip install -r openhab_dt/requirements.txt
cd openhab_dt && python main.py
```

## Statistics

- **116 apps** in dataset
- **232 experiments** (116 × 2 modes)
- **3 Gemini models** with automatic fallback
- **10 API keys** supported with smart rotation
- **90%+ item type accuracy** target with improved guesser


