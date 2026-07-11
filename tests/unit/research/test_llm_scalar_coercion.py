"""LLM-parsed models coerce stray scalar numbers to str for str-typed fields.

LLMs frequently emit `time: 8` (int) where the schema wants text; strict pydantic
would reject it and crash the whole gathered research stage. _LLMParsed coerces
int/float/bool -> str for str-annotated fields only, leaving int/bool/list fields
(e.g. PWMWorkflowStep.number) untouched.
"""
from voice_of_agents.research.models import EpisodeStep, Hypothesis, PWMWorkflowStep


def test_episode_step_coerces_numeric_time_and_step():
    step = EpisodeStep(step=1, tool="none", input="", output="", time=8, blocker="none")
    assert step.time == "8"
    assert step.step == "1"


def test_numeric_fields_are_not_coerced():
    step = PWMWorkflowStep(
        number=3, action="a", tool="t", input="i", output="o", time=12,
        blocker="none", friction_risk="low",
    )
    assert step.number == 3  # int field preserved
    assert step.time == "12"  # str field coerced


def test_plain_strings_pass_through():
    h = Hypothesis(id="H1", statement="x", falsification_condition="y")
    assert h.id == "H1" and h.statement == "x"
