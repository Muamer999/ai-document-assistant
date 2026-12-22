from collections.abc import Iterator
from unittest.mock import patch

import pytest

from document_assistant.ingestion import tokenization


@pytest.fixture(autouse=True)
def clear_offset_provider_cache() -> Iterator[None]:
    """Keep the mocked tokenizer local to each test."""
    tokenization.load_e5_offset_provider.cache_clear()
    yield
    tokenization.load_e5_offset_provider.cache_clear()


def test_offset_provider_reuses_tokenizer() -> None:
    with patch.object(tokenization, "Tokenizer") as tokenizer_class:
        get_offsets = tokenization.load_e5_offset_provider()

        get_offsets("Red fox")
        get_offsets("Vienna")
        next_document = tokenization.load_e5_offset_provider()
        next_document("Hello world")

        tokenizer_class.from_pretrained.assert_called_once_with(
            "intfloat/multilingual-e5-small"
        )

        tokenizer = tokenizer_class.from_pretrained.return_value

        assert tokenizer.encode.call_count == 3


def test_offset_provider_returns_source_offsets() -> None:
    with patch.object(tokenization, "Tokenizer") as tokenizer_class:
        tokenizer = tokenizer_class.from_pretrained.return_value
        expected_offsets = [(0, 3), (3, 4), (4, 7)]
        tokenizer.encode.return_value.offsets = expected_offsets

        get_offsets = tokenization.load_e5_offset_provider()
        offsets = get_offsets("Red fox")

        tokenizer.no_truncation.assert_called_once_with()
        tokenizer.encode.assert_called_once_with("Red fox", add_special_tokens=False)
        assert offsets == expected_offsets
