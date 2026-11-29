"""The stop scan, the sensitive checks and the mail reader's line work as they were written
before they were made fast for oversize mail (perfection.md item 21).

Nothing runs this but tests/unit/test_fast_screens.py, which holds the fast code to the same
answer on every input. The functions and patterns are the old ones, word for word; only their
names lost the underscore (near's count of words is words_ here, and the IBAN and SSN patterns
have names), and what did not change is read from the modules (their tables and number checks).
"""

import re
import unicodedata

from doris import mail, screens, sensitive


def fold(text):
    """mail.fold_for_match, one category lookup per character."""
    text = unicodedata.normalize("NFKC", text or "")
    return "".join(ch for ch in text if unicodedata.category(ch) != "Cf")


# ---------------------------------------------------------------------------------------
# screens.py: the stop scan
# ---------------------------------------------------------------------------------------
def stop_norm(text):
    t = fold(text).lower()
    for a in screens._APOSTROPHES:
        t = t.replace(a, "")
    t = re.sub(r"[^\w\s]|_", " ", t)
    return re.sub(r"\s+", " ", t).strip()


PHRASE_FORMS = [(p, stop_norm(p)) for p in screens.STOP_PHRASES]
HER_SIGNATURE_LINE = stop_norm('Reply "stop" to opt out.')


def stop_where(text):
    lines = (text or "").split("\n")
    for line in lines:
        n = stop_norm(line)
        if n in screens.STOP_WORDS:
            return n, True
        if n in ("remove me", "please remove me", "remove me please"):
            return screens.REMOVE_ME, True
    flat = " " + stop_norm(text or "").replace(HER_SIGNATURE_LINE, " ") + " "
    for phrase, form in PHRASE_FORMS:
        if " " + form + " " in flat:
            return phrase, False
    if " remove me from your list " in flat or " remove me from this list " in flat:
        return screens.REMOVE_ME, False
    return None, False


# ---------------------------------------------------------------------------------------
# sensitive.py: the body checks
# ---------------------------------------------------------------------------------------
CODE_WORDING = re.compile(
    r"\bverification code\b|\bsecurity code\b|\bpass ?code\b|\bone ?time (?:code|pass ?code|password|pin)\b"
    r"|\botp\b|\blog ?in code\b|\byour code\b")
ALERT = [re.compile(p) for p in (
    r"\breset your password\b", r"\bpassword reset\b", r"\bnew sign ?in\b", r"\bnew log ?in\b",
    r"\bsign ?in attempt\b", r"\blog ?in attempt\b", r"\bunusual sign ?in\b", r"\bunusual log ?in\b",
    r"\bwas this you\b", r"\bverify its you\b",
)]


DIGIT_RUN = re.compile(r"(?<![\w.,/])\d+(?:[ -]\d+)*(?![\w/]|[.,]\d)")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,4})?\b")
SSN = re.compile(r"(?<![\d-])(\d{3})[- ](\d{2})[- ](\d{4})(?![\d-])")


