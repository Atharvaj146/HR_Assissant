"""Reads the handbook Markdown into sections, and each section into small pieces ("units") we can quote.

A unit is one sentence, one list item, or one table row written out with its column names, e.g.
"Grade: G2, Who: Senior associates, Daily allowance: ₹900, Hotel limit per night: ₹4,000."
"""
from __future__ import annotations

import re
from dataclasses import dataclass

SECTION_HEADING = re.compile(r"^### ((?:\d+|[A-Z])\.\d+) (.+)$")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z₹0-9])")
LIST_ITEM = re.compile(r"^(?:- |\d+\. )")


@dataclass
class Section:
    number: str       # "4.2" or "A.1"
    title: str        # "Earned leave"
    text: str         # the section body as written in the handbook
    units: list[str]  # sentences, list items and table rows

    @property
    def name(self) -> str:
        return f"{self.number} {self.title}"

    @property
    def superseded(self) -> bool:
        """Appendix A keeps old policies for reference only. They must never be used as an answer."""
        return self.number.startswith("A.")


def parse_sections(markdown: str) -> list[Section]:
    """Every '### x.y Title' section of the handbook, in order. Chapter intros and the contents are skipped."""
    sections = []
    heading, body = None, []
    for line in markdown.splitlines() + ["## end"]:
        match = SECTION_HEADING.match(line)
        if match or line.startswith("## "):
            if heading:
                text = "\n".join(body).strip()
                sections.append(Section(heading[0], heading[1], text, split_units(text)))
            heading, body = (match.groups() if match else None), []
        elif heading:
            body.append(line)
    return sections


def split_units(text: str) -> list[str]:
    """Split a section body into sentences, list items and table rows."""
    units, header = [], None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("|"):
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if all(set(cell) <= {"-"} for cell in cells):
                continue  # the |---|---| line under the header
            if header is None:
                header = cells
            else:
                units.append(table_row(header, cells))
            continue
        header = None
        if LIST_ITEM.match(line):
            units.append(LIST_ITEM.sub("", line))
        elif line:
            units.extend(SENTENCE_END.split(line))
    return units


def table_row(header: list[str], cells: list[str]) -> str:
    """Write a table row as a sentence, so it can be searched and quoted like any other unit."""
    return ", ".join(f"{name}: {value}" for name, value in zip(header, cells)) + "."
