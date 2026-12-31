#!/usr/bin/env python3
"""Unit tests for the online translation add-on. No network: urlopen is mocked."""

import io
import json
import unittest
import urllib.error
from unittest import mock

import main as plugin


def fake_response(payload):
    body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    response = mock.MagicMock()
    response.read.return_value = body
    response.__enter__ = mock.Mock(return_value=response)
    response.__exit__ = mock.Mock(return_value=False)
    return response


class TranslateTest(unittest.TestCase):
    def test_google_first(self):
        payload = [[["hola", "hello", None, None, 10]], None, "en"]
        with mock.patch.object(plugin.urllib.request, "urlopen", return_value=fake_response(payload)) as urlopen:
            self.assertEqual(plugin.translate("hello", "en", "es"), "hola")
        url = urlopen.call_args[0][0].full_url
        self.assertTrue(url.startswith("https://translate.googleapis.com/"))
        self.assertEqual(urlopen.call_args[1]["timeout"], plugin.TIMEOUT_SECONDS)

    def test_google_block_page_falls_back_to_mymemory(self):
        responses = [
            fake_response(b"<html><head><title>302 Moved</title></head></html>"),
            fake_response(
                {"responseData": {"translatedText": "hola"}, "responseStatus": "200"}
            ),
        ]
        with mock.patch.object(plugin.urllib.request, "urlopen", side_effect=responses):
            self.assertEqual(plugin.translate("hello", "en", "es"), "hola")

    def test_mymemory_quota_warning_is_not_a_translation(self):
        responses = [
            urllib.error.URLError("down"),
            fake_response(
                {
                    "responseData": {
                        "translatedText": "MYMEMORY WARNING: YOU USED ALL AVAILABLE FREE TRANSLATIONS FOR TODAY."
                    },
                    "responseStatus": "429",
                }
            ),
        ]
        with mock.patch.object(plugin.urllib.request, "urlopen", side_effect=responses):
            with self.assertRaises(RuntimeError):
                plugin.translate("hello", "en", "es")

    def test_all_providers_down(self):
        with mock.patch.object(
            plugin.urllib.request, "urlopen", side_effect=urllib.error.URLError("down")
        ):
            with self.assertRaises(RuntimeError):
                plugin.translate("hello", "en", "es")

    def test_same_language_needs_no_network(self):
        with mock.patch.object(plugin.urllib.request, "urlopen") as urlopen:
            self.assertEqual(plugin.translate("hello", "en", "en-US"), "hello")
        urlopen.assert_not_called()

    def test_provider_codes(self):
        self.assertEqual(plugin.provider_code("zh"), "zh-CN")
        self.assertEqual(plugin.provider_code("pt-BR"), "pt-BR")
        self.assertEqual(plugin.provider_code("BN"), "bn")

    def test_batch_is_one_google_call_and_splits_in_order(self):
        lines = ["Hello", "Where are you from?\nI am from Dhaka.", "Thank you."]
        payload = [[["হ্যালো\n@@@LP@@@\nআপনি কোথা থেকে এসেছেন?\nআমি ঢাকা থেকে এসেছি।\n@@@LP@@@\nধন্যবাদ।", "joined", None, None, 10]], None, "en"]
        with mock.patch.object(
            plugin.urllib.request, "urlopen", return_value=fake_response(payload)
        ) as urlopen:
            self.assertEqual(
                plugin.translate_many_google(lines, "en", "bn"),
                ["হ্যালো", "আপনি কোথা থেকে এসেছেন?\nআমি ঢাকা থেকে এসেছি।", "ধন্যবাদ।"],
            )
        self.assertEqual(urlopen.call_count, 1)
        url = urlopen.call_args[0][0].full_url
        self.assertTrue(url.startswith("https://translate.googleapis.com/"))
        self.assertEqual(urlopen.call_args[1]["timeout"], plugin.BATCH_TIMEOUT_SECONDS)

    def test_batch_mismatch_raises_for_core_fallback(self):
        payload = [[["only one part", "joined", None, None, 10]], None, "en"]
        with mock.patch.object(
            plugin.urllib.request, "urlopen", return_value=fake_response(payload)
        ):
            with self.assertRaises(ValueError):
                plugin.translate_many_google(["Hello", "Good night"], "en", "bn")

    def test_batch_rejects_marker_and_too_many_lines_without_network(self):
        with mock.patch.object(plugin.urllib.request, "urlopen") as urlopen:
            with self.assertRaises(ValueError):
                plugin.translate_many_google(["bad @@@LP@@@ line"], "en", "bn")
            with self.assertRaises(ValueError):
                plugin.translate_many_google(["line"] * 11, "en", "bn")
        urlopen.assert_not_called()


class MainTest(unittest.TestCase):
    def run_main(self, request):
        stdin = io.StringIO(json.dumps(request))
        stdout = io.StringIO()
        with mock.patch.object(plugin.sys, "stdin", stdin), mock.patch.object(
            plugin.sys, "stdout", stdout
        ):
            plugin.main()
        return json.loads(stdout.getvalue())

    def test_setup(self):
        self.assertEqual(self.run_main({"action": "setup"}), {"ok": True})

    def test_translate_reply_shape(self):
        with mock.patch.object(plugin, "translate", return_value="hola"):
            reply = self.run_main(
                {"action": "translate", "text": "hello", "source": "en", "target": "es"}
            )
        self.assertEqual(reply, {"ok": True, "text": "hola"})

    def test_translate_many_reply_shape(self):
        with mock.patch.object(
            plugin, "translate_many_google", return_value=["hola", "buenas noches"]
        ):
            reply = self.run_main(
                {
                    "action": "translateMany",
                    "texts": ["hello", "good night"],
                    "source": "en",
                    "target": "es",
                }
            )
        self.assertEqual(reply, {"ok": True, "texts": ["hola", "buenas noches"]})

    def test_translate_many_failure_reply_is_plain(self):
        with mock.patch.object(
            plugin, "translate_many_google", side_effect=ValueError("boom")
        ):
            reply = self.run_main(
                {
                    "action": "translateMany",
                    "texts": ["hello", "good night"],
                    "source": "en",
                    "target": "es",
                }
            )
        self.assertEqual(reply["error"], "translate")
        self.assertNotIn("boom", reply["message"])

    def test_failure_reply_is_plain(self):
        with mock.patch.object(plugin, "translate", side_effect=RuntimeError("boom")):
            reply = self.run_main(
                {"action": "translate", "text": "hello", "source": "en", "target": "es"}
            )
        self.assertEqual(reply["error"], "translate")
        self.assertNotIn("boom", reply["message"])


if __name__ == "__main__":
    unittest.main()
