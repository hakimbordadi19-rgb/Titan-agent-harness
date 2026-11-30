from copy import deepcopy

def parse_task_message(message):
    if not isinstance(message, dict):
        raise ValueError("Task message must be a dictionary")

    if message.get("type") != "task":
        raise ValueError("Invalid message type")

    if type(message.get("protocol")) is not int:
        raise ValueError("Invalid protocol version")

    if message["protocol"] != 1:
        raise ValueError("Unsupported protocol version")

    for field in ("session", "instruction", "workdir"):
        value = message.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Invalid {field}")

    if not isinstance(message.get("limits"), dict):
        raise ValueError("Invalid limits")

    if not isinstance(message.get("mcp_servers"), list):
        raise ValueError("Invalid mcp_servers")

    return {
        "session": message["session"],
        "instruction": message["instruction"],
        "workdir": message["workdir"],
        "limits": deepcopy(message["limits"]),
        "mcp_servers": deepcopy(message["mcp_servers"]),
    }
