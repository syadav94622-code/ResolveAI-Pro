
from sandbox.dialer import (
    check_call_permission,
    get_dialer_config
)


def test_calls_before_cutoff():

    result = check_call_permission("18:00")

    assert result["allowed"] is True


def test_calls_after_cutoff():

    result = check_call_permission("20:00")

    assert result["allowed"] is False


def test_cutoff_boundary():

    result = check_call_permission("19:00")

    assert result["allowed"] is False


def test_dialer_policy_reference():

    result = check_call_permission("21:00")

    assert result["policy_id"] == "CALL-001"


def test_dialer_configuration():

    config = get_dialer_config()

    assert config["cutoff_time"] == "19:00"
    assert config["service_status"] == "active"
