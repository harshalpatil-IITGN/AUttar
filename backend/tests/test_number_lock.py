"""Use fictional sources and identifiers for numeric verification tests."""

from dataclasses import replace

import pytest

from backend.app.verify.number_lock import (
    NumberClaim, ReviewedNumber, contains_number, normalize_number, verify_number,
)

SOURCE = "a" * 40 + "#1"
OTHER = "b" * 40 + "#1"


@pytest.mark.parametrize(
    ("unit", "claim_text", "source_literal"),
    [
        ("%", "7.00%", "७ प्रतिशत"),
        ("INR", "INR 1,50,000", "₹१.५ लाख"),
        ("INR", "Rs. 2,00,00,000", "२ करोड़"),
        ("INR", "₹ 2.5 lakh", "INR 250,000"),
        ("INR", "₹1–2 lakh", "INR 100000 to INR 200000"),
        ("%", "7.00% to 8%", "७–८%"),
        ("date", "2026-12-15", "१५/१२/२०२६"),
        ("date", "2026-12-15 to 2026-12-18", "१५/१२/२०२६ to १८/१२/२०२६"),
    ],
)
def test_normalized_values_match_reviewed_cited_source(unit, claim_text, source_literal):
    claim = NumberClaim("fixture-savings-a", "fixture-attribute", unit, claim_text, (SOURCE,))
    fact = ReviewedNumber(claim.product, claim.attribute, unit, SOURCE, source_literal, "authoritative")
    assert verify_number(claim, {SOURCE: f"Synthetic fixture lists {source_literal}."}, [fact])


@pytest.mark.parametrize(
    ("value", "unit"),
    [("7,00,00", "INR"), ("USD 150", "INR"), ("8%–7%", "%"),
     ("2026-02-30", "date"), ("2026-12", "date"), ("5–6–7%", "%")],
)
def test_unsupported_or_malformed_values_fail(value, unit):
    with pytest.raises(ValueError):
        normalize_number(value, unit)


def test_same_number_cannot_be_borrowed_across_product_attribute_or_source():
    claim = NumberClaim("fixture-fixed-deposit-a", "renewal-rate", "%", "7%", (SOURCE,))
    fact = ReviewedNumber(claim.product, claim.attribute, "%", SOURCE, "7%", "authoritative")
    chunks = {SOURCE: "Fake renewal rate is 7%.", OTHER: "Other fake rate is 7%."}
    assert verify_number(claim, chunks, [fact])
    assert not verify_number(claim, chunks, [replace(fact, product="fixture-fixed-deposit-b")])
    assert not verify_number(claim, chunks, [replace(fact, attribute="premature-withdrawal-rate")])
    assert not verify_number(claim, chunks, [replace(fact, source_id=OTHER)])
    assert not verify_number(replace(claim, source_ids=(SOURCE, "unknown")), chunks, [fact])


def test_unreviewed_conflicting_and_missing_literals_fail():
    claim = NumberClaim("fixture-savings", "service-fee", "%", "7%", (SOURCE, OTHER))
    good = ReviewedNumber(claim.product, claim.attribute, "%", SOURCE, "7%", "authoritative")
    chunks = {SOURCE: "The fake fee is 7%.", OTHER: "Another reviewed fixture says 8%."}
    assert not verify_number(claim, chunks, [replace(good, review_state="disputed")])
    assert not verify_number(claim, chunks, [replace(good, review_state="stale")])
    assert not verify_number(claim, {**chunks, SOURCE: "The fake fee is 17%."}, [good])
    assert not verify_number(claim, chunks, [good, replace(good, source_id=OTHER, source_value="8%")])


@pytest.mark.parametrize("text", ["₹", "७", "seven", "Rs.", "लाख", "२०२६-१२-१५"])
def test_numeric_indicator_blocks_unreviewed_excerpts(text):
    assert contains_number(text)
