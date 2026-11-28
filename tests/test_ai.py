import pytest

from pcb_ai.ai import AIProviderError, _extract_json


def test_extract_json_from_plain_response():
    assert _extract_json('{"name":"demo"}') == {"name": "demo"}


def test_extract_json_from_markdown_fence():
    assert _extract_json('```json\n{"name":"demo"}\n```') == {"name": "demo"}


def test_reject_non_object_json():
    with pytest.raises(AIProviderError):
        _extract_json('[1, 2, 3]')