def words(text):
    t = fold(text).lower()
    for a in sensitive._APOS:
        t = t.replace(a, "")
    t = re.sub(r"[^\w\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def group_windows(text, lo, hi):
    for m in DIGIT_RUN.finditer(text):
        groups = [(g.start() + m.start(), g.group()) for g in re.finditer(r"\d+", m.group())]
        for i in range(len(groups)):
            digits = ""
            for j in range(i, len(groups)):
                digits += groups[j][1]
                if len(digits) > hi:
                    break
                if len(digits) >= lo:
                    yield groups[i][0], digits


def near(text, pos, wording, words_=6):
    before = text[max(0, pos - 160):pos].split()[-words_:]
    after = text[pos:pos + 200].split()[:words_ + 1]
    window = words(" ".join(before + after))
    return bool(wording.search(window))


def has_card(text):
    for start, d in group_windows(text, 13, 19):
        if sensitive._PHONE_WORDS.search(text[max(0, start - 20):start]):
            continue
        if sensitive._card_network(d) and sensitive.luhn_ok(d):
            return True
    return False


def has_routing(text):
    for start, d in group_windows(text, 9, 9):
        if sensitive.routing_ok(d) and near(text, start, sensitive._ROUTING_WORDS):
            return True
    return False


def account_text(text):
    return re.sub(r"account\s*#", "account no ", text, flags=re.I)


def has_account(text):
    t = account_text(text)
    for start, d in group_windows(t, 6, 17):
        if near(t, start, sensitive._ACCOUNT_WORDS):
            return True
    for m in IBAN.finditer(fold(text).upper()):
        if sensitive.iban_ok(m.group()):
            return True
    return False


def has_ssn(text):
    for m in SSN.finditer(text):
        if sensitive.ssn_ok(*m.groups()):
            return True
    for start, d in group_windows(text, 9, 9):
        if sensitive.ssn_ok(d[:3], d[3:5], d[5:]) and near(text, start, sensitive._SSN_WORDS):
            return True
    return False


def has_one_time_code(text):
    for sentence in re.split(r"(?<=[.!?])\s+", fold(text)):
        if not CODE_WORDING.search(words(sentence)):
            continue
        for m in sensitive._NUM_CODE.finditer(sentence):
            v = m.group(1)
            if len(v) == 4 and sensitive._YEAR.match(v):
                continue
            return True
        for m in sensitive._ALNUM_CODE.finditer(sentence):
            v = m.group(1)
            core = v.replace("-", "")
            if len(core) < 5 or sum(c.isdigit() for c in core) < 2 or not re.search(r"[A-Z]", core):
                continue
            if re.fullmatch(r"\d{1,2}(?:AM|PM)", core) or re.fullmatch(r"W-?2|1099[A-Z]*", v):
                continue
            return True
    return False


def has_alert(text):
    w = words(text)
    return any(p.search(w) for p in ALERT)


def every_body_check(texts):
    """What each of the six checks says, in the order _body_check asks them."""
    text = "\n".join(t for t in texts if t)
    flat = fold(text)
    return (has_one_time_code(text), has_card(flat), has_routing(flat), has_account(flat), has_ssn(flat),
            has_alert(text))


def body_check(texts):
    parts = [t for t in texts if t]
    if not parts:
        return None
    text = "\n".join(parts)
    if has_one_time_code(text):
        return "one-time-code"
    flat = fold(text)
    if has_card(flat):
        return "card-number"
    if has_routing(flat):
        return "bank-routing"
    if has_account(flat):
        return "bank-account"
    if has_ssn(flat):
        return "ssn"
    if has_alert(text):
        return "reset-or-login-alert"
    return None


# ---------------------------------------------------------------------------------------
# mail.py: own text, and the counts of what is never opened
# ---------------------------------------------------------------------------------------
def is_closing(line):
    s = line.strip()
    if s in ("--", "-- "):
        return True
    if mail._SENT_FROM.match(s):
        return True
    s = re.sub(r"[\s,.!;:\u2014\u2013-]+$", "", s).strip().lower()
    return s in mail._CLOSINGS


def split_text(text):
    lines = text.split("\n")
    n = len(lines)
    quoted = [False] * n
    for i, line in enumerate(lines):
        start = None
        if mail._FWD.match(line):
            start = i
            if line.strip().startswith("_") and not any(
                    re.match(r"^\s*\*?from:", l, re.I) for l in lines[i + 1:i + 4]):
                start = None
        elif re.match(r"^\s*\*?from:\*?\s", line, re.I) and any(
                re.match(r"^\s*\*?(sent|date):\*?\s", l, re.I) for l in lines[i + 1:i + 5]):
            start = i
        if start is not None:
            for j in range(start, n):
                quoted[j] = True
            break
    for i, line in enumerate(lines):
        if line.lstrip().startswith(">"):
            quoted[i] = True
        elif mail._ATTR_ONE.match(line):
            quoted[i] = True
        elif re.search(r"\bwrote:\s*$", line, re.I) and i > 0 and re.match(r"^\s*on\s", lines[i - 1], re.I):
            quoted[i] = quoted[i - 1] = True
    own, below, quote = [], [], []
    seen_own = False
    closed = False
    for i, line in enumerate(lines):
        if quoted[i]:
            quote.append(line)
            continue
        if not closed and line.strip():
            if is_closing(line) and (seen_own or mail._is_greeting_ok_closing(line)):
                closed = True
            seen_own = True
        (below if closed else own).append(line)
    return "\n".join(own).strip("\n"), "\n".join(below).strip("\n"), "\n".join(quote).strip("\n")


def count_phones(text):
    seen = set()
    for m in mail._PHONE.finditer(text):
        s = m.group(1).strip()
        digits = re.sub(r"\D", "", s)
        if not 7 <= len(digits) <= 15:
            continue
        if mail._DATEISH.match(s):
            continue
        if re.fullmatch(r"\d+", s) and not s.startswith("+") and len(digits) not in (10, 11):
            continue
        seen.add(digits)
    return len(seen)


def count(text, hrefs):
    links = set(u.rstrip(".,;:!?").lower() for u in mail._URL.findall(text))
    for u in hrefs:
        if u.lower().startswith("mailto:"):
            continue
        links.add(u.rstrip(".,;:!?").lower())
    addrs = set(a.lower().rstrip(".") for a in mail._EMAIL.findall(text))
    stripped = mail._URL.sub(" ", mail._EMAIL.sub(" ", text))
    return len(links), count_phones(stripped), len(addrs)
