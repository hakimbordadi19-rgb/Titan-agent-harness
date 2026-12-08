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


def test_relay_read_write_roundtrip():
    import http.client

    class FakeSession:
        def __init__(self):
            self.files = {}

        async def write_file(self, path, data, append=False):
            old = self.files.get(path, b"") if append else b""
            self.files[path] = old + data
            return len(self.files[path])

        async def read_result(self, path):
            data = self.files[path]
            return {
                "ok": True,
                "content_b64": taskbridge.base64.b64encode(data).decode(),
                "size": len(data),
            }

    async def check():
        session = FakeSession()

        async with taskbridge.Relay(session) as relay:
            parts = taskbridge.urllib.parse.urlsplit(relay.url)

            def post(route, payload):
                connection = http.client.HTTPConnection(
                    parts.hostname, parts.port, timeout=3
                )
                try:
                    connection.request(
                        "POST",
                        f"{parts.path}/{route}",
                        body=taskbridge.json.dumps(payload),
                        headers={"Content-Type": "application/json"},
                    )
                    response = connection.getresponse()
                    result = taskbridge.json.loads(response.read())
                    assert response.status == 200
                    return result
                finally:
                    connection.close()

            content = b"TITAN RELAY TEST"
            encoded = taskbridge.base64.b64encode(content).decode()

            written = await asyncio.to_thread(
                post,
                "write_file",
                {"path": "/test.txt", "content_b64": encoded},
            )
            assert written == {"ok": True, "size": len(content)}

            extra = b" APPEND OK"
            appended = await asyncio.to_thread(
                post,
                "write_file",
                {
                    "path": "/test.txt",
                    "content_b64": taskbridge.base64.b64encode(extra).decode(),
                    "append": True,
                },
            )
            assert appended == {"ok": True, "size": len(content + extra)}

            read = await asyncio.to_thread(
                post, "read_file", {"path": "/test.txt"}
            )
            assert taskbridge.base64.b64decode(
                read["content_b64"]
            ) == content + extra

    asyncio.run(check())


def test_websocket_rejects_invalid_task():
    import json
    import socket
    import websockets

    async def check():
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]

        async def fake_handler(session):
            return "SHOULD NOT RUN"

        server = asyncio.create_task(
            taskbridge.serve_forever(fake_handler, port)
        )

        try:
            await asyncio.sleep(0.2)
            async with websockets.connect(
                f"ws://127.0.0.1:{port}"
            ) as ws:
                await ws.send(json.dumps({
                    "type": "invalid",
                    "instruction": "Test",
                }))
                response = json.loads(
                    await asyncio.wait_for(ws.recv(), 5)
                )

                assert response["type"] == "error"
                assert "expected a task message first" in response["message"]
        finally:
            server.cancel()
            await asyncio.gather(server, return_exceptions=True)

    asyncio.run(check())


def test_time_share_without_deadline():
    assert taskbridge.time_share(None, 90) is None


def test_time_share_keeps_full_reserve():
    assert taskbridge.time_share(600, 90) == 510


def test_time_share_shrinks_reserve_for_short_tasks():
    assert taskbridge.time_share(40, 90) == 30


def test_time_share_with_zero_time():
    assert taskbridge.time_share(0, 90) == 0



def test_run_process_real_websocket_integration():
    import json
    import socket
    import sys
    import websockets

    async def check():
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]

        async def handler(session):
            result = await taskbridge.run_process(
                [
                    sys.executable,
                    "-c",
                    "import sys; print('TITAN_REAL_PROCESS', file=sys.stderr)",
                ],
                session,
            )
            return f"exit={result.code}; stopped={result.stopped}"

        server = asyncio.create_task(
            taskbridge.serve_forever(handler, port)
        )

        try:
            await asyncio.sleep(0.2)

            async with websockets.connect(
                f"ws://127.0.0.1:{port}"
            ) as ws:
                await ws.send(json.dumps({
                    "type": "task",
                    "instruction": "Run a real process",
                    "workdir": "/tmp",
                    "limits": {},
                    "mcp_servers": [],
                }))

                messages = []
                while True:
                    message = json.loads(
                        await asyncio.wait_for(ws.recv(), 10)
                    )
                    messages.append(message)
                    if message.get("type") == "done":
                        break

                assert any(
                    m.get("type") == "log"
                    and "TITAN_REAL_PROCESS" in m.get("text", "")
                    for m in messages
                )

                done = messages[-1]
                assert done["final_message"] == "exit=0; stopped=False"

        finally:
            server.cancel()
            await asyncio.gather(server, return_exceptions=True)

    asyncio.run(check())


