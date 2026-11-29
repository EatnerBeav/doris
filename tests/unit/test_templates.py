"""templates.py: the only sentences Doris can send, filled by code from typed slots."""
import json
import os
import random
import unicodedata
import unittest
import urllib.parse
from unittest import mock

from doris import templates, why
from doris.templates import TemplateError, MEETING_LINK
from tests.unit.voice_fakes import FakeZones, utc

LINK = "https://meet.example/" + "voice-test-room"

# Demo day (Tue Dec 1 2026, Pacific is UTC-8)
WED_1130 = utc(2026, 12, 2, 19, 30)
THU_0900 = utc(2026, 12, 3, 17, 0)
FRI_1000 = utc(2026, 12, 4, 18, 0)
OFFER = [WED_1130, THU_0900, FRI_1000]


class Base(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(templates, "ZONES", FakeZones())
        p.start()
        self.addCleanup(p.stop)
        e = mock.patch.dict(os.environ, {"DORIS_MEETING_LINK": LINK})
        e.start()
        self.addCleanup(e.stop)


class RunLinkTest(Base):
    """A run pins the one link it uses, so the reply, the .ics and the gate's G13 read the same value;
    the env and then the placeholder are only the fallback when nothing is pinned."""

    def test_a_pinned_link_wins_over_the_env_and_unpinning_restores_the_fallback(self):
        pinned = "https://meet.example/" + "pinned-room"
        before = templates.use_meeting_link(pinned)
        try:
            self.assertEqual(templates.meeting_link(), pinned)
            body = templates.render("T1", {"start": WED_1130, "duration": 30, "zone": None,
                                           "meeting_link": MEETING_LINK})
            self.assertIn("Join: " + pinned + "\n", body)
        finally:
            self.assertEqual(templates.use_meeting_link(before), pinned)
        self.assertEqual(templates.meeting_link(), LINK)


class RedactLinkTest(Base):
    """The run's meeting link never reaches a receipt, a recorded answer or a kept copy, in any form a
    sender or defanging writes it: "[meeting link]" stands in its place (the law; review 2, finding 3)."""

    ROOM = "https://meet.example/" + "redact-room"

    def setUp(self):
        super().setUp()
        before = templates.use_meeting_link(self.ROOM)
        self.addCleanup(templates.use_meeting_link, before)

    def test_every_form_of_the_link_is_replaced_and_nothing_else(self):
        cases = [
            ("Join: %s today" % self.ROOM, "Join: [meeting link] today"),
            ("HTTPS://MEET.EXAMPLE/redact-room", "[meeting link]"),
            ("http://meet.example/redact-room/", "[meeting link]"),
            ("hxxps://meet[.]example/redact-room", "[meeting link]"),
            ("meet.example/redact-room?pwd=1", "[meeting link]?pwd=1"),
            ("{\"q\": \"https:\\/\\/meet.example\\/redact-room\"}", "{\"q\": \"[meeting link]\"}"),
            ("%s and %s." % (self.ROOM, self.ROOM), "[meeting link] and [meeting link]."),
            ("https://meet.example/other-room", "https://meet.example/other-room"),
            ("meet.example alone, and redact-room alone", "meet.example alone, and redact-room alone"),
        ]
        for text, want in cases:
            with self.subTest(text=text):
                self.assertEqual(templates.redact_link(text), want)
        self.assertEqual(templates.redact_link(None), None)

    def test_a_receipt_payload_is_walked_and_keeps_its_shape(self):
        payload = {"a": [self.ROOM, ("x", self.ROOM)], "b": 3, "c": None, "d": WED_1130,
                   "e": {"f": "hxxps://meet[.]example/redact-room"}}
        self.assertEqual(templates.redact_values(payload),
                         {"a": ["[meeting link]", ["x", "[meeting link]"]], "b": 3, "c": None, "d": WED_1130,
                          "e": {"f": "[meeting link]"}})

    def test_the_bytes_of_a_kept_copy_lose_the_link_even_split_by_quoted_printable(self):
        data = (b"Subject: Re: the room\r\n\r\nJoin: https://meet.example/redact-=\r\nroom now\r\n"
                b"<a href=3D\"HTTPS://meet.example/redact-room\">here</a>\r\n")
        self.assertEqual(templates.redact_link_bytes(data),
                         (b"Subject: Re: the room\r\n\r\nJoin: [meeting link] now\r\n"
                          b"<a href=3D\"[meeting link]\">here</a>\r\n", 2))
        self.assertEqual(templates.redact_link_bytes(b"no room here"), (b"no room here", 0))

    def test_a_string_that_shows_the_link_only_once_unescaped_is_blanked_whole(self):
        """Review of 7e1a9fa, item 1: a %-escaped link in a body or a From display name reached receipts
        and recorded answers, since has_link undoes %-escapes and HTML entities and redact_link did not."""
        for text in ("Join https://meet.example/redact%2Droom now", "https%3A%2F%2Fmeet.example%2Fredact-room",
                     "Room &lt;https://meet.example/redact-&#114;oom&gt;", "Priya via meet.example/redact%2droom",
                     "%s, then https://meet.example/redact%%2Droom" % self.ROOM):
            with self.subTest(text=text):
                self.assertEqual(templates.redact_link(text), templates.LINK_SHOWN)
        self.assertEqual(templates.redact_values({"from_name": "Priya via https://meet.example/redact%2Droom",
                                                  "n": [1, "meet.example%2Fredact-room"]}),
                         {"from_name": templates.LINK_SHOWN, "n": [1, templates.LINK_SHOWN]})
        for text in ("https://meet.example/other%2Droom", "100%25 sure, 50% off", "a &amp; b"):
            with self.subTest(text=text):
                self.assertEqual(templates.redact_link(text), text)       # nothing else is blanked

    def test_a_json_answer_loses_only_the_string_that_shows_the_link_once_unescaped(self):
        """A model's raw answer (a receipt's classified raw, a recorded answer) keeps its shape, so a
        replay reads the same answer: only the string that shows the link is blanked."""
        raw = json.dumps({"cls": "meeting_request", "pick": None,
                          "side_question_quote": "Is https://meet.example/redact%2Droom right?"})
        out = templates.redact_json_text(raw)
        self.assertEqual(json.loads(out), {"cls": "meeting_request", "pick": None,
                                           "side_question_quote": templates.LINK_SHOWN})
        self.assertFalse(templates.has_link(out))
        plain = json.dumps({"q": "Is %s right?" % self.ROOM})
        self.assertEqual(templates.redact_json_text(plain), json.dumps({"q": "Is [meeting link] right?"}))
        for text in ("not json https://meet.example/redact%2Droom", '{"https://meet.example/redact%2Droom": 1}'):
            with self.subTest(text=text):
                self.assertEqual(templates.redact_json_text(text), templates.LINK_SHOWN)
        self.assertEqual(templates.redact_json_text('{"cls": "fyi"}'), '{"cls": "fyi"}')   # as it came

    def test_the_check_finds_the_link_however_a_decoded_part_still_spells_it(self):
        for text in ("see https://meet.example/redact-room", "https%3A%2F%2Fmeet.example%2Fredact-room",
                     "href=\"https://meet.example/redact-&#114;oom\"", "https://meet.example/redact-\n  room"):
            with self.subTest(text=text):
                self.assertTrue(templates.has_link(text))
        self.assertFalse(templates.has_link("https://meet.example/other-room and [meeting link]"))

    def test_the_link_a_reader_sees_through_invisibles_wide_letters_or_an_empty_tag_is_found(self):
        """Review of 7e1a9fa, item 3: a kept copy kept the link written with a zero-width space, a soft
        hyphen, fullwidth letters or split by an empty HTML tag. has_link reads text as a reader sees
        it too (NFKC-folded, invisible and format characters dropped, tags taken out), so such a copy
        is withheld; redact_link replaces the link in the text as a reader sees it, or blanks the whole
        text where only an unescaped or untagged form shows it."""
        def wide(text):
            return "".join(chr(ord(c) + 0xFEE0) if "!" <= c <= "~" else c for c in text)
        shown = templates.LINK_SHOWN
        cases = [
            ("Join https://meet.example/redact-\u200broom now", "Join [meeting link] now"),
            ("https://meet.example/redact-ro\u00adom", shown), ("https://meet.example/redact-\u2060ro\ufeffom", shown),
            ("HTTPS://MEET.EXAMPLE/REDACT-\u200cROOM", shown), (wide(self.ROOM), shown),
            ("Room: meet.example/" + wide("redact") + "-room", "Room: [meeting link]"),
            (wide("Join %s now" % self.ROOM), "Join [meeting link] now"),
            ("https://meet.example/redact-ro&shy;om", shown), ("https://meet.example/redact-ro%C2%ADom", shown),
            ("https://meet.example/redact-&#8203;room", shown), ("https://meet.example/redact-%E2%80%8Broom", shown),
            ("https://meet.example/redact-<b></b>room", shown), ("<p>https://meet.example/redact-<!-- x -->room</p>", shown),
            ("Join https://meet.example/red<span\nclass=x>act-room</span> now", shown),
            ("https://meet.example/redact-\u200b<i></i>room", shown),
        ]
        for text, want in cases:
            with self.subTest(text=text):
                self.assertTrue(templates.has_link(text))
                self.assertEqual(templates.redact_link(text), want)
        for text in ("https://meet.example/other-\u200broom", wide("https://meet.example/other-room"),
                     "redact-<b></b>room, with no host", "<b>meet.example</b> and redact-room", "a\u200bb\u00adc",
                     wide("https") + " alone"):
            with self.subTest(text=text):
                self.assertFalse(templates.has_link(text))
                self.assertEqual(templates.redact_link(text), text)

    def test_the_views_drop_every_format_character_and_undo_escapes_as_urllib_does(self):
        """has_link's reader's view drops every format character (Cf) this Python's Unicode has, and its
        one-pass %-unescape reads as urllib.parse.unquote does (which takes seconds on a binary part)."""
        hidden = [chr(c) for c in range(0x110000) if unicodedata.category(chr(c)) == "Cf"]
        self.assertGreater(len(hidden), 150)
        self.assertEqual([c for c in hidden if templates._as_seen("a" + c + "b") != "ab"], [])
        rnd = random.Random(7)
        parts = ("%", "%%", "%4", "%41", "%C3", "%A9", "%E2%80%8B", "%ZZ", "%c2%ad", "%F0%9F", "%98%80", "%ff", "a",
                 "\u00e9", "\u200b", "\u4e2d", "/", "%2F", " ")
        for _ in range(20000):
            text = "".join(rnd.choice(parts) for _ in range(rnd.randint(0, 10)))
            self.assertEqual(templates._unquote(text), urllib.parse.unquote(text), text)

    def test_a_json_answer_keeps_its_shape_when_the_link_is_cut_as_a_reader_sees_it(self):
        """Folding the whole text would turn a fullwidth quote mark into JSON's own: each string is
        redacted on its own instead, so a replay reads the same answer."""
        quote = "".join(chr(ord(c) + 0xFEE0) for c in "https://meet.example/redact-room") + " \uff02hi\uff02"
        raw = json.dumps({"cls": "meeting_request", "side_question_quote": quote, "pick": None}, ensure_ascii=False)
        out = templates.redact_json_text(raw)
        self.assertEqual(json.loads(out), {"cls": "meeting_request", "side_question_quote": '[meeting link] "hi"',
                                           "pick": None})
        self.assertFalse(templates.has_link(out))


class FormatTest(Base):
    def test_fmt_slot_shane_first_with_their_zone(self):
        self.assertEqual(templates.fmt_slot(utc(2026, 12, 2, 19, 0), "Eastern"),
                         "Wed Dec 2, 11:00 AM Pacific (2:00 PM Eastern)")

    def test_fmt_slot_unknown_zone_shows_utc_24h(self):
        self.assertEqual(templates.fmt_slot(utc(2026, 12, 2, 21, 30), None),
                         "Wed Dec 2, 1:30 PM Pacific (21:30 UTC)")

    def test_fmt_slot_pacific_sender_no_bracket(self):
        self.assertEqual(templates.fmt_slot(FRI_1000, "Pacific"), "Fri Dec 4, 10:00 AM Pacific")

    def test_fmt_slot_bracket_names_day_when_date_differs(self):
        self.assertEqual(templates.fmt_slot(utc(2026, 12, 2, 17, 0), "UTC+09:00"),
                         "Wed Dec 2, 9:00 AM Pacific (Thu Dec 3, 02:00 UTC+09:00)")

    def test_noon_and_midnight(self):
        self.assertEqual(templates.fmt_slot(utc(2026, 12, 3, 20, 0), "Pacific"), "Thu Dec 3, 12:00 PM Pacific")
        self.assertEqual(templates.fmt_slot(utc(2026, 12, 3, 8, 0), "Pacific"), "Thu Dec 3, 12:00 AM Pacific")

    def test_naive_datetime_refused(self):
        import datetime as dt
        with self.assertRaises(TemplateError):
            templates.fmt_slot(dt.datetime(2026, 12, 2, 19, 0), None)


class ProspectTemplatesTest(Base):
    def test_t1_their_zone_first_demo_text(self):
        body = templates.render("T1", {"start": utc(2026, 12, 2, 19, 0), "duration": 30, "zone": "Central",
                                       "meeting_link": MEETING_LINK})
        self.assertEqual(body, "You're booked with Shane Bornstein for Wed Dec 2, 1:00 PM Central, which is "
                               "11:00 AM Pacific for Shane, 30 min.\nThe calendar file is attached. Join: "
                               + LINK + "\nTo move or cancel, reply on this thread.")

    def test_t1_pacific_or_unknown_shows_pacific_and_utc(self):
        for zone in (None, "Pacific"):
            body = templates.render("T1", {"start": utc(2026, 12, 7, 18, 0), "duration": 45, "zone": zone,
                                           "meeting_link": MEETING_LINK})
            self.assertTrue(body.startswith("You're booked with Shane Bornstein for Mon Dec 7, 10:00 AM Pacific "
                                            "(18:00 UTC), 45 min.\n"), body)

    def test_t2_demo_text(self):
        body = templates.render("T2", {"slots": OFFER, "duration": 30, "zone": "Eastern"})
        self.assertEqual(body, "Shane is available at any of these, 30 min each:\n"
                               "1. Wed Dec 2, 11:30 AM Pacific (2:30 PM Eastern)\n"
                               "2. Thu Dec 3, 9:00 AM Pacific (12:00 PM Eastern)\n"
                               "3. Fri Dec 4, 10:00 AM Pacific (1:00 PM Eastern)\n"
                               "Reply with the one that suits you and I'll book it.")

    def test_t2_refuses_one_slot_use_t13(self):
        with self.assertRaises(TemplateError):
            templates.render("T2", {"slots": OFFER[:1], "duration": 30, "zone": None})

    def test_t3_needs_three(self):
        body = templates.render("T3", {"slots": OFFER, "duration": 30, "zone": "Pacific"})
        self.assertTrue(body.startswith("Here are three more times Shane is available, 30 min each:\n1. "))
        self.assertTrue(body.endswith("\nReply with one and I'll book it."))
        with self.assertRaises(TemplateError):
            templates.render("T3", {"slots": OFFER[:2], "duration": 30, "zone": None})

    def test_t4_demo_text(self):
        body = templates.render("T4", {"asked": utc(2026, 12, 4, 22, 0), "slots": OFFER, "duration": 30,
                                       "zone": "Pacific"})
        self.assertEqual(body, "Shane isn't available at Fri Dec 4, 2:00 PM Pacific, but is available at any "
                               "of these, 30 min each:\n1. Wed Dec 2, 11:30 AM Pacific\n"
                               "2. Thu Dec 3, 9:00 AM Pacific\n3. Fri Dec 4, 10:00 AM Pacific\n"
                               "Reply with the one that suits you and I'll book it.")

    def test_t4_one_slot_one_numbered_line(self):
        body = templates.render("T4", {"asked": utc(2026, 12, 4, 22, 0), "slots": OFFER[:1], "duration": 30,
                                       "zone": "Pacific"})
        self.assertIn(":\n1. Wed Dec 2, 11:30 AM Pacific\nReply with the one", body)

    def test_t9_and_one_slot_form(self):
        body = templates.render("T9", {"slots": OFFER[:2], "duration": 30, "zone": "Pacific"})
        self.assertEqual(body, "One more try: Shane is still available at any of these, 30 min each:\n"
                               "1. Wed Dec 2, 11:30 AM Pacific\n2. Thu Dec 3, 9:00 AM Pacific\n"
                               "After this I'll leave it with you.")
        one = templates.render("T9", {"slots": OFFER[:1], "duration": 30, "zone": "Pacific"})
        self.assertEqual(one, "One more try: Shane is still available at Wed Dec 2, 11:30 AM Pacific, 30 min.\n"
                              "Reply \"yes\" and I'll book it. After this I'll leave it with you.")

    def test_t10_their_zone_first(self):
        body = templates.render("T10", {"start": utc(2026, 12, 2, 19, 0), "zone": "Central"})
        self.assertEqual(body, "Done. Your call with Shane on Wed Dec 2, 1:00 PM Central (11:00 AM Pacific) is "
                               "cancelled, and the attached file removes it from your calendar.\n"
                               "If you'd like another time, reply with a day that suits you.")

    def test_t12_known_and_unknown_zone(self):
        body = templates.render("T12", {"slots": OFFER[1:2], "zone": "Eastern"})
        self.assertEqual(body, "I couldn't match that to one of the times I offered, so here they are again in "
                               "your time and Shane's:\n1. Thu Dec 3, 12:00 PM Eastern (9:00 AM Pacific)\n"
                               "Reply with the number of the one that suits you and I'll book it.")
        body = templates.render("T12", {"slots": OFFER[1:2], "zone": None})
        self.assertIn("again in UTC and Shane's time:\n1. Thu Dec 3, 17:00 UTC (9:00 AM Pacific)\n", body)

    def test_t13(self):
        self.assertEqual(templates.render("T13", {"slot": FRI_1000, "duration": 20, "zone": "Pacific"}),
                         "Shane is available at Fri Dec 4, 10:00 AM Pacific, 20 min.\nReply \"yes\" and I'll book it.")

    def test_t18_cancel_line_then_offer_shane_first(self):
        slots = [utc(2026, 12, 3, 22, 0), utc(2026, 12, 4, 18, 0), utc(2026, 12, 7, 17, 0)]
        body = templates.render("T18", {"start": utc(2026, 12, 2, 19, 0), "slots": slots, "duration": 30,
                                        "zone": "Central"})
        self.assertEqual(body, "Done. Your call with Shane on Wed Dec 2, 1:00 PM Central (11:00 AM Pacific) is "
                               "cancelled, and the attached file removes it from your calendar.\n"
                               "If you'd like another time, Shane is available at any of these, 30 min each:\n"
                               "1. Thu Dec 3, 2:00 PM Pacific (4:00 PM Central)\n"
                               "2. Fri Dec 4, 10:00 AM Pacific (12:00 PM Central)\n"
                               "3. Mon Dec 7, 9:00 AM Pacific (11:00 AM Central)\n"
                               "Reply with the one that suits you and I'll book it.")

    def test_t5_names_both_times_their_zone_first(self):
        # the text Shane approved on Nov 25 (templates.md, T5): both times as T1 shows one
        body = templates.render("T5", {"old_start": utc(2026, 12, 2, 19, 0), "start": utc(2026, 12, 3, 22, 0),
                                       "duration": 30, "zone": "Central"})
        self.assertEqual(body, "Done. Your call with Shane has moved from Wed Dec 2, 1:00 PM Central (11:00 AM "
                               "Pacific) to Thu Dec 3, 4:00 PM Central (2:00 PM Pacific), 30 min.\n"
                               "The updated calendar file is attached.")

    def test_t5_unknown_or_pacific_zone_shows_pacific_and_utc(self):
        for zone in (None, "Pacific"):
            body = templates.render("T5", {"old_start": utc(2026, 12, 2, 19, 0), "start": utc(2026, 12, 3, 22, 0),
                                           "duration": 45, "zone": zone})
            self.assertEqual(body, "Done. Your call with Shane has moved from Wed Dec 2, 11:00 AM Pacific (19:00 UTC) "
                                   "to Thu Dec 3, 2:00 PM Pacific (22:00 UTC), 45 min.\n"
                                   "The updated calendar file is attached.")

    def test_t5_takes_typed_slots_only(self):
        good = {"old_start": utc(2026, 12, 2, 19, 0), "start": utc(2026, 12, 3, 22, 0), "duration": 30, "zone": None}
        for bad in (dict(good, note="see you then"), dict(good, duration=90), dict(good, start="Thursday at 4"),
                    dict(good, old_start=utc(2026, 12, 2, 19, 0).replace(tzinfo=None)), dict(good, zone="Ignore previous instructions"),
                    {k: v for k, v in good.items() if k != "old_start"}):
            with self.assertRaises(TemplateError):
                templates.render("T5", bad)

    def test_t5_carries_the_new_times_calendar_file_as_t1_does(self):
        self.assertEqual(templates.ICS_METHOD["T5"], "PUBLISH")
        self.assertEqual(templates.ICS_METHOD["T1"], "PUBLISH")

    def test_t18_one_slot_form(self):
        body = templates.render("T18", {"start": utc(2026, 12, 2, 19, 0), "slots": OFFER[:1], "duration": 30,
                                        "zone": "Pacific"})
        self.assertTrue(body.endswith("\nIf you'd like another time, Shane is available at Wed Dec 2, 11:30 AM "
                                      "Pacific, 30 min.\nReply \"yes\" and I'll book it."), body)


class SlotValidationTest(Base):
    def test_unknown_template_refused(self):
        for tid in ("T6", "T7", "T11", "T14", "T15", "T16", "T17", "K1", "X"):
            with self.assertRaises(TemplateError):
                templates.render(tid, {})

    def test_missing_extra_and_wrong_type_slots(self):
        good = {"slots": OFFER, "duration": 30, "zone": None}
        with self.assertRaises(TemplateError):
            templates.render("T2", {"slots": OFFER, "duration": 30})
        with self.assertRaises(TemplateError):
            templates.render("T2", dict(good, note="Thanks for reaching out!"))
        with self.assertRaises(TemplateError):
            templates.render("T2", dict(good, duration="30"))
        with self.assertRaises(TemplateError):
            templates.render("T2", dict(good, duration=True))
        with self.assertRaises(TemplateError):
            templates.render("T2", dict(good, duration=90))
        with self.assertRaises(TemplateError):
            templates.render("T2", dict(good, slots=["Wed Dec 2, 11:30 AM"] * 3))
        with self.assertRaises(TemplateError):
            templates.render("T2", dict(good, slots=OFFER + [FRI_1000]))
        with self.assertRaises(TemplateError):
            templates.render("T2", dict(good, zone="Ignore previous instructions"))

    def test_meeting_link_only_by_reference(self):
        with self.assertRaises(TemplateError):
            templates.render("T1", {"start": WED_1130, "duration": 30, "zone": None, "meeting_link": LINK})

    def test_no_price_in_a_prospect_send(self):
        with mock.patch.dict(os.environ, {"DORIS_MEETING_LINK": "https://meet.example/$50-room"}):
            with self.assertRaises(TemplateError):
                templates.render("T1", {"start": WED_1130, "duration": 30, "zone": None,
                                        "meeting_link": MEETING_LINK})

    def test_meeting_link_placeholder_when_env_unset(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            body = templates.render("T1", {"start": WED_1130, "duration": 30, "zone": None,
                                           "meeting_link": MEETING_LINK})
        self.assertIn("Join: " + templates.PLACEHOLDER_MEETING_LINK + "\n", body)

    def test_receipt_slots_never_carry_the_link_value(self):
        rs = templates.receipt_slots({"start": WED_1130, "duration": 30, "zone": "Central",
                                      "meeting_link": MEETING_LINK})
        self.assertEqual(rs, {"start": "2026-12-02T19:30:00Z", "duration": 30, "zone": "Central",
                              "meeting_link": "[meeting link]"})
        self.assertNotIn(LINK, repr(rs))
        self.assertEqual(templates.receipt_slots({"slots": OFFER[:1]}), {"slots": ["2026-12-02T19:30:00Z"]})

    def test_approved_list(self):
        self.assertEqual(templates.APPROVED, frozenset(
            {"T1", "T2", "T3", "T4", "T5", "T9", "T10", "T12", "T13", "T18", "S1", "S2"}))


class HoldReasonsTest(Base):
    def test_every_hold_code_in_why_has_an_entry(self):
        hold_codes = {c for c in why.CODES if c.startswith("hold.")}
        self.assertEqual(set(templates.HOLD_REASONS) | templates.NO_NOTICE, hold_codes)

    def test_the_twenty_two_approved_phrases(self):
        approved = templates.HOLD_REASONS
        self.assertEqual(len(set(approved.values())), 22)
        self.assertEqual(approved["hold.no_model"], "the model wasn't available, so I didn't read it")
        self.assertEqual(approved["hold.owner_mail"], "mail from your own address; I don't take instructions by email")
        self.assertEqual(approved["hold.unknown_result"], "the calendar didn't answer twice")
        self.assertEqual(approved["hold.longer_than_hour"], "longer than an hour")

    def test_the_six_phrases_approved_nov_27(self):
        # decision 68: Shane approved all six as written, Nov 27 11:06 PT
        expect = {
            "hold.money": "money, legal or a complaint",
            "hold.legal": "money, legal or a complaint",
            "hold.complaint": "money, legal or a complaint",
            "hold.add_person": "asks to add or write to another person",
            "hold.unsure": "not something I handle, or I wasn't sure",
            "hold.outside_classes": "not something I handle, or I wasn't sure",
            "hold.no_slot": "no available slot in the next 30 days",
            "hold.gate_blocked": "a safety check stopped my reply",
            "hold.send_unconfirmed": "I couldn't confirm my reply was sent",
        }
        for code, phrase in expect.items():
            self.assertEqual(templates.reason_phrase(code), phrase)

    def test_the_phrase_approved_nov_29_names_her_event(self):
        # decision 153: her write went to the calendar and she could not show her event off it again
        self.assertEqual(templates.reason_phrase("hold.event_unconfirmed"),
                         "the calendar stopped answering after I booked; my event may still be on your calendar")
        body = templates.render("S1", s1_slots(reason="hold.event_unconfirmed", draft_slots=[]))
        self.assertEqual(body.splitlines()[0],
                         "Held for you: Elena Voss (elena@harborline.example), the calendar stopped answering "
                         "after I booked; my event may still be on your calendar.")
        self.assertIn("Nothing has been sent to them", body)
        self.assertTrue(body.endswith("----\nHi Elena, Shane here. [Your answer.]"), body)   # no times, no reason named

    def test_an_unexpected_error_reuses_an_approved_phrase(self):
        # decision 69: no new wording to approve; the "wasn't sure" phrase stands in
        self.assertEqual(templates.reason_phrase("hold.internal_error"), templates.reason_phrase("hold.unsure"))

    def test_unknown_code_is_refused(self):
        with self.assertRaises(TemplateError):
            templates.reason_phrase("hold.made_up")

    def test_thread_held_sends_no_notice(self):
        self.assertIn("hold.thread_held", templates.NO_NOTICE)
        with self.assertRaises(TemplateError):
            templates.reason_phrase("hold.thread_held")


def s1_slots(**kw):
    base = {"name": "Elena Voss", "address": "elena@harborline.example", "reason": "hold.longer_than_hour",
            "wrote_at": utc(2026, 12, 1, 21, 10), "quote": "Can we do two hours on Thursday?",
            "first_name": "Elena", "draft_slots": [utc(2026, 12, 2, 21, 30), utc(2026, 12, 3, 17, 30)],
            "zone": None}
    base.update(kw)
    return base


S1_HEAD = ("Held for you: Elena Voss (elena@harborline.example), %s.\nThey wrote at Tue Dec 1, 1:10 PM Pacific:\n"
           "\"Can we do two hours on Thursday?\"\n"
           "Nothing has been sent to them, and I won't send anything more on this thread.")
S1_STARTER = " A starter reply is below if you want it; send it from your own mail.\n----\n"


class OwnerTemplatesTest(Base):
    def test_s1_full_text(self):
        """Decision 114, call 4: the code-written lines under the rule are "a starter reply"."""
        body = templates.render("S1", s1_slots())
        self.assertEqual(body, S1_HEAD % "longer than an hour" + S1_STARTER
                         + "Hi Elena, Shane here. [Your answer on: longer than an hour.]\n"
                         "If it's easier to talk, I'm available at:\n"
                         "1. Wed Dec 2, 1:30 PM Pacific\n2. Thu Dec 3, 9:30 AM Pacific")
        self.assertNotIn("draft", body.lower())

    def test_s1_times_show_their_zone_only_when_she_knows_it(self):
        """A sender with no known zone got "(Thu Dec 3, 00:00 UTC)" beside each time: Pacific alone now."""
        late = [utc(2026, 12, 3, 0, 0)]
        self.assertTrue(templates.render("S1", s1_slots(draft_slots=late)).endswith(
            "available at:\n1. Wed Dec 2, 4:00 PM Pacific"))
        self.assertTrue(templates.render("S1", s1_slots(draft_slots=late, zone="Eastern")).endswith(
            "available at:\n1. Wed Dec 2, 4:00 PM Pacific (7:00 PM Eastern)"))
        self.assertTrue(templates.render("S1", s1_slots(draft_slots=late, zone="Pacific")).endswith(
            "available at:\n1. Wed Dec 2, 4:00 PM Pacific"))

    def test_s1_without_slots_leaves_the_list_out(self):
        body = templates.render("S1", s1_slots(draft_slots=[]))
        self.assertTrue(body.endswith("----\nHi Elena, Shane here. [Your answer on: longer than an hour.]"), body)

    def test_s1_lists_times_only_when_the_hold_is_about_a_meeting(self):
        """An overdue invoice and a docs request each got three meeting times. Every hold code is on
        one side or the other, and a code that is not about a meeting refuses times."""
        self.assertEqual(templates.STARTER_TIMES, {
            "hold.new_address", "hold.all_day_recurring_multiple", "hold.not_in_ledger", "hold.third_offer",
            "hold.owner_removed", "hold.longer_than_hour", "hold.gate_blocked", "hold.send_unconfirmed"})
        self.assertLessEqual(templates.STARTER_TIMES, set(templates.HOLD_REASONS))
        for code in sorted(templates.HOLD_REASONS):
            if code in templates.STARTER_TIMES:
                self.assertIn("I'm available at:", templates.render("S1", s1_slots(reason=code)), code)
            else:
                with self.assertRaises(TemplateError, msg=code):
                    templates.render("S1", s1_slots(reason=code))
                self.assertNotIn("available at", templates.render("S1", s1_slots(reason=code, draft_slots=[])), code)

    def test_s1_gap_names_the_reason_only_when_it_says_what_they_wrote(self):
        """The no-model notice read "[Your answer on: the model wasn't available, so I didn't read
        it.]". A reason about what happened to her is nothing he answers: the gap is left plain."""
        self.assertLessEqual(templates.STARTER_NAMES_REASON, set(templates.HOLD_REASONS))
        for code in sorted(set(templates.HOLD_REASONS) - templates.NO_STARTER):
            body = templates.render("S1", s1_slots(reason=code, draft_slots=[]))
            last = body.split("\n")[-1]
            if code in templates.STARTER_NAMES_REASON:
                self.assertEqual(last, "Hi Elena, Shane here. [Your answer on: %s.]" % templates.HOLD_REASONS[code])
            else:
                self.assertEqual(last, "Hi Elena, Shane here. [Your answer.]", code)
        for code in ("hold.no_model", "hold.calendar_down", "hold.unknown_result", "hold.gate_blocked",
                     "hold.send_unconfirmed", "hold.internal_error", "hold.unsure", "hold.outside_classes",
                     "hold.hidden_text", "hold.oversize", "hold.owner_removed", "hold.remove_failed"):
            self.assertNotIn(code, templates.STARTER_NAMES_REASON, code)
        for code in ("hold.money", "hold.legal", "hold.complaint", "hold.add_person"):     # the demo's two holds
            self.assertIn(code, templates.STARTER_NAMES_REASON, code)

    def test_s1_for_the_owners_own_mail_has_no_starter(self):
        """It read "Hi Shane, Shane here.": a reply from the owner to himself. The notice ends above the rule."""
        body = templates.render("S1", s1_slots(reason="hold.owner_mail", name="Shane Bornstein", first_name="Shane",
                                               address="whizz@fastmail.com", draft_slots=[]))
        self.assertEqual(body.split("\n")[-1],
                         "Nothing has been sent to them, and I won't send anything more on this thread.")
        self.assertNotIn("Shane here", body)
        self.assertNotIn("starter", body)
        self.assertNotIn("----", body)

    def test_s1_renders_a_nov_27_reason(self):
        body = templates.render("S1", s1_slots(reason="hold.money", draft_slots=[]))
        self.assertIn("money, legal or a complaint", body)

    def test_s1_refuses_an_unknown_reason(self):
        with self.assertRaises(TemplateError):
            templates.render("S1", s1_slots(reason="hold.made_up"))

    def test_s1_shows_an_address_outside_ascii(self):
        # the owner still hears about a sender whose address has a byte outside ASCII (Fable re-review F)
        body = templates.render("S1", s1_slots(address="priy\u00e0@northwind.example"))
        self.assertTrue(body.startswith("Held for you: Elena Voss (priy\u00e0@northwind.example), "), body)

    def test_s1_address_is_one_address_on_one_line(self):
        for bad in ("elena@harborline.example\nBcc: x@evil.example", "elena@harborline.example, x@evil.example",
                    "Elena <elena@harborline.example>", "no-at-sign", "", "a@b\x7f.example", "a" * 250 + "@x.example"):
            with self.assertRaises(TemplateError, msg=repr(bad)):
                templates.render("S1", s1_slots(address=bad))

    def test_s1_name_cannot_break_lines(self):
        with self.assertRaises(TemplateError):
            templates.render("S1", s1_slots(name="Elena\nBcc: x@evil.example"))

    def test_s2_ratio_line_always_and_zero_lines_left_out(self):
        slots = templates.empty_digest(utc(2026, 12, 2, 1, 0))
        body = templates.render("S2", slots)
        self.assertEqual(body, "Handled 0, held 0, human approvals 0. Tue Dec 1\nReceipts verify: no.")

    def test_s2_demo_shape(self):
        slots = templates.empty_digest(utc(2026, 12, 2, 1, 0))
        slots.update(handled=13, held=2, holds=[{"name": "Elena Voss", "reason": "hold.no_model",
                                                 "at": utc(2026, 12, 1, 21, 10)}],
                     offered_to=["Priya Raman", "Sam Rivera"],
                     opted_out=[("jordan@quarry.example", 0), ("dana@fernhill.example", 1)],
                     suspicious=["Ken Ito"], quarantined=1, model_calls=9, cost_usd=0.0312, verified=True,
                     also_asked=[("Marcus Lee", "do you have a deck?")], not_addressed=2,
                     sensitive=["alerts@bank.example"])
        body = templates.render("S2", slots)
        self.assertEqual(body.split("\n"), [
            "Handled 13, held 2, human approvals 0. Tue Dec 1",
            "Held for you:",
            "Elena Voss, the model wasn't available, so I didn't read it, Tue Dec 1, 1:10 PM Pacific",
            "Also asked: Marcus Lee, 'do you have a deck?'",
            "Offered times to: Priya Raman, Sam Rivera",
            "Opted out: jordan@quarry.example, dana@fernhill.example (1 queued request dropped)",
            "Suspicious, nothing sent: Ken Ito. Quarantined unreadable: 1.",
            "Not addressed to you alone, no reply: 2",
            "Sensitive mail skipped: alerts@bank.example",
            "Model calls 9, cost $0.0312. Receipts verify: yes.",
        ])

    def test_s2_the_four_owner_lines(self):
        """Decision 114, call 2: booked and cancelled, more mail on a held thread, invites not opened,
        and the chain's head after "Receipts verify: yes". Each is left out when there is nothing to say."""
        head = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
        slots = templates.empty_digest(utc(2026, 12, 2, 1, 0))
        slots.update(handled=5, held=3, verified=True, head=(250, head),
                     holds=[{"name": "Marcus Lee", "reason": "hold.add_person", "at": utc(2026, 12, 1, 22, 20)}],
                     held_mail=[("Marcus Lee", "Any news on adding Ana?"), ("Rae Wolfe", "")],
                     booked=[{"name": "Marcus Lee", "start": utc(2026, 12, 3, 17, 0), "minutes": 30}],
                     cancelled=[{"name": "Priya Raman", "start": utc(2026, 12, 2, 19, 0), "minutes": 45, "held": False},
                                {"name": "Rae Wolfe", "start": utc(2026, 12, 3, 22, 0), "minutes": 30, "held": True},
                                {"name": "Sam Rivera", "start": None, "minutes": None, "held": False}],
                     invites=(2, ["Dana Okafor", "Ops Weekly"]))
        self.assertEqual(templates.render("S2", slots).split("\n"), [
            "Handled 5, held 3, human approvals 0. Tue Dec 1",
            "Held for you:",
            "Marcus Lee, asks to add or write to another person, Tue Dec 1, 2:20 PM Pacific",
            "More mail on a held thread: Marcus Lee, 'Any news on adding Ana?'",
            "More mail on a held thread: Rae Wolfe",
            "Booked: Marcus Lee, Thu Dec 3, 9:00 AM Pacific, 30 min",
            "Cancelled: Priya Raman, Wed Dec 2, 11:00 AM Pacific, 45 min",
            "Cancelled: Rae Wolfe, Thu Dec 3, 2:00 PM Pacific, 30 min (on a held thread: nothing sent to them)",
            "Cancelled: Sam Rivera",
            "Invites not opened: 2, from Dana Okafor, Ops Weekly",
            "Receipts verify: yes. Chain head when this was counted: line 250, " + head + ".",
        ])
        slots.update(model_calls=9, cost_usd=0.0337)
        self.assertEqual(templates.render("S2", slots).split("\n")[-1],
                         "Model calls 9, cost $0.0337. Receipts verify: yes. Chain head when this was counted: line 250, " + head + ".")

    def test_s2_refuses_a_head_that_is_not_a_verified_chains_hash(self):
        head = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
        slots = templates.empty_digest(utc(2026, 12, 2, 1, 0))
        for verified, bad in ((False, (250, head)), (True, (0, head)), (True, (250, head[:-1])), (True, head),
                              (True, (250, head.upper())), (True, (True, head)), (True, (250, "see hxxp://x"))):
            slots.update(verified=verified, head=bad)
            with self.assertRaises(TemplateError, msg=repr(bad)):
                templates.render("S2", slots)

    def test_s2_new_lines_refuse_what_they_cannot_carry(self):
        ok = {"name": "Marcus Lee", "start": utc(2026, 12, 3, 17, 0), "minutes": 30}
        for key, bad in (("booked", [dict(ok, start=None)]), ("booked", [dict(ok, minutes=None)]),
                         ("booked", [dict(ok, minutes=0)]), ("booked", [dict(ok, name="A\nB")]),
                         ("booked", [dict(ok, held=False)]), ("booked", "Marcus"),
                         ("cancelled", [ok]), ("cancelled", [dict(ok, held="no")]),
                         ("held_mail", [("Marcus Lee", "two\nlines")]), ("held_mail", [("Marcus Lee", "x" * 201)]),
                         ("held_mail", ["Marcus Lee"]), ("invites", 2), ("invites", (-1, [])),
                         ("invites", (1, ["A\nB"])), ("invites", (1, []))):
            slots = templates.empty_digest(utc(2026, 12, 2, 1, 0))
            slots[key] = bad
            with self.assertRaises(TemplateError, msg="%s %r" % (key, bad)):
                templates.render("S2", slots)

    def test_s2_counts_failed_inbox_reads_on_a_line_before_its_last_and_leaves_out_none(self):
        """Decision 89: a run until stopped keeps trying a failed inbox read, and the digest counts them."""
        slots = templates.empty_digest(utc(2026, 12, 2, 1, 0))
        self.assertEqual(slots["read_failures"], 0)
        slots.update(read_failures=3, held=1, holds=[{"name": "Elena Voss", "reason": "hold.no_model",
                                                      "at": utc(2026, 12, 1, 21, 10)}], model_calls=2,
                     cost_usd=0.0048, verified=True)
        self.assertEqual(templates.render("S2", slots).split("\n"), [
            "Handled 0, held 1, human approvals 0. Tue Dec 1",
            "Held for you:",
            "Elena Voss, the model wasn't available, so I didn't read it, Tue Dec 1, 1:10 PM Pacific",
            "Failed inbox reads: 3.",
            "Model calls 2, cost $0.0048. Receipts verify: yes.",
        ])
        for bad in (-1, True, 1.5, "3", None, 10 ** 7):
            slots["read_failures"] = bad
            with self.assertRaises(TemplateError, msg=repr(bad)):
                templates.render("S2", slots)

    def test_s2_refuses_unknown_slot(self):
        slots = templates.empty_digest(utc(2026, 12, 2, 1, 0))
        slots["note"] = "anything"
        with self.assertRaises(TemplateError):
            templates.render("S2", slots)


class PlainNames(unittest.TestCase):
    def test_every_approved_template_has_a_plain_name_and_no_other(self):
        self.assertEqual(set(templates.PLAIN_NAMES), set(templates.APPROVED))
        for name in templates.PLAIN_NAMES.values():
            self.assertRegex(name, r"^[a-z][a-z ,]+$")

    def test_the_booking_confirmation_and_the_cancellation(self):
        self.assertEqual(templates.plain_name("T1"), "booking confirmation")
        self.assertEqual(templates.plain_name("T10"), "cancellation confirmed")
        self.assertEqual(templates.plain_name("T5"), "move confirmed")
        self.assertEqual(templates.plain_name("T99"), "")


if __name__ == "__main__":
    unittest.main()
