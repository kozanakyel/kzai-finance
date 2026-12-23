import pytest
from exam import data, new_version

pytestmark = pytest.mark.skipif(data.data_dir() is None, reason="needs the frozen exports")


def test_what_version_020_would_show_on_the_stored_nights_is_true():
    orders, people = new_version.orders_shown()
    assert orders["stop_shown"] > 600 and orders["stop_off"] > 500
    assert orders["stop_wrong"] == orders["target_wrong"] == 0
    assert orders["stop_back_on_wrong"] == orders["target_back_on_wrong"] == 0
    assert people["shown"] > 1500 and people["with_leverage"] == 0
