# src/utils/localization.py
import gettext
import locale

from .paths import get_resource_dir

DEFAULT_LANGUAGE = 'en'

AVAILABLE_LANGUAGES = {
    'en': 'English',
    'es': 'Español',
    'fr': 'Français',
    'de': 'Deutsch',
    'zh': '中文',
    'ja': '日本語',
    'ru': 'Русский'
}


def setup_localization(language=None):
    """
    Set up localization for the application.
    """
    if language is None:
        try:
            system_locale = locale.getlocale()[0]
            if system_locale:
                language = system_locale.split('_')[0]
        except (ValueError, AttributeError, IndexError):
            language = DEFAULT_LANGUAGE

    if language not in AVAILABLE_LANGUAGES:
        language = DEFAULT_LANGUAGE

    locale_dir = get_resource_dir() / 'locale'
    if not locale_dir.exists():
        return gettext.NullTranslations()

    gettext.bindtextdomain('uninsta', str(locale_dir))
    gettext.textdomain('uninsta')

    try:
        translation = gettext.translation('uninsta', localedir=str(locale_dir), languages=[language])
        translation.install()
        return translation
    except FileNotFoundError:
        return gettext.NullTranslations()


def get_translator(language=None):
    """
    Get a translator function for the specified language.
    """
    translation = setup_localization(language)
    return translation.gettext
