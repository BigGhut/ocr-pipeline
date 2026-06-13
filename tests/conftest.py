import os

import pytest

from shared.config import get_settings


@pytest.fixture(autouse=True)
def _reset_settings_cache():
    os.environ["STORAGE_BACKEND"] = "memory"
    get_settings.cache_clear()


pytest_plugins = ("pytest_asyncio",)