def test_run_process_stops_before_real_deadline():
    import json
    import socket
    import sys
    import websockets

    async def check():
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]

        async def handler(session):
            result = await taskbridge.run_process(
                [
                    sys.executable,
                    "-c",
                    "import time; time.sleep(11)",
                ],
                session,
                stop_before_sec=1,
            )
            return f"exit={result.code}; stopped={result.stopped}"

        server = asyncio.create_task(
            taskbridge.serve_forever(handler, port)
        )

        try:
            await asyncio.sleep(0.2)
            async with websockets.connect(
                f"ws://127.0.0.1:{port}"
            ) as ws:
                await ws.send(json.dumps({
                    "type": "task",
                    "instruction": "Test real process deadline",
                    "workdir": "/tmp",
                    "limits": {"agent_timeout_sec": 5},
                    "mcp_servers": [],
                }))

                messages = []
                while True:
                    message = json.loads(
                        await asyncio.wait_for(ws.recv(), 10)
                    )
                    messages.append(message)
                    if message.get("type") == "done":
                        break

                assert any(
                    m.get("type") == "log"
                    and "stopped" in m.get("text", "")
                    for m in messages
                )

                assert messages[-1]["final_message"] == (
                    "exit=-1; stopped=True"
                )
        finally:
            server.cancel()
            await asyncio.gather(server, return_exceptions=True)

    asyncio.run(check())


def test_run_process_kills_child_ignoring_sigterm():
    import json
    import socket
    import sys
    from pathlib import Path
    import websockets

    async def check():
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]

        async def handler(session):
            code = (
                "import subprocess,sys,time; "
                "child=subprocess.Popen([sys.executable,'-c',"
                "'import signal,time; "
                "signal.signal(signal.SIGTERM,signal.SIG_IGN); "
                "time.sleep(30)']); "
                "print(f'TITAN_CHILD_PID={child.pid}',"
                "file=sys.stderr,flush=True); "
                "time.sleep(30)"
            )
            result = await taskbridge.run_process(
                [sys.executable, "-c", code],
                session,
                stop_before_sec=0.5,
            )
            return f"exit={result.code}; stopped={result.stopped}"

        server = asyncio.create_task(
            taskbridge.serve_forever(handler, port)
        )

        try:
            await asyncio.sleep(0.2)
            async with websockets.connect(
                f"ws://127.0.0.1:{port}"
            ) as ws:
                await ws.send(json.dumps({
                    "type": "task",
                    "instruction": "Test child process termination",
                    "workdir": "/tmp",
                    "limits": {"agent_timeout_sec": 2},
                    "mcp_servers": [],
                }))

                messages = []
                while True:
                    message = json.loads(
                        await asyncio.wait_for(ws.recv(), 15)
                    )
                    messages.append(message)
                    if message.get("type") == "done":
                        break

                child_logs = [
                    m.get("text", "")
                    for m in messages
                    if "TITAN_CHILD_PID=" in m.get("text", "")
                ]
                assert child_logs, "Child PID was not reported"

                pid = int(
                    child_logs[0].split("TITAN_CHILD_PID=", 1)[1]
                )
                stat_path = Path(f"/proc/{pid}/stat")

                for _ in range(40):
                    try:
                        state = stat_path.read_text().split()[2]
                        if state == "Z":
                            break
                    except FileNotFoundError:
                        state = None
                        break
                    await asyncio.sleep(0.05)

                assert state in (None, "Z"), (
                    f"Child process {pid} is still running: {state}"
                )
                assert messages[-1]["final_message"] == (
                    "exit=-1; stopped=True"
                )
        finally:
            server.cancel()
            await asyncio.gather(server, return_exceptions=True)

    asyncio.run(check())


def test_relay_rejects_invalid_token_over_http():
    import http.client

    async def check():
        async with taskbridge.Relay(None) as relay:
            parts = taskbridge.urllib.parse.urlsplit(relay.url)

            def request():
                connection = http.client.HTTPConnection(
                    parts.hostname, parts.port, timeout=3
                )
                try:
                    connection.request(
                        "POST",
                        "/00000000000000000000000000000000/read_file",
                        body='{"path":"/test.txt"}',
                        headers={"Content-Type": "application/json"},
                    )
                    response = connection.getresponse()
                    return response.status, response.read()
                finally:
                    connection.close()

            status, body = await asyncio.to_thread(request)
            assert status == 404
            assert body == b""

    asyncio.run(check())


