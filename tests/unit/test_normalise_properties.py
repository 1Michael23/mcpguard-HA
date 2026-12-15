"""Property-based tests for target normalisation (plan §11.2, §20.1)."""

from __future__ import annotations

from hypothesis import assume, given, settings, strategies as st
import pytest

from custom_components.mcpguard.resolve import ENTITY_ID, TargetError, normalise_entity_ids

DOMAIN_PART = st.from_regex(r"[a-z_]{1,12}", fullmatch=True)
OBJECT_PART = st.from_regex(r"[a-z0-9_]{1,24}", fullmatch=True)
ENTITY_IDS = st.lists(st.builds(lambda d, o: f"{d}.{o}", DOMAIN_PART, OBJECT_PART), min_size=1, max_size=8, unique=True)
ASCII_SPACE = st.text(alphabet=" \t", max_size=3)


def _try(values: list[str]) -> list[str] | None:
    try:
        return normalise_entity_ids(values)
    except TargetError:
        return None


@settings(max_examples=300)
@given(st.lists(st.text(max_size=40), min_size=1, max_size=5))
def test_output_is_always_well_formed(values: list[str]) -> None:
    out = _try(values)
    if out is None:
        return
    assert out, "accepted input never normalises to nothing"
    for eid in out:
        assert ENTITY_ID.fullmatch(eid) and eid.isascii() and len(eid) <= 255
        assert eid not in ("all", "none")
    assert len(set(out)) == len(out)
    assert normalise_entity_ids(out) == out  # idempotent


@given(ENTITY_IDS, st.data())
def test_casing_whitespace_and_commas_do_not_matter(ids: list[str], data: st.DataObject) -> None:
    def disguise(eid: str) -> str:
        cased = "".join(c.upper() if data.draw(st.booleans()) else c for c in eid)
        return data.draw(ASCII_SPACE) + cased + data.draw(ASCII_SPACE)

    # Split the IDs into consecutive groups joined by commas, in the original order.
    cuts = sorted(data.draw(st.sets(st.integers(1, len(ids) - 1))) if len(ids) > 1 else set())
    groups = [ids[a:b] for a, b in zip([0, *cuts], [*cuts, len(ids)], strict=True)]
    disguised = [",".join(disguise(e) for e in group) for group in groups]
    assert normalise_entity_ids(disguised) == ids


@given(ENTITY_IDS, st.sampled_from(["{{", "{%", "{#"]), st.integers(0, 100), st.data())
def test_template_markers_always_rejected(ids: list[str], marker: str, pos: int, data: st.DataObject) -> None:
    i = data.draw(st.integers(0, len(ids) - 1))
    target = ids[i]
    at = pos % (len(target) + 1)
    poisoned = [*ids[:i], target[:at] + marker + target[at:], *ids[i + 1 :]]
    with pytest.raises(TargetError):
        normalise_entity_ids(poisoned)


@settings(max_examples=300)
@given(ENTITY_IDS, st.characters(min_codepoint=0x80), st.integers(0, 100), st.data())
def test_non_ascii_look_alikes_always_rejected(ids: list[str], char: str, pos: int, data: st.DataObject) -> None:
    """Unicode look-alikes must not normalise onto a real ID (e.g. KELVIN SIGN lower-cases to `k`)."""
    i = data.draw(st.integers(0, len(ids) - 1))
    target = ids[i]
    at = pos % (len(target) + 1)
    poisoned = [*ids[:i], target[:at] + char + target[at:], *ids[i + 1 :]]
    with pytest.raises(TargetError):
        normalise_entity_ids(poisoned)


@given(ENTITY_IDS, st.data())
def test_duplicates_after_normalisation_rejected(ids: list[str], data: st.DataObject) -> None:
    dup = data.draw(st.sampled_from(ids))
    assume(dup.upper() != dup)  # make the duplicate differ only by case
    with pytest.raises(TargetError):
        normalise_entity_ids([*ids, dup.upper()])


def test_kelvin_sign_regression() -> None:
    with pytest.raises(TargetError):
        normalise_entity_ids(["light.Kitchen"])  # KELVIN SIGN, lower() gives ASCII "k"
