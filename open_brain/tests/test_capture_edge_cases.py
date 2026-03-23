"""Edge case tests for capture.py capture_memory() validation."""

import pytest
from unittest.mock import patch, MagicMock

from open_brain.capture import capture_memory, CaptureError
from open_brain import config


# ------------------------------------------------------------------ #
# Helpers
# ------------------------------------------------------------------ #

def _mock_capture(text, source_agent, memory_type, area="general",
                  action_status=None, assigned_to=None, priority=None,
                  project=None, extra_metadata=None):
    """Call capture_memory but mock the embed + db insert to isolate validation."""
    with patch("open_brain.capture.embed_text") as mock_embed, \
         patch("open_brain.capture.db.insert_memory") as mock_insert:
        mock_embed.return_value = [0.0] * 384
        mock_insert.return_value = "test-uuid-1234"
        return capture_memory(
            text=text,
            source_agent=source_agent,
            memory_type=memory_type,
            area=area,
            action_status=action_status,
            assigned_to=assigned_to,
            priority=priority,
            project=project,
            extra_metadata=extra_metadata,
        )


# ------------------------------------------------------------------ #
# 1. Invalid area
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("invalid_area", [
    "infra",       # in DEFAULT_AREAS — should NOT raise; retest below
    "security",    # in DEFAULT_AREAS — should NOT raise
    "devops",      # in DEFAULT_AREAS — should NOT raise
    "nonexistent_area_xyz",
    "INVALID",
    "12345",
    "area@#$",
])
def test_invalid_area_raises(invalid_area):
    """Passing an area NOT in VALID_AREAS must raise CaptureError."""
    # Only test areas genuinely absent from VALID_AREAS
    if invalid_area not in config.VALID_AREAS:
        with pytest.raises(CaptureError) as exc_info:
            _mock_capture(
                text="test",
                source_agent="cc",
                memory_type="insight",
                area=invalid_area,
            )
        assert "Invalid area" in str(exc_info.value)
        print(f"[PASS] invalid area '{invalid_area}' -> CaptureError raised")
    else:
        # infra/security/devops ARE valid in DEFAULT_AREAS
        result = _mock_capture(text="test", source_agent="cc",
                               memory_type="insight", area=invalid_area)
        print(f"[PASS] area '{invalid_area}' is valid, no error raised")


# ------------------------------------------------------------------ #
# 2. Invalid memory_type
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("invalid_type", [
    "nonexistent_type",
    "INVALID",
    "note",          # looks similar but is not a valid type
    "summary",       # partial match for session_summary
    "",
    "Task",          # case-sensitive
])
def test_invalid_memory_type_raises(invalid_type):
    """Passing a memory_type NOT in VALID_MEMORY_TYPES must raise CaptureError."""
    if invalid_type not in config.VALID_MEMORY_TYPES:
        with pytest.raises(CaptureError) as exc_info:
            _mock_capture(
                text="test",
                source_agent="cc",
                memory_type=invalid_type,
                area="general",
            )
        assert "Invalid memory_type" in str(exc_info.value)
        print(f"[PASS] invalid memory_type '{invalid_type}' -> CaptureError raised")
    else:
        print(f"[INFO] '{invalid_type}' is actually valid, skipping error test")


# ------------------------------------------------------------------ #
# 3. Invalid source_agent format
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("invalid_agent,reason", [
    ("",                     "empty string"),
    ("a" * 31,               "31 chars (max is 30)"),
    ("agent@domain.com",      "contains @"),
    ("agent name",           "contains space"),
    ("agent'name",           "contains apostrophe"),
    ("agent name",           "contains space"),
    ("a" * 100,              "100 chars - very long"),
    ("x" * 1000,             "1000 chars - extremely long"),
    ("invalid!",              "exclamation mark"),
    ("invalid#hash",          "hash symbol"),
    ("agent\0null",           "null byte"),
])
def test_invalid_source_agent_raises(invalid_agent, reason):
    """source_agent validation must reject malformed strings."""
    # Skip if this agent happens to be in REGISTERED_AGENTS
    if invalid_agent and invalid_agent in config.REGISTERED_AGENTS:
        pytest.skip(f"'{invalid_agent}' is a registered agent")

    with pytest.raises(CaptureError) as exc_info:
        _mock_capture(
            text="test",
            source_agent=invalid_agent,
            memory_type="insight",
            area="general",
        )
    assert "Invalid source_agent" in str(exc_info.value)
    print(f"[PASS] invalid source_agent ({reason}) '{invalid_agent[:20]}...' -> CaptureError")


