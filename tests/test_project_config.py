import tomllib
from pathlib import Path


def test_project_configuration():
    config = tomllib.loads(
        Path("pyproject.toml").read_text()
    )

    assert config["project"]["name"] == "titan-agent-harness"
    assert config["project"]["version"] == "0.1.0"
    assert config["tool"]["pytest"]["ini_options"]["testpaths"] == ["tests"]


def test_submission_configuration():
    config = Path("submission.yaml").read_text()
    for field in ("name:", "model_api:", "install:", "serve:"):
        assert field in config
    assert Path("serve.py").is_file()
