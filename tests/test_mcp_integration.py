import asyncio
import base64
import http.client
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import websockets
import taskbridge


def test_real_mcp_http_server_through_websocket_evaluator():
    observed = []

    class MCPHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_POST(self):
            size = int(self.headers.get("Content-Length", "0"))
            message = json.loads(self.rfile.read(size))
            observed.append((message, dict(self.headers)))

            method = message["method"]

            if method == "notifications/initialized":
                self.send_response(202)
                payload = b""
            else:
                if method == "initialize":
                    result = {
                        "protocolVersion": "2025-06-18",
                        "capabilities": {"tools": {"listChanged": False}},
                        "serverInfo": {
                            "name": "local-test-mcp",
                            "version": "1.0",
                        },
                    }
                elif method == "tools/list":
                    cursor = message.get("params", {}).get("cursor")
                    if cursor == "page-2":
                        result = {
                            "tools": [{
                                "name": "uppercase",
                                "description": "Convert text to uppercase",
                                "inputSchema": {"type": "object"},
                            }]
                        }
                    else:
                        result = {
                            "tools": [{
                                "name": "echo",
                                "description": "Return supplied text",
                                "inputSchema": {"type": "object"},
                            }],
                            "nextCursor": "page-2",
                        }
                elif method == "tools/call":
                    args = message["params"]["arguments"]
                    result = {
                        "content": [{
                            "type": "text",
                            "text": "echo:" + args["text"],
                        }],
                        "isError": False,
                    }
                else:
                    self.send_error(400, "Unexpected MCP method")
                    return

                payload = json.dumps({
                    "jsonrpc": "2.0",
                    "id": message["id"],
                    "result": result,
                }).encode()
                self.send_response(200)

            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("MCP-Session-Id", "local-session-1")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_args):
            pass

    http_server = ThreadingHTTPServer(("127.0.0.1", 0), MCPHandler)
    http_thread = threading.Thread(
        target=http_server.serve_forever, daemon=True
    )
    http_thread.start()
    http_port = http_server.server_address[1]

    async def check():
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            ws_port = sock.getsockname()[1]

        async def agent(session):
            client = taskbridge.MCPClient(
                session, "https://mcp.example.test/base"
            )
            initialized = await client.initialize()
            tools = await client.list_tools()
            called = await client.call_tool(
                "echo", {"text": "TITAN"}
            )
            return json.dumps({
                "initialized": initialized,
                "tools": tools,
                "called": called,
            })

        server = asyncio.create_task(
            taskbridge.serve_forever(agent, ws_port)
        )

        try:
            await asyncio.sleep(0.2)
            async with websockets.connect(
                f"ws://127.0.0.1:{ws_port}"
            ) as ws:
                await ws.send(json.dumps({
                    "type": "task",
                    "instruction": "Test real local MCP integration",
                    "workdir": "/tmp",
                    "limits": {},
                    "mcp_servers": [{
                        "name": "demo",
                        "url": "https://mcp.example.test/base",
                    }],
                }))

                while True:
                    frame = json.loads(await asyncio.wait_for(
                        ws.recv(), 10
                    ))

                    if frame["type"] == "http":
                        request_url = urlsplit(frame["url"])
                        body = base64.b64decode(frame["body_b64"])

                        def forward():
                            conn = http.client.HTTPConnection(
                                "127.0.0.1", http_port, timeout=5
                            )
                            try:
                                conn.request(
                                    frame["method"],
                                    request_url.path or "/",
                                    body=body,
                                    headers=frame.get("headers", {}),
                                )
                                response = conn.getresponse()
                                data = response.read()
                                return (
                                    response.status,
                                    dict(response.getheaders()),
                                    data,
                                )
                            finally:
                                conn.close()

                        status, headers, data = await asyncio.to_thread(
                            forward
                        )
                        await ws.send(json.dumps({
                            "type": "result",
                            "id": frame["id"],
                            "ok": True,
                            "status": status,
                            "headers": headers,
                            "body_b64": base64.b64encode(data).decode(),
                            "truncated": False,
                        }))
                    elif frame["type"] == "done":
                        result = json.loads(frame["final_message"])
                        break
                    else:
                        raise AssertionError(
                            f"Unexpected evaluator frame: {frame}"
                        )

                assert result["initialized"]["protocolVersion"] == "2025-06-18"
                assert [t["name"] for t in result["tools"]] == [
                    "echo", "uppercase"
                ]
                assert result["called"]["content"][0]["text"] == "echo:TITAN"
                assert len(observed) == 5

                methods = [item[0]["method"] for item in observed]
                assert methods == [
                    "initialize",
                    "notifications/initialized",
                    "tools/list",
                    "tools/list",
                    "tools/call",
                ]

                # Session identity must persist after initialization.
                for message, headers in observed[1:]:
                    assert headers.get("Mcp-Session-Id") == "local-session-1"

                # Protocol version must be sent after the handshake.
                assert {k.lower(): v for k, v in observed[2][1].items()}.get("mcp-protocol-version") == "2025-06-18"

        finally:
            server.cancel()
            await asyncio.gather(server, return_exceptions=True)

    try:
        asyncio.run(check())
    finally:
        http_server.shutdown()
        http_server.server_close()
        http_thread.join(timeout=3)
