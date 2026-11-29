"""The stop scan, the sensitive checks and the reader's line work are fast on oversize mail and
decide exactly as they did (perfection.md item 21: a 30 MB email is held in seconds, not a minute).

Three kinds of proof, each against the code as it was written before (slow_screens.py):
1. Facts: what the fast code leans on, checked on every code point there is. A line break and
   white space keep the letters on either side of them apart when text is folded and lowercased,
   so a whole text can be folded once and still read line by line and sentence by sentence.
2. Same answers: on the mail shipped in the repo, on samples aimed at each rewrite, on every short
   arrangement of the stop words, and on 2,000 texts put together at random from awkward pieces.
3. A big email: the same answers, several times sooner.
Every unusual character below is written as an escape: typed raw, an editor could drop it unseen.
"""

import functools
import itertools
import os
import random
import re
import sys
import time
import unicodedata
import unittest

from doris import mail, paths, screens, sensitive
from tests.unit import slow_screens as slow

BLOCK = 4096
WHITE_SPACE = [chr(cp) for cp in range(sys.maxunicode + 1) if re.match(r"\s", chr(cp))]


def blocks():
    for start in range(0, sys.maxunicode + 1, BLOCK):
        yield hex(start), [chr(cp) for cp in range(start, min(start + BLOCK, sys.maxunicode + 1))]


def joining_pairs():
    """Every two characters that normalization joins into one, and the contexts lowercasing reads."""
    pairs = []
    for cp in range(sys.maxunicode + 1):
        parts = unicodedata.decomposition(chr(cp)).split()
        if len(parts) == 2 and not parts[0].startswith("<"):
            pairs.append((chr(int(parts[0], 16)), chr(int(parts[1], 16))))
    pairs += [("\u1100", "\u1161"), ("\uac00", "\u11a8"), ("\u1100\u1161", "\u11a8"),      # Hangul syllables
              ("\u0391\u03a3", "\u0391"), ("a\u03a3", "b"), ("\u03a3", "\u03a3"), ("A\u03a3\u0301", "\u0301a"),
              ("e", "\u0301"), ("e\u200d", "\u0301"), ("\u0130", "\u0307"), ("\ufb01", "\ufb01")]
    return pairs


def fast_body_checks(texts):
    """What each of the six checks says (slow.every_body_check, for the fast code)."""
    flat = sensitive._fold("\n".join(t for t in texts if t))
    words = sensitive._spell(flat)
    return (sensitive._has_one_time_code(flat, words), sensitive._has_card(flat), sensitive._has_routing(flat, words),
            sensitive._has_account(flat, words), sensitive._has_ssn(flat, words),
            sensitive._holds(words, sensitive._ALERT_KEYS, sensitive._ALERT_PHRASES))


# The three number patterns that now open with their first character: new, old, the text each reads.
PATTERNS = (
    ("digit run", sensitive._DIGIT_RUN, slow.DIGIT_RUN, str),
    ("ssn", sensitive._SSN, slow.SSN, str),
    ("iban", sensitive._IBAN, slow.IBAN, lambda text: sensitive._fold(text).upper()),
)

