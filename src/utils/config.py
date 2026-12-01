# src/utils/config.py
import configparser
from pathlib import Path

from .paths import get_user_data_dir

# Default configuration values
DEFAULT_CONFIG = {
    'UI': {
        'theme': 'dark',
        'opacity': '0.95',
        'window_size': '880x750',
        'font_family': 'Segoe UI',
        'font_size': '10'
    },
    'Text': {
        'title': 'Uninsta - Program Uninstaller',
        'about_title': 'About Uninsta',
        'language': 'en'
    },
    'Version': {
        'version': '1.0.0',
        'build_date': '2023-11-15'
    },
    'Advanced': {
        'debug': 'false',
        'log_level': 'INFO',
        'max_log_files': '5',
        'check_updates': 'true'
    }
}


def get_config_path() -> Path:
    """
    Get the path to the configuration file.
    """
    return get_user_data_dir() / 'config.ini'


def create_default_config():
    """
    Create a default configuration file if it doesn't exist.
    """
    config = configparser.ConfigParser()
    for section, options in DEFAULT_CONFIG.items():
        config[section] = dict(options)

    save_config(config)
    return config


def load_config():
    """
    Load the configuration from file or create a default one if it doesn't exist.
    Only writes back to disk when missing sections/options were added.
    """
    config_path = get_config_path()
    config = configparser.ConfigParser()

    if config_path.exists():
        config.read(config_path, encoding='utf-8')
        modified = False

        for section, options in DEFAULT_CONFIG.items():
            if section not in config:
                config[section] = {}
                modified = True
            for key, value in options.items():
                if key not in config[section]:
                    config[section][key] = value
                    modified = True

        if modified:
            save_config(config)
    else:
        config = create_default_config()

    return config


def save_config(config):
    """
    Save the configuration to file.
    """
    config_path = get_config_path()
    config_path.parent.mkdir(parents=True, exist_ok=True)
    with open(config_path, 'w', encoding='utf-8') as config_file:
        config.write(config_file)


def get_setting(section, key, fallback=None):
    """
    Get a specific setting from the configuration.
    """
    config = load_config()
    return config.get(section, key, fallback=fallback)


def update_setting(section, key, value):
    """
    Update a specific setting in the configuration.
    """
    config = load_config()
    if section not in config:
        config[section] = {}
    config[section][key] = str(value)
    save_config(config)