# ------------------------------------------------------------------ #
# 4. Happy path - all valid areas and memory_types
# ------------------------------------------------------------------ #

def test_happy_path_all_areas():
    """All areas in VALID_AREAS should succeed without raising."""
    for area in sorted(config.VALID_AREAS):
        try:
            result = _mock_capture(
                text=f"Testing area: {area}",
                source_agent="cc",
                memory_type="insight",
                area=area,
            )
            print(f"[PASS] area='{area}' -> uuid returned")
        except CaptureError as e:
            print(f"[FAIL] area='{area}' raised CaptureError: {e}")
            raise


def test_happy_path_all_memory_types():
    """All memory_types in VALID_MEMORY_TYPES should succeed without raising."""
    for mt in sorted(config.VALID_MEMORY_TYPES):
        kwargs = dict(
            text=f"Testing memory_type: {mt}",
            source_agent="cc",
            memory_type=mt,
            area="general",
        )
        # tasks require action_status
        if mt == "task":
            kwargs["action_status"] = "pending"
        try:
            result = _mock_capture(**kwargs)
            print(f"[PASS] memory_type='{mt}' -> uuid returned")
        except CaptureError as e:
            print(f"[FAIL] memory_type='{mt}' raised CaptureError: {e}")
            raise


# ------------------------------------------------------------------ #
# 5. Edge cases - text content
# ------------------------------------------------------------------ #

def test_text_empty_string_rejected():
    """Empty text is correctly rejected by sanitisation."""
    from open_brain.sanitise import SanitisationError
    with pytest.raises(SanitisationError, match="Empty text"):
        _mock_capture(text="", source_agent="cc", memory_type="insight", area="general")


@pytest.mark.parametrize("text_input,description", [
    ("Hello",                                      "short plain text"),
    ("Hello, World! 123",                           "plain ASCII"),
    ("Hello with unicode: \u00e9\u00e8\u00ea",     "Latin-1 unicode"),
    ("Emoji test: \U0001F600\U0001F4DD\U0001F4BB", "emoji"),
    ("\u4e2d\u6587\u5b57\u7b2c",                   "Chinese characters"),
    ("\u0420\u0443\u0441\u0441\u043a\u0438\u0439", "Cyrillic"),
    ("\u0627\u0644\u0639\u0631\u0628\u064a\u0629",  "Arabic"),
    ("Mix: \u00e9\u2764\U0001F600\uc11c\ub300",     "mixed scripts"),
    ("a" * 100,                                    "100 chars"),
    ("a" * 1000,                                   "1000 chars"),
    ("a" * 5000,                                   "5000 chars"),
    ("a" * 10000,                                  "10000 chars"),
    ("a" * 20000,                                  "20000 chars (very long)"),
    ("a" * 50000,                                  "50000 chars (extremely long)"),
    ("Newline\nTest\r\nCRLF",                      "various newline types"),
    ("Tab\there\tmultiple\ttabs",                   "tabs"),
    ("<script>alert('xss')</script>",              "potential XSS payload"),
    ("'; DROP TABLE memories; --",                  "SQL injection attempt"),
])
def test_text_edge_cases(text_input, description):
    """Text edge cases should be sanitised and accepted (no validation error)."""
    try:
        result = _mock_capture(
            text=text_input,
            source_agent="cc",
            memory_type="insight",
            area="general",
        )
        print(f"[PASS] text ({description}) -> uuid={result}")
    except CaptureError as e:
        print(f"[FAIL] text ({description}) raised CaptureError: {e}")
        raise


# ------------------------------------------------------------------ #
# Run summary
# ------------------------------------------------------------------ #

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])