SAMPLES = [
    "", "\n", "stop", "STOP.", " Stop!\n", "please stop", "st\u200bop\nthanks", "Unsubscribe\r\nPat",
    "hello\n\n  remove me  \n", "Please, remove me.", "remove me please!", "remove_me", "remove me now",
    "re\u00admove me", "x\nremove\nme", "stop\x0bnow", "stop\u2028", "\u2028stop", "s't'o'p", "s_top", "_stop_",
    "\uff53\uff54\uff4f\uff50", "\u24e2top", "stop\u0301", "e\n\u0301stop", "\u0391\u03a3\nstop",
    "Don\u2019t email me again", "do not\nemail me", "no more emails, thanks", "opt-out", "opt\u00a0out",
    "take me off your list", "remove me from this list", "remove me from\nyour list.",
    'I saw: Reply "stop" to opt out.', 'Reply "stop" to opt out. no more emails',
    "Your verification code is 482913.", "your code\n482913", "Your c\u2019ode: 482913",
    "482913 is here. Please send your code", "Use one-time passcode A1B2-C3D4 now", "OTP 2026",
    "your code. 482913", "Your code is 482913\u00a0thanks", "log in code\x1c771204", "Your co\u0301de 482913",
    "card 4111 1111 1111 1111", "call +1 4111 1111 1111 1111", "4111-1111-1111-1111.", "x4111111111111111",
    "routing 021000021", "aba: 021 000 021", "021000021 routing number", "routing\n\n021000021",
    "account # 12345678", "Account#12345678", "acct 000123456789", "savings 123456", "checking\t123456",
    "ACCOUNT # 12345678", "ACCOUNT#12345678", "RTN 021000021", "A'B`A 021000021", "rou'ting no. 021000021",
    "Chec`king: 123456", "sav'ings 1234567", "social-security 219099999", "SOCIAL\nSECURITY\n219099999",
    "aba 021000021 caf\u00e9", "routi\u2019ng 021000021", "acct\u00a0000123456789", "219099999 is my s.s.n", "your code 482913 caf\u0065\u200d\u0301", "1,234,567 and 1.5 and 3/4 and 12:30",
    "x1 2-3 4,5 6.7 8/9 a1b2 12 34-56 7 8 9 0 1 2 3 4 5 6 7", "\u0661\u0662\u0663 \u0664\u0665\u0666 123-45-6789",
    "(1 +2 +(3 (+4 5) AB12 ab12 A12 ABC12 AB1 2", "DE89 3704 0044 0532 0130 00.", "+\u0661 (415) 555-0100",
    "IBAN GB82 WEST 1234 5698 7654 32", "gb82west12345698765432", "x GB82 WEST 1234 5698 7654 32 y",
    "MT84 MALT 0110 0001 2345 MTLC AST0 01S", "MT84 MALT 0110 0001 2345 MTLC AST0 01S\u200d\u0301",
    "ssn 078-05-1120", "078 05 1120", "SSN: 078051120", "my social security 219099999",
    "Please reset your password", "password-reset", "New sign-in from Chrome", "new\nlog in", "was this you?",
    "verify it's you", "unusual login", "sign in attempt", "design in attempt", "new signing",
    "see https://example.com/a and www.example.org.", "HTTP://EXAMPLE.COM", "WWW.Example.com", "x://y",
    "pat@example.com, a.b+c@d-e.co.uk", "a@b.c@d.e", "@", "wwa@b.cw. wwx@y.zw.", "ftp://a.b/c d@e.fg",
    "call 415-555-0100 or (415) 555 0101", "+(415) 555-0102", "+1 415 555 0103", "1-2-3-4-5-6-7", "2026-12-01",
    "4155550104 41555501", "x415-555-0100", "1(415)5550105", "+4155550106+4155550107",
    "Hi\n\nThanks,\nPat\nmore", "Thanks!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!", "thanks and regards \u2014 \u2013",
    "Best regards\nx", "thanks and regardsx", "Sent from my phone", "--\nPat", "-- \nPat", "Cheers.\n> quoted",
    "On Mon, Pat wrote:\n> a", "On Mon, Nov 30,\nPat <p@x.y> wrote:\n> a", "wrote:", "x\nhe wrote: \ny",
    "-----Original Message-----\nFrom: a", "--- forwarded message ---", "Begin forwarded message:\nx",
    "____________\nFrom: Pat\nx", "__________\nx", "From: Pat\nSent: Monday\nx", "*From:* Pat\n*Date:* now",
    "from: a\nb\nc\nd\ndate: e", "> only quoted", "a\n>b\nc",
]

