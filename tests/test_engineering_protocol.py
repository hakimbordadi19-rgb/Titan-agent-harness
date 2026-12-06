from agent.engineering_protocol import (
    ENGINEERING_PROTOCOL,
    build_engineering_prompt,
)


def test_engineering_protocol_contains_all_stages():
    prompt = build_engineering_prompt()

    for stage in (
        "UNDERSTAND",
        "EXTRACT",
        "PLAN",
        "EXECUTE",
        "VERIFY",
        "DELIVER",
    ):
        assert stage in prompt


def test_engineering_protocol_requires_units_and_assumptions():
    prompt = build_engineering_prompt()

    assert "units" in prompt.lower()
    assert "assumptions" in prompt.lower()


def test_engineering_protocol_prevents_fake_verification():
    prompt = build_engineering_prompt()

    assert "Never claim" in prompt


def test_engineering_prompt_is_nonempty():
    assert build_engineering_prompt().strip()
