from typing import Any

import pytest

from tests.factories import make_bootstrap


@pytest.fixture
def bootstrap() -> dict[str, Any]:
    return make_bootstrap()
