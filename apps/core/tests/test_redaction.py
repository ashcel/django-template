from apps.core.redaction import REDACTED, redact, redact_sensitive


def test_redact_masks_nested_keys_case_insensitively_without_mutating_the_input():
    payload = {"email": "a@example.com", "Password": "hunter2", "nested": [{"otp": "123456", "ok": 1}]}

    cleaned = redact(payload)

    assert cleaned == {"email": "a@example.com", "Password": REDACTED, "nested": [{"otp": REDACTED, "ok": 1}]}
    assert payload["Password"] == "hunter2"


def test_processor_masks_event_dict_values_but_keeps_the_event_text():
    event = {"event": "password reset", "password": "x", "data": {"token": "t"}, "user_id": 3}

    out = redact_sensitive(None, "info", event)

    assert out["event"] == "password reset"
    assert out["password"] == REDACTED
    assert out["data"] == {"token": REDACTED}
    assert out["user_id"] == 3


def test_processor_is_part_of_the_configured_pipeline():
    from config.settings.components.logging import _SHARED_PROCESSORS

    assert redact_sensitive in _SHARED_PROCESSORS


def test_one_time_codes_are_masked():
    assert redact({"email": "a@example.com", "code": "123456"}) == {"email": "a@example.com", "code": REDACTED}