def test_relay_rejects_malformed_http_framing():
    async def check():
        async with taskbridge.Relay(None) as relay:
            parts = taskbridge.urllib.parse.urlsplit(relay.url)
            path = parts.path + "/read_file"

            requests = [
                (
                    f"POST {path} HTTP/1.1\r\n"
                    "Host: localhost\r\n"
                    "Content-Length: 0\r\n"
                    "Content-Length: 1\r\n\r\n"
                ),
                (
                    f"POST {path} HTTP/1.1\r\n"
                    "Host: localhost\r\n"
                    "Content-Length: 0\r\n"
                    "Transfer-Encoding: chunked\r\n\r\n"
                ),
                (
                    f"POST {path} HTTP/1.1\r\n"
                    "Host: localhost\r\n"
                    "Content-Length: invalid\r\n\r\n"
                ),
                (
                    f"POST {path} HTTP/1.1\r\n"
                    "Host: localhost\r\n"
                    "Transfer-Encoding: gzip\r\n\r\n"
                ),
                (
                    f"POST {path} HTTP/1.1\r\n"
                    "Host: localhost\r\n"
                    " X-Folded: invalid\r\n\r\n"
                ),
            ]

            for raw in requests:
                reader, writer = await asyncio.open_connection(
                    parts.hostname, parts.port
                )
                writer.write(raw.encode("ascii"))
                await writer.drain()
                response = await reader.read()
                writer.close()
                await writer.wait_closed()

                assert response.startswith(b"HTTP/1.1 400 "), response

    asyncio.run(check())


def test_relay_chunked_and_expect_continue_over_tcp():
    async def check():
        async with taskbridge.Relay(None) as relay:
            parts = taskbridge.urllib.parse.urlsplit(relay.url)
            path = parts.path + "/unknown"

            async def send(raw):
                reader, writer = await asyncio.open_connection(
                    parts.hostname, parts.port
                )
                writer.write(raw)
                await writer.drain()
                response = await reader.read()
                writer.close()
                await writer.wait_closed()
                return response

            valid_chunked = (
                f"POST {path} HTTP/1.1\r\n"
                "Host: localhost\r\n"
                "Transfer-Encoding: chunked\r\n\r\n"
                "4\r\nWiki\r\n5\r\npedia\r\n0\r\n\r\n"
            ).encode("ascii")

            response = await send(valid_chunked)
            assert response.startswith(b"HTTP/1.1 404 "), response

            malformed_chunked = (
                f"POST {path} HTTP/1.1\r\n"
                "Host: localhost\r\n"
                "Transfer-Encoding: chunked\r\n\r\n"
                "Z\r\n"
            ).encode("ascii")

            response = await send(malformed_chunked)
            assert response.startswith(b"HTTP/1.1 400 "), response

            reader, writer = await asyncio.open_connection(
                parts.hostname, parts.port
            )
            headers = (
                f"POST {path} HTTP/1.1\r\n"
                "Host: localhost\r\n"
                "Content-Length: 4\r\n"
                "Expect: 100-continue\r\n\r\n"
            ).encode("ascii")
            writer.write(headers)
            await writer.drain()

            interim = await reader.readuntil(b"\r\n\r\n")
            assert interim.startswith(b"HTTP/1.1 100 "), interim

            writer.write(b"test")
            await writer.drain()
            final = await reader.read()
            assert final.startswith(b"HTTP/1.1 404 "), final

            writer.close()
            await writer.wait_closed()

    asyncio.run(check())


def test_relay_unknown_mcp_server_returns_404():
    import http.client

    async def check():
        task = {
            "instruction": "test",
            "mcp_servers": [],
        }
        session = taskbridge.Session(None, task)

        async with taskbridge.Relay(session) as relay:
            parts = taskbridge.urllib.parse.urlsplit(relay.url)
            conn = http.client.HTTPConnection(
                parts.hostname, parts.port, timeout=3
            )
            try:
                conn.request("POST", parts.path + "/mcp/missing/")
                def receive():
                    response = conn.getresponse()
                    return response.status, response.read()

                status, body = await asyncio.to_thread(receive)
                assert status == 404
                assert body == b"no such MCP server"
            finally:
                conn.close()

    asyncio.run(check())


