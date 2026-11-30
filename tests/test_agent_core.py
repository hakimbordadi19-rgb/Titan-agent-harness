import pytest
from agent.core import parse_task_message


def valid_message():
    return {
        "type": "task",
        "protocol": 1,
        "session": "test-session",
        "instruction": "Analyze the engineering task",
        "workdir": "/workspace",
        "limits": {},
        "mcp_servers": [],
    }


def test_parse_valid_task():
    result = parse_task_message(valid_message())
    assert result["session"] == "test-session"
    assert result["instruction"] == "Analyze the engineering task"


@pytest.mark.parametrize("message", [
    None,
    [],
    "invalid",
    {},
])
def test_reject_invalid_messages(message):
    with pytest.raises(ValueError):
        parse_task_message(message)


def test_reject_unsupported_protocol():
    message = valid_message()
    message["protocol"] = 99

    with pytest.raises(ValueError):
        parse_task_message(message)


@pytest.mark.parametrize("field", [
    "session",
    "instruction",
    "workdir",
])
def test_reject_empty_required_fields(field):
    message = valid_message()
    message[field] = ""

    with pytest.raises(ValueError):
        parse_task_message(message)


def test_parsed_task_is_independent_from_original():
    message = valid_message()
    message["limits"] = {"nested": {"time": 60}}
    message["mcp_servers"] = [{"tools": ["read"]}]

    result = parse_task_message(message)

    result["limits"]["nested"]["time"] = 10
    result["mcp_servers"][0]["tools"].append("write")

    assert message["limits"]["nested"]["time"] == 60
    assert message["mcp_servers"][0]["tools"] == ["read"]
