# NELLY take-down helper

When an item sells on one site, it comes off the other right away.

- Sold on eBay or Shopify: Shopify stock goes to 0, Shopify calls `/api/shopify`, and the Etsy listing is ended.
- Sold on Etsy: Etsy calls `/api/etsy`, Shopify stock is lowered, and Shopify Marketplace Connect ends the eBay listing.
- Every minute `/api/sweep` looks for anything the two calls missed and keeps the Etsy sign-in fresh.

It only takes items down. It never lists, restocks or changes a price. It covers products that have the Shopify
metafield `nelly.etsy_listing_id`. List Perfectly's listings do not have it, so they are not covered.

**It only looks, and changes nothing, until `LIVE` is `yes`.**

## Settings

| Name | What it is |
| --- | --- |
| `SHOPIFY_SHOP` | the store's `.myshopify.com` name |
| `SHOPIFY_CLIENT_ID`, `SHOPIFY_CLIENT_SECRET` | from the store's own app in Shopify's Dev Dashboard |
| `ETSY_SHOP_ID`, `ETSY_KEYSTRING`, `ETSY_SHARED_SECRET` | the Etsy app |
| `ETSY_WEBHOOK_SECRET` | from Etsy's webhook page, for the `order.paid` event |
| `CRON_SECRET` | any long random text; the every-minute check must send it |
| `LIVE` | `yes` to let it take items down |

Shopify app access: `read_products`, `read_inventory`, `write_inventory`. Webhook topic: `inventory_levels/update`.

## Etsy sign-in

Etsy replaces the sign-in key every time it is renewed, so the helper needs its own sign-in. Do not share the one
`etsy_post.py` uses. It is saved in the Shopify app's private data, which only this app can read.

## Tests

`npm test`