def test_relay_mcp_websocket_roundtrip():
    import base64
    import http.client
    import json
    import socket
    import websockets

    async def check():
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]

        async def fake_handler(session):
            async with taskbridge.Relay(session) as relay:
                parts = taskbridge.urllib.parse.urlsplit(
                    relay.mcp_url("demo")
                )
                conn = http.client.HTTPConnection(
                    parts.hostname, parts.port, timeout=5
                )
                try:
                    def post():
                        conn.request(
                            "POST",
                            parts.path + "tools/call?x=1",
                            body=b'{"jsonrpc":"2.0"}',
                            headers={
                                "Content-Type": "application/json",
                                "Authorization": "Bearer test",
                            },
                        )
                        response = conn.getresponse()
                        return (
                            response.status,
                            dict(response.getheaders()),
                            response.read(),
                        )

                    status, headers, body = await asyncio.to_thread(post)
                    return json.dumps({
                        "status": status,
                        "headers": headers,
                        "body": body.decode(),
                    })
                finally:
                    conn.close()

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
                    "instruction": "Test MCP relay",
                    "workdir": "/tmp",
                    "limits": {},
                    "mcp_servers": [{
                        "name": "demo",
                        "url": "https://mcp.example.test/base",
                    }],
                }))

                request = json.loads(
                    await asyncio.wait_for(ws.recv(), 5)
                )

                assert request["type"] == "http"
                assert request["method"] == "POST"
                assert request["url"] == (
                    "https://mcp.example.test/base/tools/call?x=1"
                )
                assert request["headers"]["Authorization"] == "Bearer test"

                await ws.send(json.dumps({
                    "type": "result",
                    "id": request["id"],
                    "ok": True,
                    "status": 201,
                    "headers": {
                        "Content-Type": "application/json",
                        "Mcp-Session-Id": "session-123",
                        "X-Secret": "must-not-leak",
                    },
                    "body_b64": base64.b64encode(
                        b'{"result":"MCP OK"}'
                    ).decode(),
                }))

                response = json.loads(
                    await asyncio.wait_for(ws.recv(), 5)
                )

                assert response["type"] == "done"
                result = json.loads(response["final_message"])
                assert result["status"] == 201
                assert result["body"] == '{"result":"MCP OK"}'
                assert result["headers"]["Content-Type"] == "application/json"
                assert result["headers"]["Mcp-Session-Id"] == "session-123"
                assert "X-Secret" not in result["headers"]

        finally:
            server.cancel()
            await asyncio.gather(server, return_exceptions=True)

    asyncio.run(check())


def test_relay_mcp_evaluator_error_returns_400():
    import base64
    import http.client
    import json
    import socket
    import websockets

    async def check():
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]

        async def fake_handler(session):
            async with taskbridge.Relay(session) as relay:
                parts = taskbridge.urllib.parse.urlsplit(
                    relay.mcp_url("demo")
                )
                conn = http.client.HTTPConnection(
                    parts.hostname, parts.port, timeout=5
                )
                try:
                    def post():
                        conn.request(
                            "POST",
                            parts.path + "tools/call",
                            body=b'{"jsonrpc":"2.0"}',
                        )
                        response = conn.getresponse()
                        return response.status, response.read()

                    status, body = await asyncio.to_thread(post)
                    return f"{status}: {body.decode()}"
                finally:
                    conn.close()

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
                    "instruction": "Test MCP evaluator error",
                    "workdir": "/tmp",
                    "limits": {},
                    "mcp_servers": [{
                        "name": "demo",
                        "url": "https://mcp.example.test/base",
                    }],
                }))

                request = json.loads(
                    await asyncio.wait_for(ws.recv(), 5)
                )
                assert request["type"] == "http"

                await ws.send(json.dumps({
                    "type": "result",
                    "id": request["id"],
                    "ok": False,
                    "error": "MCP server unavailable",
                }))

                response = json.loads(
                    await asyncio.wait_for(ws.recv(), 5)
                )
                assert response["type"] == "done"
                assert response["final_message"] == (
                    '400: {"error": "MCP server unavailable"}'
                )
        finally:
            server.cancel()
            await asyncio.gather(server, return_exceptions=True)

    asyncio.run(check())

