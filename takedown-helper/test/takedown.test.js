import assert from "node:assert/strict";
import { createHmac } from "node:crypto";
import { test } from "node:test";
import { Etsy } from "../lib/etsy.js";
import { Shopify } from "../lib/shopify.js";
import { Takedown } from "../lib/takedown.js";
import { bearerOk, etsyOk, shopifyOk } from "../lib/verify.js";

const lighter = (stock) => ({ id: "gid://shopify/Product/1", title: "Lighter", totalInventory: stock, etsy: { value: "99" } });
const receipt = { status: "Paid", transactions: [{ listing_id: 99 }] };

function world({ stock = 1, listing = { state: "active", quantity: 1 }, dryRun = false } = {}) {
  const calls = [];
  const shopify = {
    productOfEtsyListing: async (id) => (String(id) === "99" ? lighter(stock) : null),
    recentlySoldOut: async () => (stock <= 0 ? [lighter(stock)] : []),
    lowerStock: async (id, left) => (calls.push(["stock", id, left]), true),
  };
  const etsy = {
    listing: async () => listing,
    end: async (id) => (calls.push(["end", id]), true),
    recentReceipts: async () => [],
  };
  return { calls, shopify, etsy, takedown: new Takedown({ shopify, etsy, dryRun, log: () => {} }) };
}

test("sold on eBay or Shopify: Etsy comes down", async () => {
  const w = world({ stock: 0 });
  await w.takedown.soldOutOnShopify(lighter(0));
  assert.deepEqual(w.calls, [["end", "99"]]);
});

test("still in stock, or not on Etsy: nothing happens", async () => {
  const w = world();
  await w.takedown.soldOutOnShopify(lighter(1));
  await w.takedown.soldOutOnShopify({ ...lighter(0), etsy: null });
  await w.takedown.soldOutOnShopify(null);
  assert.deepEqual(w.calls, []);
});

test("sold on Etsy: Shopify goes to 0", async () => {
  const w = world({ listing: { state: "sold_out", quantity: 0 } });
  await w.takedown.soldOnEtsy(receipt);
  assert.deepEqual(w.calls, [["stock", "gid://shopify/Product/1", 0]]);
});

test("one of several sold on Etsy: Shopify matches what is left", async () => {
  const w = world({ stock: 6, listing: { state: "active", quantity: 5 } });
  await w.takedown.soldOnEtsy(receipt);
  assert.deepEqual(w.calls, [["stock", "gid://shopify/Product/1", 5]]);
});

test("canceled order, List Perfectly listing, or a repeat notice: nothing happens", async () => {
  const w = world({ listing: { state: "sold_out", quantity: 0 } });
  await w.takedown.soldOnEtsy({ ...receipt, status: "Canceled" });
  await w.takedown.soldOnEtsy({ status: "Paid", transactions: [{ listing_id: 5 }] });
  const again = world({ stock: 0, listing: { state: "sold_out", quantity: 0 } });
  await again.takedown.soldOnEtsy(receipt);
  assert.deepEqual([...w.calls, ...again.calls], []);
});

test("look-only mode changes nothing", async () => {
  const w = world({ stock: 0, dryRun: true });
  await w.takedown.sweep();
  const e = world({ dryRun: true, listing: { state: "sold_out", quantity: 0 } });
  await e.takedown.soldOnEtsy(receipt);
  assert.deepEqual([...w.calls, ...e.calls], []);
});

test("sweep: Etsy being down does not stop the Shopify side", async () => {
  const w = world({ stock: 0 });
  w.etsy.recentReceipts = async () => { throw new Error("Etsy is down"); };
  const r = await w.takedown.sweep();
  assert.deepEqual(r.errors, ["Etsy is down"]);
  assert.deepEqual(w.calls, [["end", "99"]]);
});

test("notices with a wrong signature are refused", () => {
  const good = createHmac("sha256", "s").update("{}").digest("base64");
  assert.equal(shopifyOk("{}", good, "s"), true);
  assert.equal(shopifyOk("{ }", good, "s"), false);
  assert.equal(shopifyOk("{}", null, "s"), false);
  const key = Buffer.from("secret").toString("base64");
  const at = 1_800_000_000;
  const sig = createHmac("sha256", "secret").update(`a.${at}.{}`).digest("base64");
  const h = (s) => new Headers({ "webhook-id": "a", "webhook-timestamp": String(at), "webhook-signature": s });
  assert.equal(etsyOk("{}", h(`v1,${sig}`), `whsec_${key}`, at * 1000), true);
  assert.equal(etsyOk("{}", h(sig), `whsec_${key}`, at * 1000), true);
  assert.equal(etsyOk("{}", h("v1,nope"), `whsec_${key}`, at * 1000), false);
  assert.equal(etsyOk("{}", h(sig), `whsec_${key}`, (at + 600) * 1000), false);
  assert.equal(bearerOk("Bearer undefined", undefined), false);
});

test("the Etsy sign-in is renewed early and the new one is saved", async () => {
  let saved = { access: "old", refresh: "r1", ends: Date.now() + 5 * 60_000 };
  const store = { readPrivate: async () => ({ value: saved }), writePrivate: async (_, v) => { saved = v; } };
  const fetch = async (_, o) => {
    assert.equal(o.body.get("refresh_token"), "r1");
    return Response.json({ access_token: "new", refresh_token: "r2", expires_in: 3600 });
  };
  const etsy = new Etsy({ shopId: 1, keystring: "k", sharedSecret: "s", store, fetch });
  await etsy.renewIfNeeded();
  assert.equal(saved.refresh, "r2");
  await etsy.renewIfNeeded(); // plenty of time left: no second renewal
  assert.equal(saved.access, "new");
});

test("stock is only ever lowered", async () => {
  const sent = [];
  const fetch = async (url, o) => {
    if (url.endsWith("access_token")) return Response.json({ access_token: "t", expires_in: 86399 });
    const { query, variables } = JSON.parse(o.body);
    if (query.startsWith("mutation")) {
      sent.push(variables.input.quantities);
      return Response.json({ data: { inventorySetQuantities: { userErrors: [] } } });
    }
    return Response.json({ data: { product: { variants: { nodes: [{ inventoryItem: { id: "i", tracked: true,
      inventoryLevels: { nodes: [{ location: { id: "l" }, quantities: [{ quantity: 1 }] }] } } }] } } } });
  };
  const s = new Shopify({ shop: "x", clientId: "a", clientSecret: "b", fetch });
  assert.equal(await s.lowerStock("p", 3), false);
  assert.equal(await s.lowerStock("p", 0), true);
  assert.deepEqual(sent, [[{ inventoryItemId: "i", locationId: "l", quantity: 0, changeFromQuantity: 1 }]]);
});
