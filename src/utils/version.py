# src/utils/version.py
import os
import datetime
from .config import load_config, update_setting

def get_version():
    """
    Get the current application version.
    
    Returns:
        str: The current version string
    """
    config = load_config()
    return config.get('Version', 'version', fallback='1.0')

def get_build_date():
    """
    Get the application build date.
    
    Returns:
        str: The build date string
    """
    config = load_config()
    build_date = config.get('Version', 'build_date', fallback='')
    
    # If build date is not set, use the current date
    if not build_date:
        build_date = datetime.datetime.now().strftime('%Y-%m-%d')
        update_setting('Version', 'build_date', build_date)
    
    return build_date

def update_version(new_version):
    """
    Update the application version.
    
    Args:
        new_version (str): The new version string
    """
    update_setting('Version', 'version', new_version)
    
    # Update build date when version changes
    build_date = datetime.datetime.now().strftime('%Y-%m-%d')
    update_setting('Version', 'build_date', build_date)

def get_version_info():
    """
    Get the full version information including version and build date.
    
    Returns:
        dict: A dictionary containing version information
    """
    return {
        'version': get_version(),
        'build_date': get_build_date()
    }

def get_version_string():
    """
    Get a formatted version string.
    
    Returns:
        str: A formatted version string
    """
    info = get_version_info()
    if info['build_date']:
        return f"Version {info['version']} (Build: {info['build_date']})"
    else:
        return f"Version {info['version']}"