def test_relay_mcp_cancel_releases_pending_request():
    import http.client
    import json
    import socket
    import websockets

    async def check():
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]

        async def fake_handler(session):
            async with taskbridge.Relay(session) as relay:
                parts = taskbridge.urllib.parse.urlsplit(
                    relay.mcp_url("demo")
                )
                conn = http.client.HTTPConnection(
                    parts.hostname, parts.port, timeout=5
                )

                try:
                    def post():
                        conn.request("POST", parts.path + "tools/call",
                                     body=b'{"jsonrpc":"2.0"}')
                        response = conn.getresponse()
                        return response.status, response.read()

                    status, body = await asyncio.to_thread(post)
                    return f"{status}: {body.decode()}"
                finally:
                    conn.close()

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
                    "instruction": "Test MCP cancellation",
                    "workdir": "/tmp",
                    "limits": {},
                    "mcp_servers": [{
                        "name": "demo",
                        "url": "https://mcp.example.test/base",
                    }],
                }))

                request = json.loads(
                    await asyncio.wait_for(ws.recv(), 5)
                )
                assert request["type"] == "http"

                await ws.send(json.dumps({"type": "cancel"}))

                response = json.loads(
                    await asyncio.wait_for(ws.recv(), 5)
                )
                assert response["type"] == "done"
                assert response["final_message"] == '503: {"error": "cancelled"}'
        finally:
            server.cancel()
            await asyncio.gather(server, return_exceptions=True)

    asyncio.run(check())


def test_run_process_stops_on_real_websocket_cancellation():
    import json
    import socket
    import sys
    from pathlib import Path
    import websockets

    async def check():
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]

        async def handler(session):
            code = (
                "import os,time; "
                "print(f'TITAN_CANCEL_PID={os.getpid()}', "
                "file=__import__('sys').stderr, flush=True); "
                "time.sleep(30)"
            )
            result = await taskbridge.run_process(
                [sys.executable, "-c", code],
                session,
            )
            return f"exit={result.code}; stopped={result.stopped}"

        server = asyncio.create_task(
            taskbridge.serve_forever(handler, port)
        )

        try:
            await asyncio.sleep(0.2)

            async with websockets.connect(
                f"ws://127.0.0.1:{port}"
            ) as ws:
                await ws.send(json.dumps({
                    "type": "task",
                    "instruction": "Test process cancellation",
                    "workdir": "/tmp",
                    "limits": {},
                    "mcp_servers": [],
                }))

                messages = []
                pid = None

                while pid is None:
                    msg = json.loads(
                        await asyncio.wait_for(ws.recv(), 10)
                    )
                    messages.append(msg)
                    text = msg.get("text", "")
                    if "TITAN_CANCEL_PID=" in text:
                        pid = int(
                            text.split("TITAN_CANCEL_PID=", 1)[1]
                        )

                await ws.send(json.dumps({"type": "cancel"}))

                while True:
                    msg = json.loads(
                        await asyncio.wait_for(ws.recv(), 10)
                    )
                    messages.append(msg)
                    if msg.get("type") == "done":
                        break


                stat_path = Path(f"/proc/{pid}/stat")
                try:
                    state = stat_path.read_text().split()[2]
                except FileNotFoundError:
                    state = None

                assert state in (None, "Z"), (
                    f"Process {pid} is still running: {state}"
                )

        finally:
            server.cancel()
            await asyncio.gather(server, return_exceptions=True)

    asyncio.run(check())


