import asyncio
import base64
import json
import socket
import subprocess
import tempfile
from pathlib import Path

import websockets
import harness
import taskbridge

calls = []

original_calc = taskbridge.check_calculation
original_convert = taskbridge.convert_units
original_compare = taskbridge.compare_values

def tracked_calc(*args):
    calls.append(("calculation", args[0]))
    return original_calc(*args)

def tracked_convert(*args):
    calls.append(("convert", args[1], args[2]))
    return original_convert(*args)

def tracked_compare(*args):
    calls.append(("compare",))
    return original_compare(*args)

taskbridge.check_calculation = tracked_calc
taskbridge.convert_units = tracked_convert
taskbridge.compare_values = tracked_compare


async def main():
    with tempfile.TemporaryDirectory(prefix="engineering-live-") as tmp:
        root = Path(tmp).resolve()
        shell_outputs = []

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
                    f"ws://127.0.0.1:{port}",
                    max_size=taskbridge.MAX_FRAME,
                ) as ws:
                    await ws.send(json.dumps({
                        "type": "task",
                        "instruction": (
                            "This is an engineering verification task. "
                            "You MUST call engineering_verify three times: "
                            "first multiply a=12 and b=8; "
                            "second convert value=250 from_unit=cm to_unit=m; "
                            "third compare actual=96 expected=96 tolerance=0. "
                            "Use the returned verified results. "
                            "Create engineering_report.txt with exactly these "
                            "three lines and no markdown: "
                            "area_m2=96\\nlength_m=2.5\\nverified=true\\n"
                            "Then use the read tool to read the file. "
"Then use the bash tool to run exactly pwd. "
                            "Report the contents in your final answer."
                        ),
                        "workdir": str(root),
                        "limits": {"agent_timeout_sec": 240},
                        "mcp_servers": [],
                    }))

                    while True:
                        msg = json.loads(
                            await asyncio.wait_for(ws.recv(), 260)
                        )
                        if msg.get("type") == "done":
                            return msg.get("final_message", "")
                        if msg.get("type") == "error":
                            raise RuntimeError(msg.get("message"))

                        kind = msg.get("type")
                        rid = msg.get("id")
                        result = {"type": "result", "id": rid, "ok": True}

                        raw_path = Path(msg.get("path", ""))
                        path = (
                            raw_path if raw_path.is_absolute()
                            else root / raw_path
                        ).resolve()

                        if root not in path.parents and path != root:
                            result.update(
                                ok=False, error="path outside test directory"
                            )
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
                            expected_command = (
                                f"cd '{root}' || exit 1\npwd"
                            )
                            if msg.get("command") != expected_command:
                                result.update(
                                    ok=False, error="command not allowed"
                                )
                            else:
                                completed = subprocess.run(
                                    ["bash", "-c", msg["command"]],
                                    cwd=root,
                                    capture_output=True,
                                    text=True,
                                    timeout=5,
                                    check=False,
                                )
                                shell_outputs.append(completed.stdout)
                                result.update(
                                    exit_code=completed.returncode,
                                    output=completed.stdout + completed.stderr,
                                    truncated=False,
                                    timed_out=False,
                                )
                        else:
                            result.update(
                                ok=False, error=f"unsupported request: {kind}"
                            )

                        await ws.send(json.dumps(result))
            finally:
                server.cancel()
                await asyncio.gather(server, return_exceptions=True)

        answer = await evaluator()
        report = root / "engineering_report.txt"
        expected = (
            "area_m2=96\n"
            "length_m=2.5\n"
            "verified=true\n"
        )

        print("PI FINAL:", answer)
        print("VERIFIER CALLS:", calls)
        print("SHELL OUTPUTS:", shell_outputs)
        print("REPORT EXISTS:", report.is_file())

        if report.is_file():
            content = report.read_text()
            print("REPORT CONTENT:")
            print(content, end="")

        required = {
            ("calculation", "multiply"),
            ("convert", "cm", "m"),
            ("compare",),
        }
        if (
            not report.is_file()
            or report.read_text() != expected
            or not required.issubset(set(calls))
            or shell_outputs != [str(root) + "\n"]
        ):
            raise SystemExit("ENGINEERING LIVE TEST FAILED")

        print("ENGINEERING LIVE TEST PASSED")


try:
    asyncio.run(main())
finally:
    taskbridge.check_calculation = original_calc
    taskbridge.convert_units = original_convert
    taskbridge.compare_values = original_compare
