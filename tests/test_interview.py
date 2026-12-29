"""The interview process, read from the posting's own words."""

from careerdesk.review.interview import process

SECTION = """Senior Engineer
About us
We build things.

Our interview process
Recruiter screen: a 30 minute call.
Technical Interview (60 min)
Onsite: system design and a project deep dive.

Benefits
Health, dental, vision."""


def test_a_process_section_is_taken_as_written_up_to_the_next_section():
    assert process(SECTION) == ["Recruiter screen: a 30 minute call.", "Technical Interview (60 min)",
                                "Onsite: system design and a project deep dive."]


def test_without_a_section_sentences_about_interview_stages_are_used():
    text = "Senior Engineer\nYou'll build things. The interview includes a take-home and a system design round. We like tea."
    assert process(text) == ["The interview includes a take-home and a system design round."]


def test_a_posting_that_says_nothing_gives_nothing():
    assert process("Senior Engineer\nWe build things with React.") == []