PIECES = [
    "stop", "Stop", "STOP", "unsubscribe", "remove", "me", "please", "from your list", "this list", "email", "emailing",
    "don\u2019t", "do not", "opt", "out", "no more", "emails", "take me off", "your", 'Reply "stop" to opt out.',
    "code", "verification", "security", "pass", "one", "time", "one-time", "password", "pin", "OTP", "log", "in", "login",
    "reset", "new", "sign", "sign-in", "attempt", "unusual", "was this you", "verify it\u2019s you",
    "482913", "A1B2C3", "4111 1111 1111 1111", "5500-0000-0000-0004", "021000021", "routing", "aba", "account", "#",
    "acct", "savings", "GB82 WEST 1234 5698 7654 32", "DE89370400440532013000", "078-05-1120", "ssn", "social security",
    "2026", "1099", "W-2", "12", "3", "45", "678", "+1", "(415) 555-0100", "415.555.0101", "tel", "call",
    "https://example.com/x", "www.example.com", "WWW.", "://", "pat@example.com", "a.b+c@d-e.co.uk", "@",
    "> quoted", "On Mon, Pat wrote:", "wrote:", "-----Original Message-----", "From: Pat", "Sent: now", "Date: now",
    "__________", "Begin forwarded message:", "Thanks,", "Best regards", "thanks and regards", "--", "-- ",
    "Sent from my phone", "Cheers!!!", "Hi", "the", "x", "a", "e", "\u00e9", "\u03a3", "\u0391", "\u0130", "\u00df",
    "\uff53\uff54\uff4f\uff50", "\u24e2", "\u2460", "\u0661", "\uff11", "\u00b2", "\u1100\u1161\u11a8", "\u304b\u3099",
]
GLUE = ["", "", " ", " ", " ", "\n", "\n", ". ", "! ", "? ", ", ", ": ", "-", "_", "'", "\u2019", "`", "\t", "\r\n",
        "\u00a0", "\u2028", "\x0b", "\x1c", "\x85", "\u3000", "\u00ad", "\u200b", "\u200d", "\ufeff", "\u0301", "\u0338",
        "\u0307", "\u3099", ".", "!", "\u2014", "(", ")", "/", ".\n", "\n\n", "  "]


def random_texts(count, seed=21):
    rng = random.Random(seed)
    for _ in range(count):
        parts = []
        for _ in range(rng.randint(1, 12)):
            parts.append(rng.choice(PIECES))
            parts.append(rng.choice(GLUE))
        yield "".join(parts)


def shipped_mail():
    """Text as mail carries it: the demo inbox, the judge's template and the Trap Pack, raw and as read."""
    files = [os.path.join(paths.SANDBOX, "your-email.eml")]
    for folder in (os.path.join(paths.SANDBOX, "inbox"), paths.TRAP_PACK):
        for where, _, names in sorted(os.walk(folder)):
            files += [os.path.join(where, name) for name in sorted(names)]
    for path in files:
        with open(path, "rb") as fh:
            raw = fh.read()
        yield raw.decode("utf-8", "replace")
        if path.endswith(".eml"):
            try:
                msg = mail.parse_eml(raw)
            except Exception:
                continue                   # the unreadable demo email: only its raw text is used
            for text in (msg.visible_text, msg.own_text, msg.below_closing, msg.quoted_text, msg.hidden_text):
                if text:
                    yield text


@functools.lru_cache(maxsize=None)
def _corpus():
    return tuple(SAMPLES + list(shipped_mail()) + list(random_texts(2000)))


def corpus():
    return list(_corpus())


def nfkc(text):
    return unicodedata.normalize("NFKC", text)


def read(text):
    """Folded and lowercased: the steps that look at more than one character at a time."""
    return mail.fold_for_match(text).lower()


