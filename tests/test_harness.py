import subprocess
from types import SimpleNamespace

import harness


def clear_provider_env(monkeypatch):
    for key in (
        "ANTHROPIC_BASE_URL",
        "GOOGLE_GEMINI_BASE_URL",
        "MODEL_BASE_URL",
    ):
        monkeypatch.delenv(key, raising=False)


def test_provider_anthropic(monkeypatch):
    clear_provider_env(monkeypatch)
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://anthropic.test")

    name, config = harness.provider()

    assert name == "anthropic"
    assert config["baseUrl"] == "https://anthropic.test"
    assert config["api"] == "anthropic-messages"
    assert config["apiKey"] == "$ANTHROPIC_API_KEY"
    assert config["compat"] == harness.COMPAT


def test_provider_google(monkeypatch):
    clear_provider_env(monkeypatch)
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", "https://google.test")

    name, config = harness.provider()

    assert name == "google"
    assert config["baseUrl"] == "https://google.test/v1beta"
    assert config["api"] == "google-generative-ai"
    assert config["apiKey"] == "$GEMINI_API_KEY"


def test_provider_custom_model(monkeypatch):
    clear_provider_env(monkeypatch)
    monkeypatch.setenv("MODEL_BASE_URL", "https://openrouter.ai/api/v1")

    name, config = harness.provider()

    assert name == "model"
    assert config["baseUrl"] == "https://openrouter.ai/api/v1"
    assert config["api"] == "openai-completions"
    assert config["apiKey"] == "$MODEL_API_KEY"


