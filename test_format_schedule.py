"""Offline tests: link display text, Discord markup, and the daily posting hour."""
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS

import relay


def utc(*a):
    return datetime(*a, tzinfo=timezone.utc)


class Display(unittest.TestCase):
    def test_tracking_query_hidden_path_kept(self):
        u = "https://x.com/bminixhofer/status/2133583162269933771?a=a4sRIkfh8J3RXPF6W00&s=33"
        self.assertEqual(relay.display_for(u), "x.com/bminixhofer/status/2133583162269933771")

    def test_short_unchanged_and_long_capped(self):
        self.assertEqual(relay.display_for("https://arxiv.org/abs/2612.26601"),
                         "https://arxiv.org/abs/2612.26601")
        self.assertEqual(len(relay.display_for("https://www.a.org/" + "b" * 200)), 60)


class PlainText(unittest.TestCase):
    def msg(self, text):
        return NS(content=text, mentions=[NS(id=1, display_name="Dana", name="d")],
                  role_mentions=[NS(id=2, name="readers")], channel_mentions=[NS(id=3, name="papers")])

    def test_markup(self):
        self.assertEqual(relay.plain_text(self.msg("<@1> <@!1> <@9> <@&2> <#3> <:yay:44>")),
                         "Dana Dana someone readers #papers :yay:")

    def test_message_without_mention_lists(self):
        self.assertEqual(relay.plain_text(NS(content="a < b")), "a < b")

    def test_mastodon_does_not_ping(self):
        sent, orig = [], relay._mastodon_request
        relay._mastodon_request = lambda p, m="GET", body=None, **k: sent.append(body) or {"id": "1"}
        dry, relay.DRY_RUN = relay.DRY_RUN, False
        try:
            m = self.msg("<@1> and @bob https://a.org/@bob/1")
            m.attachments = []
            relay.post_to_mastodon(m, [], "me")
        finally:
            relay._mastodon_request, relay.DRY_RUN = orig, dry
        self.assertEqual(sent[0]["status"], "Dana and @\u200bbob https://a.org/@bob/1\n— me")


class Release(unittest.TestCase):
    def setUp(self):
        self.old = relay.POST_HOUR, relay.POST_TZ
        relay.POST_HOUR, relay.POST_TZ = "9", "America/New_York"

    def tearDown(self):
        relay.POST_HOUR, relay.POST_TZ = self.old

    def test_same_day_next_day_and_summer(self):
        self.assertEqual(relay.release_time(utc(2026, 12, 18, 8, 14)), utc(2026, 12, 18, 14))
        self.assertEqual(relay.release_time(utc(2026, 12, 18, 14, 1)), utc(2026, 12, 19, 14))
        self.assertEqual(relay.release_time(utc(2026, 7, 1, 8)), utc(2026, 7, 1, 13))

    def test_dst_change_overnight(self):    # US clocks go forward 14 March 2027
        self.assertEqual(relay.release_time(utc(2027, 3, 13, 20)), utc(2027, 3, 14, 13))

    def test_off(self):
        relay.POST_HOUR = ""
        self.assertEqual(relay.release_time(utc(2026, 1, 1)), utc(2026, 1, 1))

    def test_held_link_is_not_stuck(self):
        m = NS(id=1, created_at=utc(2026, 12, 18, 15))
        f = lambda now: relay.links_stuck_since([(m, [])], set(), "bluesky", now, timedelta(hours=3))
        self.assertEqual(f(utc(2026, 12, 19, 13)), [])
        self.assertEqual(f(utc(2026, 12, 19, 18)), [m])


if __name__ == "__main__":
    unittest.main()