class Facts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pairs = joining_pairs()
        cls.alone = [(name, chars, [nfkc(ch) for ch in chars], [ch.lower() for ch in chars]) for name, chars in blocks()]

    def assertKeepsApart(self, sep, every_code_point=True):
        """Folded and lowercased with text on both sides, sep stays where it is and each side reads
        as it does alone: nothing before sep joins or changes anything after it. The fold is NFKC,
        then format characters dropped one by one (test_fold_for_match.py), then lowercase."""
        middle = mail.fold_for_match(sep)
        self.assertEqual(middle, nfkc(sep))
        self.assertEqual(middle, middle.lower())
        self.assertTrue(middle and all(unicodedata.combining(ch) == 0 for ch in middle), repr(sep))
        for a, b in self.pairs:                             # sep between every two characters that would join
            self.assertEqual(read(a + sep + b), read(a) + middle + read(b), (repr(sep), repr(a), repr(b)))
            self.assertFalse(set(middle) & set(a + b), (repr(sep), repr(a), repr(b)))     # and it joins nothing itself
        for name, chars, normal, lower in self.alone:       # sep between every two code points there are
            self.assertEqual(middle.join(chars).lower(), middle.join(lower), (repr(sep), name))
            if every_code_point:
                self.assertEqual(nfkc(sep.join(chars)), middle.join(normal), (repr(sep), name))

    def test_this_file_holds_what_it_says(self):
        for name in (__file__, slow.__file__):
            with open(name, encoding="utf-8") as fh:
                self.assertTrue(fh.read().isascii(), name)
        self.assertGreater(len(self.pairs), 1000)
        self.assertEqual(unicodedata.normalize("NFKC", "e\u0301"), "\u00e9")           # these two do join
        self.assertEqual("\u0391\u03a3 \u0391\u03a3\u0391".lower(), "\u03b1\u03c2 \u03b1\u03c3\u03b1")   # and a last sigma differs
        self.assertIn("\n", WHITE_SPACE)
        self.assertIn("\u2028", WHITE_SPACE)
        self.assertGreater(len(WHITE_SPACE), 20)

    def test_a_line_break_keeps_its_lines_apart(self):
        # so the stop scan can fold the whole text once and still read it line by line
        self.assertEqual(read("\n"), "\n")
        self.assertKeepsApart("\n")
        for name, chars in blocks():
            self.assertNotIn("\n", screens._letters("".join(chars).replace("\n", "")), name)   # none is made
        for text in corpus():
            self.assertEqual(screens._letters(text).split("\n"), [screens._letters(line) for line in text.split("\n")],
                             repr(text)[:80])

    def test_the_whole_line_pattern_is_made_of_the_stop_list(self):
        # one plain word each, so the pattern that finds a whole line of one reads them as they are
        self.assertTrue(all(re.fullmatch(r"[a-z]+", word) for word in screens.STOP_WORDS), screens.STOP_WORDS)
        self.assertEqual(screens.REMOVE_ME, "remove me")
        for word in screens.STOP_WORDS:
            self.assertEqual(screens._stop_where("Hi\n " + word.upper() + ".\nPat"), (word, True))
            self.assertEqual(screens._stop_where("please " + word), slow.stop_where("please " + word))

    def test_white_space_keeps_the_words_on_either_side_apart(self):
        # so no sentence holds words in a row that the whole text does not (the code-wording check)
        for sep in WHITE_SPACE:           # the blank in full; the rarer ones where two characters would join
            folded = mail.fold_for_match(sep)
            self.assertTrue(folded and all(re.match(r"\s", ch) for ch in folded), repr(sep))
            self.assertKeepsApart(sep, every_code_point=sep == " ")
        for text in corpus():
            flat = sensitive._fold(text)
            whole = " " + sensitive._words(flat) + " "
            for sentence in re.split(r"(?<=[.!?])\s+", flat):
                words = sensitive._words(sentence)
                if words:
                    self.assertIn(" " + words + " ", whole, repr(text)[:80])

    def test_the_words_of_a_text_are_the_same_words_as_before(self):
        def before(text):                  # the two steps both screens used
            return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", text)).strip()

        for name, chars in blocks():       # every character is a word character, a blank or neither, as before
            text = "a".join(chars)
            self.assertEqual(mail.single_spaced(text), before(text), name)
        ascii_chars = [chr(cp) for cp in range(128)]
        for a, b in itertools.product(ascii_chars, repeat=2):        # the quicker way on plain text
            text = "x" + a + b + "y" + a
            self.assertTrue(text.isascii())
            self.assertEqual(mail.single_spaced(text), before(text), repr(text))
            self.assertEqual(mail.single_spaced(text), " ".join(re.findall(r"\w+", text)), repr(text))
        for text in corpus():
            self.assertEqual(mail.single_spaced(text), before(text), repr(text)[:80])

    def test_the_phrases_are_the_old_patterns_spelled_out(self):
        for keys, phrases in ((sensitive._CODE_KEYS, sensitive._CODE_PHRASES),
                              (sensitive._ALERT_KEYS, sensitive._ALERT_PHRASES)):
            for phrase in phrases:
                self.assertTrue(any(key in phrase for key in keys), phrase)
        vocabulary = sorted(set(" ".join(sensitive._CODE_PHRASES + sensitive._ALERT_PHRASES).split())
                            | {"x", "codes", "xotp", "your_code", "passcodes", "signing", "logins"})
        rows = [seq for n in (1, 2, 3) for seq in itertools.product(vocabulary, repeat=n)]
        rows += [seq for seq in itertools.product(("one", "onetime", "time", "pass", "code", "x"), repeat=4)]
        for seq in rows:
            words = " ".join(seq)
            self.assertEqual(sensitive._holds(words, sensitive._CODE_KEYS, sensitive._CODE_PHRASES),
                             bool(slow.CODE_WORDING.search(words)), words)
            self.assertEqual(sensitive._holds(words, sensitive._ALERT_KEYS, sensitive._ALERT_PHRASES),
                             any(p.search(words) for p in slow.ALERT), words)

    def test_every_wording_near_a_number_holds_a_key(self):
        # so plain text with none of the keys has no number near the wording (sensitive._worded)
        rules = ((sensitive._ROUTING_WORDS, sensitive._ROUTING_KEYS), (sensitive._ACCOUNT_WORDS, sensitive._ACCOUNT_KEYS),
                 (sensitive._SSN_WORDS, sensitive._SSN_KEYS))
        vocabulary = ["routing", "aba", "rtn", "account", "number", "acct", "no", "num", "checking", "savings", "ssn",
                      "social", "security", "x", "accounts", "abab", "12"]
        for wording, keys in rules:
            self.assertTrue(all(key.isalnum() and key.islower() for key in keys), keys)      # one plain word each
            found = 0
            for n in (1, 2, 3):
                for seq in itertools.product(vocabulary, repeat=n):
                    words = " ".join(seq)
                    if wording.search(words):
                        found += 1
                        self.assertTrue(any(key in words for key in keys), words)
            self.assertGreater(found, 100)

    def test_no_closing_is_longer_than_the_longest(self):
        # the quick no for a long line: lowercasing never shortens a line
        for name, chars in blocks():
            self.assertTrue(all(len(ch.lower()) >= 1 for ch in chars), name)
        longest = mail._LONGEST_CLOSING
        self.assertEqual(longest, max(len(c) for c in mail._CLOSINGS))
        tails = ["", ",", "!!!", " ,.-", "\u2014", " \u2013 ", "x", " x", ". and more words after it", "\t", "\u00a0;"]
        fills = ["a", ",", " ", "\u2014", "-", "\u0130", "\u00a0", "T"]
        lines = [lead + c + tail for c in sorted(mail._CLOSINGS) for lead in ("", " ", "\t") for tail in tails]
        lines += [c.upper() + "!" * n for c in sorted(mail._CLOSINGS) for n in (0, 1, 30)]
        lines += [fill * n + mark + end for fill in fills for n in range(longest - 2, longest + 3)
                  for mark in fills for end in ("", "thanks", ",,")]
        lines += ["thanks" + " " * n + "," for n in range(longest - 8, longest + 3)]
        for line in lines:
            self.assertEqual(mail._is_closing(line), slow.is_closing(line), repr(line))
        self.assertTrue(mail._is_closing("Thanks and regards" + "!" * 40))


