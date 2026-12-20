"""Run with python -m unittest -v. All Etsy responses are local fixtures."""
import base64
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import studio


ITEM = dict(title="Museum study", description="Three prints", price="10.50",
            quantity=1, who_made="i_did", when_made="made_to_order",
            taxonomy_id=1, shipping_profile_id=2, readiness_state_id=3,
            tags=["gallery wall", "art print"])
SHOP = dict(shop_name="ArchTales", shop_id=12, user_id=34, currency_code="USD")


class OwnerTests(unittest.TestCase):
    def setUp(self):
        guard = patch("studio.build_opener", side_effect=AssertionError("Network disabled"))
        guard.start()
        self.addCleanup(guard.stop)

    def test_form(self):
        form = studio.validate(ITEM)
        self.assertEqual(form["tags"], "gallery wall,art print")
        self.assertNotIn("state", form)
        self.assertEqual(form["type"], "physical")
        self.assertEqual(form["should_auto_renew"], "false")

    def test_invalid_input(self):
        for bad in (dict(state="active"), dict(price="0"), dict(quantity=True),
                    dict(tags=["Art", "art"]), dict(tags=["x" * 21]),
                    dict(shipping_profile_id=None), dict(readiness_state_id=-1),
                    dict(title=""), dict(shop_id=55), dict(title="hi&&")):
            with self.subTest(fields=bad), self.assertRaises(studio.Stop):
                studio.validate({**ITEM, **bad})

    def test_wrong_owner(self):
        for shop in (dict(SHOP, shop_name="Other"), dict(SHOP, user_id=45),
                     dict(SHOP, shop_id=0)):
            with self.assertRaises(studio.Stop):
                studio.verify_shop(shop, 34)

    def test_bad_callback(self):
        for reply in (dict(code="demo", state="wrong"), dict(state="test"),
                      dict(code="", state="test"), dict(code="abc", state="test", error="denied")):
            with self.assertRaises(studio.Stop):
                studio.read_reply(json.dumps(reply), "test")

    def test_pkce_and_scopes(self):
        for write in (False, True):
            output = io.StringIO()
            with patch("sys.stdout", output), patch("studio.call") as request, \
                    patch("studio.private", side_effect=["example", "fixture", '{"state":"nonce","code":"abc"}']), \
                    patch("studio.secrets.token_urlsafe", side_effect=["nonce", "v" * 64]):
                request.side_effect = [{"access_token": "34.sample"}, SHOP]
                self.assertEqual(studio.authorize(write)[0], SHOP)
            query = parse_qs(urlsplit(output.getvalue().splitlines()[-1]).query)
            self.assertEqual(query["scope"], ["shops_r listings_w" if write else "shops_r"])
            self.assertEqual(query["redirect_uri"], [studio.CALLBACK])
            self.assertTrue(studio.CALLBACK.endswith("/"))
            form = request.call_args_list[0].kwargs["form"]
            digest = hashlib.sha256(form["code_verifier"].encode()).digest()
            self.assertEqual(query["code_challenge"], [base64.urlsafe_b64encode(digest).decode().rstrip("=")])
            self.assertNotIn("fixture", output.getvalue())
            self.assertNotIn("34.sample", output.getvalue())
            self.assertEqual(request.call_args.args[0], "/application/users/34/shops")

    def test_draft_only(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "example.json"
            source.write_text(json.dumps(ITEM), encoding="utf-8")
            for mode, answer, count in [("--preview", "", 0), ("--draft", "no", 0),
                                        ("--draft", "DRAFT ArchTales", 1)]:
                with patch("sys.argv", ["studio.py", mode, str(source)]), \
                        patch("studio.authorize", return_value=(SHOP, "example", "34.sample")) as auth, \
                        patch("builtins.input", return_value=answer), patch("sys.stdout", io.StringIO()), \
                        patch("studio.call", return_value=dict(state="draft", listing_id=99)) as post:
                    studio.main()
                    self.assertEqual(post.call_count, count)
                    if mode == "--preview":
                        auth.assert_not_called()
                    if count:
                        post.assert_called_once_with("/application/shops/12/listings", "example",
                                                     "34.sample", studio.validate(ITEM))


if __name__ == "__main__":
    unittest.main()