def test_relay_engineering_verify_over_http():
    import http.client

    class FakeSession:
        pass

    async def check():
        async with taskbridge.Relay(FakeSession()) as relay:
            parts = taskbridge.urllib.parse.urlsplit(relay.url)

            def post(payload, expected_status=200, raw=False):
                connection = http.client.HTTPConnection(
                    parts.hostname, parts.port, timeout=3
                )
                try:
                    connection.request(
                        "POST",
                        f"{parts.path}/engineering_verify",
                        body=(
                            payload if raw
                            else taskbridge.json.dumps(payload)
                        ),
                        headers={"Content-Type": "application/json"},
                    )
                    response = connection.getresponse()
                    result = taskbridge.json.loads(response.read())
                    assert response.status == expected_status
                    return result
                finally:
                    connection.close()

            added = await asyncio.to_thread(
                post, {"operation": "add", "a": 19, "b": 23}
            )
            assert added == {"ok": True, "result": 42}

            converted = await asyncio.to_thread(
                post, {
                    "operation": "convert",
                    "value": 1,
                    "from_unit": "km",
                    "to_unit": "m",
                }
            )
            assert converted == {"ok": True, "result": 1000.0}

            compared = await asyncio.to_thread(
                post, {
                    "operation": "compare",
                    "actual": 100.01,
                    "expected": 100,
                    "tolerance": 0.001,
                }
            )
            assert compared == {"ok": True, "result": True}

            engineering_cases = [
                ({"operation": "rectangle_area", "length": 6, "width": 4}, 24.0),
                ({"operation": "triangle_area", "base": 6, "height": 4}, 12.0),
                ({"operation": "circle_area", "radius": 2}, 12.566370614359172),
                ({"operation": "box_volume", "length": 2, "width": 3, "height": 4}, 24.0),
                ({"operation": "cylinder_volume", "radius": 2, "height": 2}, 25.132741228718345),
                ({"operation": "calculate_force", "mass": 4, "acceleration": 5}, 20.0),
                ({"operation": "calculate_pressure", "force": 20, "area": 2}, 10.0),
                ({"operation": "calculate_density", "mass": 10, "volume": 2}, 5.0),
                ({"operation": "calculate_stress", "force": 20, "area": 2}, 10.0),
                ({"operation": "kinetic_energy", "mass": 4, "velocity": 5}, 50.0),
                ({"operation": "potential_energy", "mass": 2, "height": 10, "gravity": 9.80665}, 196.133),
            ]
            for payload, expected in engineering_cases:
                response = await asyncio.to_thread(post, payload)
                assert response["ok"] is True, response
                assert abs(response["result"] - expected) < 1e-9, response


            invalid = await asyncio.to_thread(
                post, {"operation": "unknown"}
            )
            assert invalid["ok"] is False
            assert "Unsupported" in invalid["error"]

            division = await asyncio.to_thread(
                post, {"operation": "divide", "a": 10, "b": 0}
            )
            assert division["ok"] is False
            assert "division by zero" in division["error"]

            missing = await asyncio.to_thread(
                post, {"operation": "add", "a": 10}
            )
            assert missing["ok"] is False

            malformed = await asyncio.to_thread(
                post, "__invalid_json__", 400, True
            )
            assert "error" in malformed

    asyncio.run(check())


def test_session_exec_protocol():
    import json

    class FakeWS:
        def __init__(self):
            self.queue = asyncio.Queue()
            self.sent = []

        async def send(self, frame):
            msg = json.loads(frame)
            self.sent.append(msg)
            await self.queue.put(json.dumps({
                "type": "result",
                "id": msg["id"],
                "ok": True,
                "exit_code": 0,
                "output": "EXEC OK",
                "truncated": False,
                "timed_out": False,
            }))

        async def __aiter__(self):
            while True:
                yield await self.queue.get()

    async def check():
        ws = FakeWS()
        session = taskbridge.Session(ws, {
            "instruction": "Test exec",
            "workdir": "/tmp",
            "limits": {},
        })

        reader = asyncio.create_task(session._read())
        try:
            result = await session.exec("echo TEST", 15)

            assert ws.sent[0]["type"] == "exec"
            assert ws.sent[0]["command"] == "echo TEST"
            assert ws.sent[0]["timeout_sec"] == 15
            assert result["exit_code"] == 0
            assert result["output"] == "EXEC OK"
            assert result["timed_out"] is False
        finally:
            reader.cancel()
            await asyncio.gather(reader, return_exceptions=True)

    asyncio.run(check())


def test_session_exec_error_and_timeout():
    import json

    class FakeWS:
        def __init__(self, response):
            self.queue = asyncio.Queue()
            self.response = response

        async def send(self, frame):
            msg = json.loads(frame)
            result = {"type": "result", "id": msg["id"]}
            result.update(self.response)
            await self.queue.put(json.dumps(result))

        async def __aiter__(self):
            while True:
                yield await self.queue.get()

    async def run_case(response, expect_error=False):
        ws = FakeWS(response)
        session = taskbridge.Session(ws, {
            "instruction": "Test exec errors",
            "workdir": "/tmp",
            "limits": {},
        })
        reader = asyncio.create_task(session._read())
        try:
            if expect_error:
                try:
                    await session.exec("false", 5)
                except taskbridge.TaskError:
                    return
                raise AssertionError("Expected TaskError")
            result = await session.exec("sleep 10", 1)
            assert result["timed_out"] is True
            assert result["exit_code"] == 124
        finally:
            reader.cancel()
            await asyncio.gather(reader, return_exceptions=True)

    async def check():
        await run_case({
            "ok": False,
            "error": "command failed",
        }, expect_error=True)

        await run_case({
            "ok": True,
            "exit_code": 124,
            "output": "timeout",
            "truncated": False,
            "timed_out": True,
        })

    asyncio.run(check())
