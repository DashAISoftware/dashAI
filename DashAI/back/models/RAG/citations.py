"""Inline citation markers for RAG answers.

Retrieved chunks are numbered from ``FIRST_CITATION_NUMBER`` in retrieval
order and shown to the LLM as ``[n]`` markers. The generated answer cites
them with the same bracketed numbers, which are extracted here. A cited
number that matches no retrieved chunk is reported, never treated as an error.
"""

from __future__ import annotations

import re
from typing import Collection, Iterator, List, Sequence

FIRST_CITATION_NUMBER = 1
CITATION_MARKER_TEMPLATE = "[{number}]"
# A run of one or more adjacent markers such as "[1]" or "[1][3]". A run must
# not start right after a word character, ")" or "]", so code-like indexing
# such as "a[0]" or "arr[1][2]" is not read as a citation.
CITATION_RUN_PATTERN = re.compile(r"(?<![\w)\]])(?:\[[0-9]+\])+")
CITATION_NUMBER_PATTERN = re.compile(r"\[([0-9]+)\]")
NO_CHUNKS_DESCRIPTION = "no chunks were retrieved"
# Fenced and inline code are not prose: a bracketed number there (``x = [5]``)
# is code, not a citation, matching how the frontend skips code nodes.
CODE_SPAN_PATTERN = re.compile(r"```.*?```|`[^`\n]*`", re.DOTALL)


def _iter_citation_numbers(message: str) -> Iterator[int]:
    """Yield every citation number in ``message``, in order of appearance.

    Args:
        message: The generated answer text.

    Yields:
        Each cited number, duplicates included.
    """
    prose = CODE_SPAN_PATTERN.sub(" ", message)
    for run in CITATION_RUN_PATTERN.finditer(prose):
        for number in CITATION_NUMBER_PATTERN.finditer(run.group(0)):
            yield int(number.group(1))


def extract_citation_numbers(message: str) -> List[int]:
    """Extract the distinct citation numbers cited in a message.

    Args:
        message: The generated answer text.

    Returns:
        The cited numbers without duplicates, in first-seen order. Empty
        when the message contains no citation markers.
    """
    numbers: List[int] = []
    for number in _iter_citation_numbers(message):
        if number not in numbers:
            numbers.append(number)
    return numbers


def find_invalid_citations(
    numbers: Sequence[int],
    valid_numbers: Collection[int],
) -> List[int]:
    """Return the cited numbers that match no retrieved chunk.

    An unmatched number is not an error: documents often carry their own
    bracketed references, such as a footnote "[14]", that the answer may
    quote, and the frontend shows a marker with no matching chunk as plain
    text.

    Args:
        numbers: The cited numbers, as returned by extract_citation_numbers.
        valid_numbers: The citation numbers of the retrieved chunks.

    Returns:
        The numbers of ``numbers`` that are not in ``valid_numbers``, in the
        same order. Empty when every number is valid.
    """
    return [number for number in numbers if number not in valid_numbers]


def describe_invalid_citations(
    invalid: Sequence[int],
    valid_numbers: Collection[int],
) -> str:
    """Describe the citations that match no retrieved chunk.

    Args:
        invalid: The cited numbers that are not valid.
        valid_numbers: The numbers of the retrieved chunks.

    Returns:
        A human readable description naming the invalid numbers and the
        valid range.
    """
    cited = ", ".join(CITATION_MARKER_TEMPLATE.format(number=n) for n in invalid)
    if not valid_numbers:
        return f"Answer cites {cited}, but {NO_CHUNKS_DESCRIPTION}."
    return (
        f"Answer cites {cited}, which do not match any retrieved chunk. "
        f"Valid citation numbers are {min(valid_numbers)} to {max(valid_numbers)}."
    )
