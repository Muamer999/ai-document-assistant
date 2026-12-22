from collections.abc import Callable
from functools import cache

from tokenizers import Tokenizer

from document_assistant.config import E5_MODEL_NAME


@cache
def load_e5_offset_provider() -> Callable[[str], list[tuple[int, int]]]:
    """Reuse the E5 offset provider across documents in the same process."""
    tokenizer = Tokenizer.from_pretrained(E5_MODEL_NAME)
    tokenizer.no_truncation()

    def get_token_offsets(text: str) -> list[tuple[int, int]]:
        encoding = tokenizer.encode(text, add_special_tokens=False)
        return encoding.offsets

    return get_token_offsets
