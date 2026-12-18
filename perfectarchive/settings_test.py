"""
Settings for running tests and local development without MySQL.

    python manage.py test --settings=perfectarchive.settings_test
"""
import os

os.environ.setdefault('SECRET_KEY', 'test-only-not-secret')

from .settings import *  # noqa: E402,F401,F403

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': os.environ.get('SQLITE_PATH', BASE_DIR / 'local.sqlite3'),
    }
}