def test_provider_anthropic_has_priority(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://anthropic.test")
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", "https://google.test")
    monkeypatch.setenv("MODEL_BASE_URL", "https://model.test")

    name, _ = harness.provider()

    assert name == "anthropic"


def test_in_catalog_match(monkeypatch):
    monkeypatch.setattr(
        harness.subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(
            stdout="model openrouter/free\n"
        ),
    )

    assert harness.in_catalog("model", "openrouter/free", {}) is True


def test_in_catalog_no_match(monkeypatch):
    monkeypatch.setattr(
        harness.subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(stdout="model other-model\n"),
    )

    assert harness.in_catalog("model", "openrouter/free", {}) is False


def test_in_catalog_timeout(monkeypatch):
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("pi", 30)

    monkeypatch.setattr(harness.subprocess, "run", timeout)

    assert harness.in_catalog("model", "openrouter/free", {}) is False


def test_in_catalog_os_error(monkeypatch):
    def missing_pi(*args, **kwargs):
        raise OSError("Pi not found")

    monkeypatch.setattr(harness.subprocess, "run", missing_pi)

    assert harness.in_catalog("model", "openrouter/free", {}) is False


class FakeRelay:
    def mcp_url(self, name):
        return f"http://127.0.0.1:8765/token/mcp/{name}/"


def configure_test(monkeypatch, tmp_path, servers=None, catalog=True):
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    monkeypatch.setenv("MODEL_BASE_URL", "https://openrouter.ai/api/v1")
    monkeypatch.delenv("ANTHROPIC_BASE_URL", raising=False)
    monkeypatch.delenv("GOOGLE_GEMINI_BASE_URL", raising=False)
    monkeypatch.setattr(harness, "in_catalog", lambda *a: catalog)

    session = SimpleNamespace(mcp_servers=servers or [])
    env = {}

    result = harness.configure(
        tmp_path, FakeRelay(), session, env
    )
    return result


def test_configure_writes_model_config(monkeypatch, tmp_path):
    name, model = configure_test(monkeypatch, tmp_path)

    config = __import__("json").loads(
        (tmp_path / "models.json").read_text()
    )

    assert (name, model) == ("model", "openrouter/free")
    assert config["providers"]["model"]["baseUrl"] == (
        "https://openrouter.ai/api/v1"
    )


def test_configure_adds_unknown_model(monkeypatch, tmp_path):
    configure_test(monkeypatch, tmp_path, catalog=False)

    config = __import__("json").loads(
        (tmp_path / "models.json").read_text()
    )
    models = config["providers"]["model"]["models"]

    assert models == [
        {
            "id": "openrouter/free",
            "name": "openrouter/free",
            **harness.UNKNOWN_MODEL,
        }
    ]


def test_configure_writes_settings(monkeypatch, tmp_path):
    configure_test(monkeypatch, tmp_path)

    settings = __import__("json").loads(
        (tmp_path / "settings.json").read_text()
    )

    assert settings["defaultProjectTrust"] == "never"
    assert settings["quietStartup"] is True
    assert settings["cacheWarming"] == "off"
    assert settings["retry"]["maxRetries"] == 6


def test_configure_writes_mcp_servers(monkeypatch, tmp_path):
    configure_test(
        monkeypatch,
        tmp_path,
        servers=[{"name": "search"}, {"name": "calculator"}],
    )

    mcp = __import__("json").loads(
        (tmp_path / "mcp.json").read_text()
    )

    assert set(mcp["mcpServers"]) == {"search", "calculator"}
    assert mcp["mcpServers"]["search"]["timeout"] == 300
    assert mcp["mcpServers"]["search"]["url"].endswith("/mcp/search/")


def test_configure_handles_no_mcp_servers(monkeypatch, tmp_path):
    configure_test(monkeypatch, tmp_path, servers=[])

    mcp = __import__("json").loads(
        (tmp_path / "mcp.json").read_text()
    )

    assert mcp == {"mcpServers": {}}


def test_run_message_end_updates_final_message_and_usage():
    import asyncio
    from harness import Run

    class Session:
        final_message = ""
        async def log(self, message):
            pass
        async def usage(self, model, **kwargs):
            self.usage_data = (model, kwargs)

    session = Session()
    run = Run(session, "test-model")

    asyncio.run(run.on_event({
        "type": "message_end",
        "message": {
            "role": "assistant",
            "content": [
                {"type": "text", "text": "  TITAN"},
                {"type": "text", "text": "_OK  "},
            ],
            "usage": {
                "input": 10, "cacheRead": 3,
                "cacheWrite": 2, "output": 5,
            },
        },
    }))

    assert run.replies == 1
    assert session.final_message == "TITAN\n_OK"
    assert session.usage_data == (
        "test-model",
        {
            "input_tokens": 15,
            "output_tokens": 5,
            "cache_read_tokens": 3,
        },
    )


def test_run_logs_model_error():
    import asyncio
    from harness import Run

    class Session:
        final_message = ""
        logs = []
        async def log(self, message):
            self.logs.append(message)
        async def usage(self, model, **kwargs):
            pass

    session = Session()
    run = Run(session, "test-model")

    asyncio.run(run.on_event({
        "type": "message_end",
        "message": {
            "role": "assistant",
            "stopReason": "error",
            "errorMessage": "provider failed",
            "content": [],
        },
    }))

    assert any("provider failed" in log for log in session.logs)


def test_run_logs_tool_execution():
    import asyncio
    from harness import Run

    class Session:
        logs = []
        async def log(self, message):
            self.logs.append(message)
        async def usage(self, model, **kwargs):
            pass

    session = Session()
    run = Run(session, "test-model")

    asyncio.run(run.on_event({
        "type": "tool_execution_start",
        "toolName": "bash",
        "args": {"command": "echo TITAN"},
    }))

    assert len(session.logs) == 1
    assert "bash" in session.logs[0]
    assert "echo TITAN" in session.logs[0]


def test_run_logs_retry_and_compaction_events():
    import asyncio
    from harness import Run

    class Session:
        logs = []
        async def log(self, message):
            self.logs.append(message)
        async def usage(self, model, **kwargs):
            pass

    session = Session()
    run = Run(session, "test-model")

    async def execute():
        await run.on_event({"type": "auto_retry_start"})
        await run.on_event({"type": "compaction_start"})

    asyncio.run(execute())

    assert len(session.logs) == 2
    assert "auto_retry_start" in session.logs[0]
    assert "compaction_start" in session.logs[1]


def test_run_on_line_ignores_invalid_json_and_processes_valid_json():
    import asyncio
    import json
    from harness import Run

    class Session:
        final_message = ""
        async def log(self, message):
            pass
        async def usage(self, model, **kwargs):
            pass

    session = Session()
    run = Run(session, "test-model")

    async def execute():
        await run.on_line(b"not-json")
        await run.on_line(json.dumps({
            "type": "message_end",
            "message": {
                "role": "assistant",
                "content": [{"type": "text", "text": "LINE_OK"}],
            },
        }).encode())

    asyncio.run(execute())

    assert run.replies == 1
    assert session.final_message == "LINE_OK"
