import { Etsy } from "./etsy.js";
import { Shopify } from "./shopify.js";
import { Takedown } from "./takedown.js";

let ready;

export function setup(env = process.env) {
  if (!ready) {
    const shopify = new Shopify({
      shop: env.SHOPIFY_SHOP,
      clientId: env.SHOPIFY_CLIENT_ID,
      clientSecret: env.SHOPIFY_CLIENT_SECRET,
    });
    const etsy = new Etsy({
      shopId: env.ETSY_SHOP_ID,
      keystring: env.ETSY_KEYSTRING,
      sharedSecret: env.ETSY_SHARED_SECRET,
      store: shopify,
    });
    // Looks only, changes nothing, until LIVE is set to "yes".
    ready = { shopify, etsy, takedown: new Takedown({ shopify, etsy, dryRun: env.LIVE !== "yes" }) };
  }
  return ready;
}