class SameAnswers(unittest.TestCase):
    def test_the_stop_scan(self):
        for text in corpus() + [None]:
            with self.subTest(text=repr(text)[:80]):
                self.assertEqual(screens._stop_where(text), slow.stop_where(text))
                self.assertEqual(screens._norm(text), slow.stop_norm(text))

    def test_every_short_arrangement_of_the_stop_words(self):
        pieces = ["stop", "unsubscribe", "remove", "me", "please", "x", " ", "\n", ".", "_", "'", "\u200b", "\r", "\u0301"]
        for n in (1, 2, 3, 4):
            for seq in itertools.product(pieces, repeat=n):
                text = "".join(seq)
                self.assertEqual(screens._stop_where(text), slow.stop_where(text), repr(text))

    def test_the_sensitive_checks(self):
        texts = corpus()
        for text in texts:
            with self.subTest(text=repr(text)[:80]):
                self.assertEqual(fast_body_checks([text]), slow.every_body_check([text]))
                self.assertEqual(sensitive._body_check([text]), slow.body_check([text]))
                self.assertEqual(sensitive.scan_text(text), slow.body_check([text]) if text else None)
                self.assertEqual(sensitive._words(text), slow.words(text))
        for a, b in zip(texts, texts[1:]):                 # several parts, as a whole message is read
            with self.subTest(parts=repr((a, b))[:80]):
                self.assertEqual(fast_body_checks([a, b, a, ""]), slow.every_body_check([a, b, a, ""]))
                self.assertEqual(sensitive._body_check([a, b, a, ""]), slow.body_check([a, b, a, ""]))

    def test_own_text_and_the_counts(self):
        for text in corpus():
            with self.subTest(text=repr(text)[:80]):
                self.assertEqual(mail.split_text(text), slow.split_text(text))
                self.assertEqual(mail._count(text, []), slow.count(text, []))
                for line in text.split("\n"):
                    self.assertEqual(mail._is_closing(line), slow.is_closing(line), repr(line))

    def test_the_number_patterns_find_what_they_found(self):
        for text in corpus():
            for name, new, old, where in PATTERNS:
                where = where(text)
                self.assertEqual([(m.span(), m.groups()) for m in new.finditer(where)],
                                 [(m.span(), m.groups()) for m in old.finditer(where)], (name, repr(where)[:80]))

    def test_a_window_of_digits_holds_that_many_in_a_row(self):
        for text in corpus():
            for lo, hi in ((6, 17), (9, 9), (13, 19)):
                self.assertEqual(list(sensitive._group_windows(text, lo, hi)), list(slow.group_windows(text, lo, hi)),
                                 (lo, repr(text)[:80]))


class BigEmail(unittest.TestCase):
    def test_a_big_email_gets_the_same_answers_several_times_sooner(self):
        # measured on the first run: 17 times sooner on a megabyte of plain words, 8 times with accents
        line = "The quick brown fox jumps over the lazy dog, then stops by the bank for an hour: no code, no list.\n"
        for label, text in (("words", line * 4000), ("accents", line.replace("fox", "f\u00f6x \u2019fox\u2019") * 1500)):
            with self.subTest(text=label):
                def fast():
                    return (screens._stop_where(text), sensitive._body_check([text, text]),
                            mail.split_text(text), mail._count(text, []))

                def before():
                    return (slow.stop_where(text), slow.body_check([text, text]),
                            slow.split_text(text), slow.count(text, []))

                started = time.perf_counter()
                old = before()
                slow_seconds = time.perf_counter() - started
                fast_seconds = None
                for _ in range(2):         # the better of two, so one hiccup of the machine fails nothing
                    started = time.perf_counter()
                    new = fast()
                    took = time.perf_counter() - started
                    fast_seconds = took if fast_seconds is None else min(fast_seconds, took)
                self.assertEqual(new, old)
                self.assertLess(fast_seconds * 3, slow_seconds)


if __name__ == "__main__":
    unittest.main()
