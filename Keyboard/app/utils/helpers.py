"""Utility functions and helpers for the transliteration app."""

import re
from typing import List, Tuple, Optional


def normalize_roman_text(text: str) -> str:
    """
    Normalize Roman Hindi input.
    - Lowercase
    - Remove extra whitespace
    - Preserve punctuation
    """
    if not text:
        return ""
    return " ".join(text.lower().split())


def split_into_words(text: str) -> List[str]:
    """Split text into words while preserving punctuation context."""
    return re.findall(r'\b[a-zA-Z]+\b', text.lower())


def extract_last_word(text: str) -> str:
    """Extract the last word from text for suggestion purposes."""
    words = re.findall(r'[a-zA-Z]+', text.lower())
    return words[-1] if words else ""


def is_complete_word(text: str) -> bool:
    """Check if text ends with a word boundary (space, punctuation, etc.)."""
    if not text:
        return False
    return text[-1] in [' ', '\n', '\t', ',', '.', '!', '?', ';', ':', '"', "'"]


def get_word_boundaries(text: str, position: int) -> Tuple[int, int]:
    """
    Get the start and end positions of the word at the given position.
    
    Returns:
        Tuple of (start_pos, end_pos)
    """
    # Find word start
    start = position
    while start > 0 and text[start - 1].isalpha():
        start -= 1
    
    # Find word end
    end = position
    while end < len(text) and text[end].isalpha():
        end += 1
    
    return start, end


def preserve_case(original: str, converted: str) -> str:
    """
    Try to preserve the case pattern of the original word in the converted word.
    This is a best-effort function for mixed-case preservation.
    """
    if not original or not converted:
        return converted
    
    # If original starts with capital, try to preserve it
    if original[0].isupper():
        # This is tricky with Devanagari, so we just return as-is
        pass
    
    return converted


def is_hindi_text(text: str) -> bool:
    """Check if text contains Hindi (Devanagari) characters."""
    hindi_range = r'[\u0900-\u097F]'
    return bool(re.search(hindi_range, text))


def is_roman_text(text: str) -> bool:
    """Check if text is Roman script."""
    return bool(re.search(r'[a-zA-Z]', text))


def count_words(text: str) -> int:
    """Count the number of words in text."""
    return len(split_into_words(text))


def has_mixed_script(text: str) -> bool:
    """Check if text contains both Roman and Hindi characters."""
    has_roman = is_roman_text(text)
    has_hindi = is_hindi_text(text)
    return has_roman and has_hindi


def sanitize_for_clipboard(text: str) -> str:
    """Ensure text is safe for clipboard operations."""
    if not text:
        return ""
    # Remove any null bytes or other problematic characters
    return text.replace('\x00', '')


def validate_hindi_output(text: str) -> bool:
    """
    Validate that Hindi output looks reasonable.
    Returns True if text contains valid Hindi characters or is empty.
    """
    if not text:
        return True
    
    # Check if it contains mostly valid Devanagari characters
    hindi_chars = len(re.findall(r'[\u0900-\u097F]', text))
    total_chars = len(text)
    
    # Allow some punctuation/numbers, but majority should be Hindi
    return hindi_chars >= total_chars * 0.7 or total_chars < 5


def truncate_text(text: str, max_length: int) -> str:
    """Truncate text to maximum length while respecting word boundaries."""
    if len(text) <= max_length:
        return text
    
    truncated = text[:max_length]
    # Try to cut at a word boundary
    last_space = truncated.rfind(' ')
    if last_space > 0 and last_space > max_length * 0.7:
        truncated = truncated[:last_space]
    
    return truncated + "..."


def generate_debug_info(roman: str, hindi: str) -> str:
    """Generate debug information for transliteration mismatches."""
    return f"Roman: '{roman}' -> Hindi: '{hindi}' (len: {len(roman)} -> {len(hindi)})"
