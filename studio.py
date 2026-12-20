"""ArchTales owner client for a single physical print draft. Python 3.10+.

Run locally in a private terminal. No credentials are written to disk.
"""
import argparse
import base64
from decimal import Decimal, InvalidOperation
import getpass
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPRedirectHandler, Request
import warnings

CALLBACK = "https://hetpatel0202.github.io/archtales-listing-studio/"
API = "https://api.etsy.com/v3"
SHOP = "ArchTales"
IDS = ("taxonomy_id", "shipping_profile_id", "readiness_state_id")
OPTIONAL = ("shop_section_id", "return_policy_id")
TEMPLATE = dict(title="", description="", price="", quantity=1, who_made="",
                when_made="", taxonomy_id=None, shipping_profile_id=None,
                readiness_state_id=None, tags=[])


class Stop(Exception):
    """Safe message for the terminal. Never include a server response or secret."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def private(prompt):
    if not sys.stdin.isatty():
        raise Stop("Use an interactive private terminal.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        value = getpass.getpass(prompt).strip()
    if not value:
        raise Stop("Missing input. Nothing sent.")
    return value


def call(path, api_key, token=None, form=None):
    headers = {"x-api-key": api_key, "Accept": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    body = None
    if form is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        body = urlencode(form).encode("ascii")
    req = Request(API + path, data=body, headers=headers)
    try:
        with build_opener(NoRedirect()).open(req, timeout=30) as response:
            data = json.load(response)
    except HTTPError as err:
        raise Stop(f"Etsy returned HTTP {err.code} for {path}. Check access and fields.") from None
    except (URLError, OSError, ValueError):
        raise Stop("Could not verify the Etsy response. Check connectivity.") from None
    if not isinstance(data, dict):
        raise Stop("Unexpected Etsy response.")
    return data


def read_reply(text, state):
    result = json.loads(text)
    if not isinstance(result, dict) or set(result) != {"state", "code"}:
        raise Stop("Copy the complete sign-in response from the callback page.")
    if not isinstance(result["state"], str) or not hmac.compare_digest(
            result["state"].encode(), state.encode()):
        raise Stop("Sign-in state mismatch. Restart sign-in.")
    if not isinstance(result["code"], str) or not result["code"].strip():
        raise Stop("Missing authorization code.")
    return result["code"]


def authorize(write=False):
    key = private("Etsy keystring (hidden): ")
    secret = private("Etsy shared secret (hidden): ")
    if not all(re.fullmatch(r"[A-Za-z0-9_-]+", part) for part in (key, secret)):
        raise Stop("Check your Etsy app details.")
    api_key = key + ":" + secret
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    query = urlencode(dict(response_type="code", client_id=key, redirect_uri=CALLBACK,
                           scope="shops_r listings_w" if write else "shops_r",
                           state=state, code_challenge=challenge, code_challenge_method="S256"))
    print("Open this single-use URL in your own ArchTales Chrome profile. Keep it private.")
    print("https://www.etsy.com/oauth/connect?" + query)
    code = read_reply(private("Paste the callback response here (hidden): "), state)
    tokens = call("/public/oauth/token", api_key, form=dict(
        grant_type="authorization_code", client_id=key, redirect_uri=CALLBACK,
        code=code, code_verifier=verifier))
    token = tokens.get("access_token", "")
    if not isinstance(token, str) or not re.fullmatch(r"[1-9][0-9]*\.[!-~]+", token):
        raise Stop("Invalid access token format.")
    uid = int(token.split(".", 1)[0])
    shop = call(f"/application/users/{uid}/shops", api_key, token)
    verify_shop(shop, uid)
    return shop, api_key, token


def verify_shop(shop, uid):
    if (shop.get("shop_name") != SHOP or shop.get("user_id") != uid
            or type(shop.get("shop_id")) is not int or shop["shop_id"] <= 0):
        raise Stop("The account could not be verified as the owner of ArchTales.")


def validate(item):
    if not isinstance(item, dict) or set(item) - set(TEMPLATE) - set(OPTIONAL):
        raise Stop("Use only the fields in the template and optional section or return IDs.")
    data = dict(item)
    for field in ("title", "description", "who_made", "when_made"):
        if not isinstance(data.get(field), str) or not data[field].strip():
            raise Stop("Fill in " + field)
        data[field] = data[field].strip()
    if data["who_made"] not in ("i_did", "collective", "someone_else"):
        raise Stop("Choose a valid maker.")
    if data["when_made"] not in ("made_to_order", "2020_2026"):
        raise Stop("Choose made_to_order or 2020_2026 for the print.")
    title = data["title"]
    if len(title) > 140 or any(title.count(c) > 1 for c in "%:&+"):
        raise Stop("Check your title length and repeated special characters.")
    for field in ("quantity", *IDS, *OPTIONAL):
        if field in OPTIONAL and field not in data:
            continue
        if type(data.get(field)) is not int or data[field] <= 0:
            raise Stop("Enter a positive whole number for " + field)
    raw = str(data.get("price", ""))
    if not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?", raw) or Decimal(raw) <= 0:
        raise Stop("Use a positive price in the shop currency, with up to two decimals.")
    data["price"] = raw
    tags = data.pop("tags", [])
    if not isinstance(tags, list) or len(tags) > 13 or any(
            not isinstance(tag, str) or not re.fullmatch(r"[\w '™©®-]{1,20}", tag)
            or "_" in tag or tag != tag.strip() for tag in tags):
        raise Stop("Check tags. Use up to 13 tags of 1 to 20 characters each.")
    if len({tag.casefold() for tag in tags}) != len(tags):
        raise Stop("Remove duplicate tags.")
    if tags:
        data["tags"] = ",".join(tags)
    return dict(data, type="physical", is_supply="false", should_auto_renew="false")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--template", action="store_true", help="print blank JSON offline")
    mode.add_argument("--check", action="store_true", help="verify shop with read access")
    mode.add_argument("--preview", type=Path, metavar="FILE", help="validate JSON offline")
    mode.add_argument("--draft", type=Path, metavar="FILE", help="confirm one draft")
    args = parser.parse_args()
    if args.template:
        print(json.dumps(TEMPLATE, indent=2))
        return
    if args.check:
        shop, _, _ = authorize()
        print(SHOP, shop["shop_id"], shop.get("currency_code", ""))
        return
    source = args.draft or args.preview
    form = validate(json.loads(source.read_text(encoding="utf-8-sig"), parse_float=Decimal))
    print(json.dumps(form, ensure_ascii=False, indent=2))
    if args.preview:
        print("Local preview only. Nothing was sent.")
        return
    shop, api_key, token = authorize(write=True)
    sid = shop["shop_id"]
    print(f"{SHOP} ({sid}) | {form['price']} {shop.get('currency_code', '')} | Qty {form['quantity']}")
    if input("Enter DRAFT ArchTales to create one unpublished draft: ") != "DRAFT ArchTales":
        print("Cancelled. No draft created.")
        return
    print("Submitting once. If interrupted, check Shop Manager drafts before retrying.")
    result = call(f"/application/shops/{sid}/listings", api_key, token, form)
    if result.get("state") != "draft" or not result.get("listing_id"):
        raise Stop("Verify the result in Shop Manager before trying again.")
    print("Created draft", result["listing_id"], "| Add images and review it in Shop Manager.")


if __name__ == "__main__":
    try:
        main()
    except Stop as error:
        sys.exit(str(error))
    except (OSError, ValueError, InvalidOperation, EOFError, KeyboardInterrupt, getpass.GetPassWarning):
        sys.exit("Stopped. Check the private terminal, input file and sign-in response.")
