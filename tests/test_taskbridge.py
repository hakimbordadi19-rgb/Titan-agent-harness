import asyncio

import taskbridge


def test_session_initializes_task():
    task = {
        "instruction": "Fix the Python project",
        "workdir": "/app",
        "limits": {"agent_timeout_sec": 120},
        "mcp_servers": [],
    }

    session = taskbridge.Session(None, task)

    assert session.instruction == "Fix the Python project"
    assert session.workdir == "/app"
    assert session.limits["agent_timeout_sec"] == 120
    assert session.mcp_servers == []
    assert not session.cancelled.is_set()


def test_session_without_deadline():
    task = {
        "instruction": "Inspect files",
        "workdir": "/app",
        "limits": {},
        "mcp_servers": [],
    }

    session = taskbridge.Session(None, task)

    assert session.time_left() is None


def test_websocket_task_roundtrip():
    import json
    import socket
    import websockets

    async def check():
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]

        async def fake_handler(session):
            return "TITAN WEBSOCKET OK"

        server = asyncio.create_task(
            taskbridge.serve_forever(fake_handler, port)
        )

        try:
            await asyncio.sleep(0.2)

            async with websockets.connect(
                f"ws://127.0.0.1:{port}"
            ) as ws:
                await ws.send(json.dumps({
                    "type": "task",
                    "instruction": "Test WebSocket",
                    "workdir": "/tmp",
                    "limits": {},
                    "mcp_servers": [],
                }))

                response = json.loads(
                    await asyncio.wait_for(ws.recv(), 5)
                )

                assert response["type"] == "done"
                assert response["final_message"] == "TITAN WEBSOCKET OK"
        finally:
            server.cancel()
            await asyncio.gather(server, return_exceptions=True)

    asyncio.run(check())
