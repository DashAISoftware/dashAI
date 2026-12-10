import pytest

from DashAI.back.job.base_job import join_error_messages


@pytest.mark.parametrize(
    ("messages", "expected"),
    [
        (
            ("Model training and evaluation failed", "Model training failed", "boom"),
            "Model training and evaluation failed. Model training failed. boom.",
        ),
        (
            ("Model training failed", ValueError("Input X contains NaN.")),
            "Model training failed. Input X contains NaN.",
        ),
        (
            ("Metric calculation failed", "Is the target numeric?"),
            "Metric calculation failed. Is the target numeric?",
        ),
        (("Model training failed", KeyError()), "Model training failed."),
        (("Model training failed", "  boom \n"), "Model training failed. boom."),
    ],
)
def test_joined_error_messages_read_as_separate_sentences(messages, expected):
    assert join_error_messages(*messages) == expected
