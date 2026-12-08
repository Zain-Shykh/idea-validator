from orchestrator.services.discover import _repeats


def test_a_second_idea_with_the_same_title_words_is_a_repeat() -> None:
    first = "Personal Project Task Breakdown and Iteration Planner"
    assert _repeats("PersonalProjectPlanner", [first]) == first
    assert _repeats("AI-CRM Conceptualizer", [first]) is None
    assert _repeats("Planner", [first]) is None  # one word is not enough
