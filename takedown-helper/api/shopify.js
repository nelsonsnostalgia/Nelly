import { setup } from "../lib/setup.js";
import { shopifyOk } from "../lib/verify.js";

/** Shopify calls this the moment stock changes (topic inventory_levels/update). */
export async function POST(request) {
  const raw = await request.text();
  if (!shopifyOk(raw, request.headers.get("x-shopify-hmac-sha256"), process.env.SHOPIFY_CLIENT_SECRET)) {
    return new Response("Not from Shopify", { status: 401 });
  }
  const level = JSON.parse(raw);
  if (request.headers.get("x-shopify-topic") !== "inventory_levels/update" || level.available > 0) {
    return new Response("Nothing to do");
  }
  const { shopify, takedown } = setup();
  const product = await shopify.productOfInventoryItem(
    `gid://shopify/InventoryItem/${level.inventory_item_id}`,
  );
  await takedown.soldOutOnShopify(product);
  return new Response("OK");
}
