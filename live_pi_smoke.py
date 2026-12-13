import asyncio
import base64
import json
import socket
import tempfile
from pathlib import Path

import websockets
import harness
import taskbridge


async def main():
    with tempfile.TemporaryDirectory(prefix="pi-smoke-") as tmp:
        root = Path(tmp).resolve()

        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]

        async def evaluator():
            server = asyncio.create_task(
                taskbridge.serve_forever(harness.solve, port)
            )
            try:
                await asyncio.sleep(0.3)
                async with websockets.connect(
                    f"ws://127.0.0.1:{port}", max_size=taskbridge.MAX_FRAME
                ) as ws:
                    await ws.send(json.dumps({
                        "type": "task",
                        "instruction": (
                            "Use the write tool to create a file named "
                            "proof.txt containing exactly: TITAN PI LIVE OK "
                            "Then use the read tool to read it. "
                            "Your final answer must report the exact contents."
                        ),
                        "workdir": str(root),
                        "limits": {"agent_timeout_sec": 240},
                        "mcp_servers": [],
                    }))

                    while True:
                        msg = json.loads(await asyncio.wait_for(ws.recv(), 260))
                        if msg.get("type") == "done":
                            return msg.get("final_message", "")
                        if msg.get("type") == "error":
                            raise RuntimeError(msg.get("message"))

                        kind = msg.get("type")
                        rid = msg.get("id")
                        result = {"type": "result", "id": rid, "ok": True}

                        raw_path = Path(msg.get("path", ""))
                        path = (raw_path if raw_path.is_absolute() else root / raw_path).resolve()
                        if root not in path.parents and path != root:
                            result.update(ok=False, error="path outside test directory")
                        elif kind == "write_file":
                            data = base64.b64decode(msg["content_b64"])
                            path.parent.mkdir(parents=True, exist_ok=True)
                            mode = "ab" if msg.get("append") else "wb"
                            with path.open(mode) as f:
                                f.write(data)
                            result["size"] = path.stat().st_size
                        elif kind == "read_file":
                            if not path.is_file():
                                result.update(ok=False, error="file not found")
                            else:
                                data = path.read_bytes()
                                result.update(
                                    content_b64=base64.b64encode(data).decode(),
                                    size=len(data),
                                    truncated=False,
                                )
                        elif kind == "exec":
                            result.update(
                                ok=False, error="Shell disabled in smoke test"
                            )
                        else:
                            result.update(ok=False, error=f"unsupported request: {kind}")

                        await ws.send(json.dumps(result))
            finally:
                server.cancel()
                await asyncio.gather(server, return_exceptions=True)

        answer = await evaluator()
        proof = root / "proof.txt"
        print("PI FINAL:", answer)
        print("FILE CREATED:", proof.is_file())
        if proof.is_file():
            print("FILE CONTENT:", proof.read_text())
        if not proof.is_file() or proof.read_text() != "TITAN PI LIVE OK":
            raise SystemExit("LIVE PI TEST FAILED")
        print("LIVE PI TEST PASSED")


if __name__ == "__main__":
    asyncio.run(main())
