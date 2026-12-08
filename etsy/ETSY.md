# NELLY Etsy posting (turned on Dec 8 2026, Diane: "Turn it on for approved items")

Shop: NewToNostalgia (id 63846517). Script: `python3 -I /mnt/project-files/nelly/etsy/etsy_post.py <command>`
(run from /tmp, not from this folder). Sign-in is saved in /mnt/project-files/nelly/secrets/etsy-token.json
and renewed by the script. Never print, copy or commit that file.

If any command says **NEEDS_SIGN_IN**: stop Etsy work, and tell Diane in plain words that Etsy needs her to sign
in again (steps: run `login-url`, open the link in her Chrome, sign in, Grant access, paste back the
"localhost/nelly-etsy?code=..." address; then `login-code '<address>'`). Everything else in the run still goes on.

## Each run (hourly scheduled task "NELLY Etsy posting + sold check")

### 1. Sold check FIRST (no double sales, Diane's #1 rule)
a. `sold 12` = Etsy sales in the last 12 hours (covers the night gap; skip rows already marked etsyStatus "sold"). For each sale whose listing_id matches a review row's `etsyListingId`:
   set Shopify inventory for that product to 0 (inventorySetQuantities, reason "correction"; Marketplace Connect
   then ends the eBay listing), set row `etsySoldAt` and `etsyStatus: "sold"`, and say it in the reply.
b. For every review row with `etsyListingId` and `etsyStatus` "live": read the Shopify product
   (status, totalInventory). If the product is not ACTIVE or inventory is 0 (sold on Shopify or eBay), run
   `end <etsyListingId>`. Only `confirmed_off_sale: true` counts. Then set `etsyStatus: "ended"`, `etsyEndedAt`.
   If it fails, retry next run; after 1 hour still live, tell Eric/Diane to end it by hand on Etsy.
   (Rows where a sale shows the item was sold on Etsy itself: skip, step a handled it.)

### 2. Post newly approved items
Pick review rows (NELLY Review page, slug 261bfaf6-7f03-46a9-b2f9-f4f065655701, collection "items") where ALL are true:
- status "approved", not deleted, `shopifyId` set (NELLY already posted it to Shopify; Etsy follows Shopify)
- no `etsyListingId`, and `etsyStatus` is not "skip"
- `doNotPost` not true, not a Michigan-bin item, not a List Perfectly quick item that LP already crosslisted
  (inLP true AND it is live in LP: LP puts it on Etsy itself)

For each one:
1. Read the Shopify product: title, descriptionHtml, price, totalInventory (must be > 0 and ACTIVE),
   variant SKU (has the box letter), media image URLs IN ORDER (measuring photos were already left out; size
   card is last), metafields nelly.year, nelly.box_length/width/height, and variant weight (= packed weight).
2. VINTAGE RULE (Etsy's own rule): Etsy only allows vintage (20+ years old, made 2006 or earlier), handmade
   or craft supplies. If nelly.year is after 2006, or missing and the item is clearly new/modern, do NOT post:
   set `etsyStatus: "skip"`, `etsyNote: "Not vintage (Etsy allows 20+ years only)"`. If the year is missing but
   the item is clearly vintage, use a decade guess and say so in etsyNote.
3. DUPLICATE CHECK: `find <3-5 main title words>` and also search by the bin. If the same item is already
   active on Etsy (e.g. from List Perfectly), do not post: set `etsyStatus: "skip"`, `etsyNote: "Already on Etsy"`,
   `etsyUrl` to it.
4. Category: `taxonomy <words>` and pick the best LEAF category id yourself (look at the path).
5. Banned words: never amber, ivory, faux (script also swaps and blocks them).
6. Write /tmp/etsy-item.json and run `post /tmp/etsy-item.json`:
   {"title", "descriptionHtml", "price": <Shopify price; script adds $1.25 handling>, "qty", "sku": <Shopify SKU>,
    "images": [...], "year", "taxonomy_id", "packed_oz": <variant weight in oz>, "box_in": [L, W, H],
    "tags": [up to 13 short search words]}
   Shipping profile: General Shipping 295869565620 (default in script). Ready to ship in 1-2 days.
7. Save on the row: `etsyListingId`, `etsyUrl`, `etsyStatus: "live"`, `etsyPrice`, `etsyLiveAt`, and add
   "etsy" to `sites`. If photos failed (`errors`), say so; if it stayed a draft, set `etsyStatus: "draft"`.
8. Etsy charges $0.20 per listing; that is expected.

Limit: up to 25 new Etsy posts per run.

### 3. Reply
End quietly if nothing was posted, ended or sold. Otherwise one short plain line: how many posted to Etsy
(with links), how many skipped and why, anything taken down or sold.
