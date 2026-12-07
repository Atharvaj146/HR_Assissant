"""Tests for splitting the handbook into sections and units, and for the text helpers."""
from assistant.handbook import parse_sections, split_units, table_row
from assistant.text import query_terms, stem, synonyms_of, words

SMALL_HANDBOOK = """# Handbook

## Contents

- 1. Leave

## 4. Kinds of leave

Each section below describes one kind of leave.

### 4.1 Casual leave

Every employee gets 7 days of casual leave. Unused casual leave lapses.

### 4.2 Earned leave

| Status | Days |
|---|---|
| Confirmed | 18 days |

## Appendix A: Superseded policies

### A.1 Old earned leave (superseded by 4.2)

You could carry forward 60 days.
"""


def test_sections_are_found_with_number_and_title():
    sections = parse_sections(SMALL_HANDBOOK)
    assert [s.name for s in sections] == ["4.1 Casual leave", "4.2 Earned leave",
                                          "A.1 Old earned leave (superseded by 4.2)"]


def test_chapter_intro_is_not_part_of_a_section():
    first = parse_sections(SMALL_HANDBOOK)[0]
    assert "describes one kind" not in first.text


def test_appendix_a_is_marked_superseded():
    assert [s.superseded for s in parse_sections(SMALL_HANDBOOK)] == [False, False, True]


def test_sentences_become_units():
    assert split_units("Every employee gets 7 days. Unused leave lapses.") == [
        "Every employee gets 7 days.", "Unused leave lapses."]


def test_table_rows_keep_their_column_names():
    units = parse_sections(SMALL_HANDBOOK)[1].units
    assert units == ["Status: Confirmed, Days: 18 days."]


def test_table_row_text():
    assert table_row(["Grade", "Hotel"], ["G2", "₹4,000"]) == "Grade: G2, Hotel: ₹4,000."


def test_list_items_lose_their_marker():
    units = split_units("- Own car: ₹12 per km.\n1. Open the portal.")
    assert units == ["Own car: ₹12 per km.", "Open the portal."]


def test_f_and_f_is_kept_as_one_word():
    assert words("When is the F&F paid?") == ["when", "is", "the", "fnf", "paid"]


def test_synonyms_are_found_for_other_word_forms():
    assert stem("receipt") in synonyms_of("bills")


def test_amounts_are_written_without_commas_or_rupee_sign():
    assert words("₹1,50,000 per year") == ["150000", "per", "year"]


def test_stem_makes_word_forms_agree():
    assert stem("leaves") == stem("leave")
    assert stem("joining") == stem("joined") == stem("join")


def test_query_terms_drop_filler_and_add_synonyms():
    query = query_terms("How many days off for my wedding?")
    assert {stem("wedding"), stem("marriage")} in query
    assert all("how" not in options for options in query)
