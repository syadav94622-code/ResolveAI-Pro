
import json

from pathlib import Path
from datetime import time

POLICY_PATH = Path(__file__).parent / "policies.json"


def load_policies():

    with open(POLICY_PATH, "r", encoding="utf-8") as file:

        return json.load(file)


def get_calling_policy():

    policies = load_policies()

    for policy in policies["policies"]:

        if (
            policy["id"] == "CALL-001"
            and policy["status"] == "active"
        ):
            return policy

    raise RuntimeError("Active calling policy not found")


def get_dialer_config():

    policy = get_calling_policy()

    return {
        "service_status": "active",
        "outbound_calls_enabled": True,
        "cutoff_time": policy["cutoff_time"],
        "timezone": policy["timezone"],
        "policy_id": policy["id"]
    }


def check_call_permission(call_time):

    policy = get_calling_policy()

    requested_time = time.fromisoformat(call_time)
    cutoff = time.fromisoformat(policy["cutoff_time"])

    if requested_time.tzinfo is not None:
        raise ValueError("Provide local time in HH:MM format")

    if requested_time >= cutoff:

        return {
            "allowed": False,
            "reason": "Call blocked by active calling policy",
            "policy_id": policy["id"],
            "policy_owner": policy["owner"],
            "requested_time": call_time
        }

    return {
        "allowed": True,
        "reason": "Call permitted",
        "policy_id": policy["id"],
        "requested_time": call_time
    }
