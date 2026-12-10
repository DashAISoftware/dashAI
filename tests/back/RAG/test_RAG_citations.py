"""Unit tests for the inline citation helpers of RAG answers.

Covers extraction of bracketed citation numbers from a generated message and
detection of the numbers that match no retrieved chunk.
"""

from __future__ import annotations

from DashAI.back.models.RAG.citations import (
    describe_invalid_citations,
    extract_citation_numbers,
    find_invalid_citations,
)


class TestExtractCitationNumbers:
    """Verify that bracketed citation markers are extracted from messages."""

    def test_single_marker(self):
        """A standalone [n] marker is extracted as an int."""
        assert extract_citation_numbers("Paris is the capital [1].") == [1]

    def test_adjacent_markers(self):
        """Adjacent markers such as [1][3] are both extracted, in order."""
        assert extract_citation_numbers("Two sources agree [1][3].") == [1, 3]

    def test_duplicates_are_removed_and_order_is_kept(self):
        """Repeated numbers are reported once, in first-seen order."""
        message = "First [2] then [1] and again [2]."
        assert extract_citation_numbers(message) == [2, 1]

    def test_marker_inside_parentheses(self):
        """A marker wrapped in parentheses is still a citation."""
        assert extract_citation_numbers("As stated (see [4]).") == [4]

    def test_index_notation_is_ignored(self):
        """Code-like indexing such as a[0] or arr[1][2] is not a citation."""
        assert extract_citation_numbers("Use a[0] and arr[1][2] in code.") == []

    def test_message_without_markers(self):
        """A message with no markers yields an empty list."""
        assert extract_citation_numbers("No sources needed here.") == []

    def test_empty_message(self):
        """An empty message yields an empty list."""
        assert extract_citation_numbers("") == []


class TestFindInvalidCitations:
    """Verify that cited numbers are checked against retrieved numbers."""

    def test_all_numbers_valid(self):
        """Every cited number is among the valid numbers → nothing invalid."""
        assert find_invalid_citations([1, 2], range(1, 3)) == []

    def test_no_citations_is_valid(self):
        """No cited numbers → nothing invalid, even with no retrieved chunks."""
        assert find_invalid_citations([], range(1, 1)) == []

    def test_number_above_range_is_invalid(self):
        """A cited number above the retrieved range is reported."""
        assert find_invalid_citations([5], range(1, 3)) == [5]

    def test_zero_is_invalid(self):
        """[0] is never a valid citation number."""
        assert find_invalid_citations([0], range(1, 3)) == [0]

    def test_citation_without_retrieved_chunks_is_invalid(self):
        """Any citation when nothing was retrieved is reported."""
        assert find_invalid_citations([1], range(1, 1)) == [1]

    def test_only_offending_numbers_are_returned_in_order(self):
        """Valid numbers are dropped and the invalid ones keep their order."""
        assert find_invalid_citations([4, 1, 7], range(1, 4)) == [4, 7]


class TestDescribeInvalidCitations:
    """Verify the description logged for unmatched citations."""

    def test_names_offending_numbers_and_valid_range(self):
        """The description names every invalid number and the valid range."""
        message = describe_invalid_citations([4, 7], range(1, 4))
        assert "[4]" in message
        assert "[7]" in message
        assert "[1]" not in message
        assert "1 to 3" in message

    def test_says_when_no_chunks_were_retrieved(self):
        """With no retrieved chunks the description says so."""
        assert "no chunks" in describe_invalid_citations([1], range(1, 1))


class TestCodeIsNotCited:
    """Bracketed numbers inside code spans are not citations."""

    def test_inline_and_fenced_code_ignored(self):
        message = "x `a = [9]` y\n```py\nb = [8]\n```\nfact [2]"
        assert extract_citation_numbers(message) == [2]
