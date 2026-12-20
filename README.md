# ArchTales Listing Studio

[Shop](https://www.etsy.com/shop/ArchTales) · [Brand kit](https://hetpatel0202.github.io/archtales-listing-studio/brand-kit.html) · [Sign-in return page](https://hetpatel0202.github.io/archtales-listing-studio/) · [Offline checks](https://github.com/hetpatel0202/archtales-listing-studio/actions/workflows/offline.yml)

A tool for the ArchTales shop owner to prepare one physical print or gallery wall set at a time. The client can check inputs offline, verify the shop and create an unpublished Etsy draft. The owner adds photos, sizes and production details in Shop Manager and controls publication.

## Start with a read-only check

Use Python 3.10 or later in a private terminal. The client uses the standard library. Download the repository from **Code → Download ZIP**, then extract it and open the directory containing `studio.py`. Keep private files outside the repository.

~~~text
python -m unittest -v
python studio.py --check
~~~

1. Find **archtales-listing-studio** in the [Etsy Developer Portal](https://www.etsy.com/developers/). Enter the keystring and shared secret only at the two hidden prompts in your own terminal. Keep that window open.
2. Open the single-use URL printed by the client in the Chrome profile for ArchTales. Verify the Etsy account and requested access. The check requests `shops_r` only.
3. After Etsy returns to GitHub Pages, copy the sign-in response to the waiting terminal prompt. Clear the clipboard afterwards. If the response expires, restart the check.
4. Check the shop name, numeric shop ID and currency. The client stops if the owner or shop does not match ArchTales.

The exact OAuth redirect URI includes the final slash.

~~~text
https://hetpatel0202.github.io/archtales-listing-studio/
~~~

The client generates a fresh PKCE verifier and state for every sign-in. It checks state before exchanging the code with Etsy. Credentials stay in memory for one run. The public return page clears its query string and does not exchange tokens. Never put secrets, sign-in URLs or copied responses in commits, issues, screenshots, chats or Actions logs.

## Prepare a print draft

Run `python studio.py --template` and copy the blank JSON into a private UTF-8 file called `print.json` outside the repository. Fill it with actual product details. Use the shop currency for the price. Choose the maker and production date that accurately describe the print.

| Field | What to enter |
| --- | --- |
| `who_made` | `i_did`, `collective` or `someone_else` |
| `when_made` | `made_to_order` or `2020_2026` |
| `taxonomy_id` | Numeric ID from Etsy’s seller taxonomy for this product |
| `shipping_profile_id` and `readiness_state_id` | Shipping and processing profile IDs for this shop |
| `shop_section_id` and `return_policy_id` | Optional numeric IDs. Omit unused fields. |
| `tags` | Up to 13 distinct strings of 1 to 20 characters each |

Use the [Etsy API reference](https://developers.etsy.com/documentation/reference/) to identify profile and taxonomy fields. The offline preview checks local formatting. Etsy verifies that IDs exist and apply to the product.

~~~text
python studio.py --preview ../print.json
python studio.py --draft ../print.json
~~~

The second command requests `shops_r` and `listings_w`. Review the price, quantity, shop and details. Only entering `DRAFT ArchTales` sends a single draft request. Any other answer cancels. If the connection drops after submission, check Drafts in Shop Manager before retrying to avoid duplicates. The tool has no publish, delete or automatic retry operation.

## Studio artwork

Open the [brand kit](https://hetpatel0202.github.io/archtales-listing-studio/brand-kit.html) in Chrome. Choose a 2∶1 triptych with three equal vertical panels for the storefront banner. Check the crops and select **Save PNG** for each asset. The browser draws from your local source file. Keep full-resolution master artwork private.

| Asset | Pixels | Use |
| --- | --- | --- |
| Logo | 1000 × 1000 | Arch and stair shop icon |
| Banner | 3200 × 800 | Architectural prints shown as a coordinated set |
| Receipt | 760 × 100 | Order confirmation header |
| Profile | 800 × 800 | Alternate dark icon |
| Insert | 1800 × 1200 | 6 × 4 inch thank-you card at 300 ppi |
| Wordmark | 1800 × 480 | Horizontal lockup |

Every Building Tells a Story.
