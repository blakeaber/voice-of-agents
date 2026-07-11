"""_parse_subject_record must not crash on sparse/malformed interview output.

A single subagent interview that returns no parseable YAML (or omits the
failure_or_abandonment_mode field) must not fail the whole gathered research run.
Non-adopter statuses require a non-empty failure mode, so it is backfilled with a
placeholder; adopters keep an empty failure mode (valid).
"""
from voice_of_agents.research.models import AdoptionStatus, ContextSegment, SamplingCell
from voice_of_agents.research.product_research import _parse_subject_record


def _cell(status: AdoptionStatus) -> SamplingCell:
    return SamplingCell(
        adoption_status=status,
        context_segment=ContextSegment.B2B_SMALL,
        subject_profile="test profile",
    )


def test_sparse_output_for_non_adopter_backfills_failure_mode():
    # No YAML at all — the exact shape that crashed the live run.
    rec = _parse_subject_record("thinking with no yaml block", "subject-01",
                                _cell(AdoptionStatus.EVALUATED_AND_REJECTED))
    assert rec.failure_or_abandonment_mode  # non-empty -> passes the model validator
    assert len(rec.verbatim_quote_bank) >= 5


def test_empty_yaml_does_not_crash():
    rec = _parse_subject_record("", "subject-02", _cell(AdoptionStatus.ABANDONER))
    assert rec.failure_or_abandonment_mode


def test_adopter_keeps_empty_failure_mode():
    rec = _parse_subject_record("", "subject-03", _cell(AdoptionStatus.ADOPTER))
    assert rec.failure_or_abandonment_mode == ""


def test_provided_failure_mode_is_preserved():
    raw = (
        "```yaml\n"
        "failure_or_abandonment_mode: churned after price hike\n"
        "verbatim_quote_bank:\n"
        "  - {key: Q1, text: it got too expensive}\n"
        "```"
    )
    rec = _parse_subject_record(raw, "subject-04", _cell(AdoptionStatus.ABANDONER))
    assert rec.failure_or_abandonment_mode == "churned after price hike"
