"""Turning text into search terms: lower case, drop filler words, cut word endings, add synonyms."""
from __future__ import annotations

import re

# Words that say nothing about the topic of a question.
STOPWORDS = set("""
a an the and or but if of to in on at by for from with about into as than then so after before above below
i me my mine myself we our you your yourself he she they them their it its this that these those there here
is are was were be been being am do does did done have has had will would shall should can could may might must
what when where which who whom whose why how many much long often soon
get got gets getting give gives giving gave given take takes taking took taken make makes making made let
go goes going went know tell say said want wants wanted need start begin happen happens expected supposed
any some all each every other more most only also just very really right still now until instead next
please kindly hi hello hey thanks thank question quick ok okay ll ve re don doesn isn
maximum max minimum amount percentage percent money quota entitlement rs inr rupee rupees come comes keep stay
up under limit limits current currently read heard told says old older earlier previous previously circular
company employee employees staff handbook policy policies rule rules allowed allow
""".split())

# Everyday words people use -> the words the handbook uses.
SYNONYMS = {
    "vacation": ["earned"], "pto": ["earned"], "annual": ["earned", "year"], "privilege": ["earned"],
    "yearly": ["year", "annual"], "age": ["aged"], "home": ["hybrid"],
    "stand": ["abbreviation"], "acronym": ["abbreviation"],
    "wfh": ["home", "hybrid"], "remote": ["home"], "remotely": ["home"],
    "married": ["marriage"], "marry": ["marriage"], "wedding": ["marriage"],
    "grandmother": ["grandparent"], "grandfather": ["grandparent"], "grandma": ["grandparent"],
    "grandpa": ["grandparent"], "died": ["bereavement"], "death": ["bereavement"], "passed": ["bereavement"],
    "funeral": ["bereavement"],
    "pregnant": ["maternity"], "pregnancy": ["maternity"], "baby": ["maternity", "paternity", "birth"],
    "father": ["paternity", "parents"], "dad": ["paternity", "parents"], "mother": ["maternity", "parents"],
    "mom": ["maternity", "parents"], "ill": ["sick", "illness"], "unwell": ["sick"], "fever": ["sick"],
    "doctor": ["medical"], "quit": ["resign", "leave"], "resignation": ["resign"], "leaving": ["leave", "resign"],
    "join": ["joiner"], "joined": ["joiner"], "joining": ["joiner"], "forgot": ["forget"],
    "boss": ["manager"], "off": ["leave"], "pc": ["laptop"], "computer": ["laptop"], "ram": ["memory"],
    "broke": ["damage"], "broken": ["damage"], "break": ["damage"], "careless": ["carelessness"],
    "phone": ["mobile"], "cellphone": ["mobile"], "wifi": ["internet"], "broadband": ["internet"],
    "furniture": ["chair", "desk"], "hometown": ["city"], "back": ["repay"],
    "accommodation": ["hotel"], "lodging": ["hotel"], "normal": ["standard"], "weekday": ["day"],
    "abroad": ["international"], "overseas": ["international"], "foreign": ["international"],
    "dollars": ["us"], "usd": ["us"], "diem": ["daily", "allowance"], "fly": ["flight"], "plane": ["flight"],
    "kilometre": ["km"], "kilometer": ["km"], "mileage": ["km"], "petrol": ["km", "vehicle"],
    "scooter": ["two", "wheeler"], "bike": ["two", "wheeler"], "motorcycle": ["two", "wheeler"],
    "reimbursement": ["claim", "reimbursed"], "reimburse": ["claim", "reimbursed"], "refund": ["claim"],
    "bill": ["receipt"], "dinner": ["meal"], "lunch": ["meal"], "food": ["meal"],
    "certification": ["course"], "budget": ["pays"], "spend": ["pays", "cost"], "training": ["learning", "course"],
    "mediclaim": ["health", "insurance"], "medical": ["health"], "checkup": ["check"],
    "present": ["gift"], "presents": ["gift"], "value": ["worth"], "appraisal": ["performance", "review"],
    "rating": ["performance"], "refer": ["referral"], "referring": ["refer", "referral"], "friend": ["refer"],
    "mandatory": ["least"], "compulsory": ["mandatory", "least"], "late": ["grace"], "comp": ["compensatory"],
    "overtime": ["compensatory"], "sunday": ["weekly", "weekend"], "saturday": ["weekly", "weekend"],
    "fnf": ["settlement"], "relieving": ["settlement"], "badge": ["card"],
    "clothes": ["dress"], "wear": ["dress"], "jeans": ["dress"],
}


def words(text: str) -> list[str]:
    """Lower-case words and numbers. '₹1,50,000' becomes '150000' so amounts match however they are typed,
    and 'F&F' becomes 'fnf' so it isn't lost as two single letters."""
    text = re.sub(r"(?<=\d),(?=\d)", "", text.lower().replace("₹", " ").replace("f&f", "fnf"))
    return [w for w in re.findall(r"[a-z0-9]+", text) if len(w) > 1 or w.isdigit()]


def stem(word: str) -> str:
    """A very small stemmer: 'leaves' -> 'leav', 'joining' -> 'join', 'replaced' -> 'replac'.

    It only has to make the question and the handbook agree, so it does not need to give real words.
    """
    if word.isdigit() or len(word) <= 3:
        return word
    if word.endswith("ies") and len(word) > 4:
        word = word[:-3] + "y"
    elif word.endswith("ing") and len(word) > 5:
        word = word[:-3]
    elif word.endswith("ed") and len(word) > 4:
        word = word[:-2]
    elif word.endswith("s") and not word.endswith("ss"):
        word = word[:-1]
    return word[:-1] if word.endswith("e") and len(word) > 3 else word


SYNONYMS_BY_STEM = {stem(word): others for word, others in SYNONYMS.items()}


def is_stopword(word: str) -> bool:
    return word in STOPWORDS or stem(word) in STOPWORDS


def terms(text: str) -> list[str]:
    """The stemmed words of a text, without stopwords. Used for the handbook and for sentences."""
    return [stem(w) for w in words(text) if not is_stopword(w)]


def synonyms_of(word: str) -> set[str]:
    """Stems of the handbook words that mean the same. Looked up by stem too, so "bills" finds "bill"."""
    found = SYNONYMS.get(word) or SYNONYMS_BY_STEM.get(stem(word), [])
    return {stem(other) for other in found}


def query_terms(text: str) -> list[set[str]]:
    """The search terms of a question. Each term is a set: the word itself plus its synonyms."""
    found = []
    for word in words(text):
        if is_stopword(word):
            continue
        options = {stem(word)} | synonyms_of(word)
        if options not in found:
            found.append(options)
    return found
