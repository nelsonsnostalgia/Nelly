const API_VERSION = "2026-04";

const PRODUCT = `id title status totalInventory
  etsy: metafield(namespace: "nelly", key: "etsy_listing_id") { value }`;

/** Shopify client. Gets its own 24-hour token from the app's client id and secret. */
export class Shopify {
  constructor({ shop, clientId, clientSecret, fetch = globalThis.fetch }) {
    Object.assign(this, { shop, clientId, clientSecret, fetch });
    this.token = null;
    this.tokenEnds = 0;
  }

  async accessToken() {
    if (this.token && Date.now() < this.tokenEnds) return this.token;
    const res = await this.fetch(`https://${this.shop}/admin/oauth/access_token`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        grant_type: "client_credentials",
        client_id: this.clientId,
        client_secret: this.clientSecret,
      }),
    });
    if (!res.ok) throw new Error(`Shopify sign-in failed: ${res.status}`);
    const body = await res.json();
    this.token = body.access_token;
    this.tokenEnds = Date.now() + (body.expires_in - 600) * 1000;
    return this.token;
  }

  async graphql(query, variables = {}) {
    const res = await this.fetch(`https://${this.shop}/admin/api/${API_VERSION}/graphql.json`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Shopify-Access-Token": await this.accessToken(),
      },
      body: JSON.stringify({ query, variables }),
    });
    if (!res.ok) throw new Error(`Shopify answered ${res.status}`);
    const body = await res.json();
    if (body.errors) throw new Error(`Shopify: ${JSON.stringify(body.errors).slice(0, 300)}`);
    return body.data;
  }

  async product(id) {
    const data = await this.graphql(`query($id: ID!) { product(id: $id) { ${PRODUCT} } }`, { id });
    return data.product;
  }

  async productOfInventoryItem(id) {
    const data = await this.graphql(
      `query($id: ID!) { inventoryItem(id: $id) { variants(first: 1) { nodes { product { ${PRODUCT} } } } } }`,
      { id },
    );
    return data.inventoryItem?.variants.nodes[0]?.product ?? null;
  }

  async productOfEtsyListing(listingId) {
    const data = await this.graphql(
      `query($q: String!) { products(first: 2, query: $q) { nodes { ${PRODUCT} } } }`,
      { q: `metafields.nelly.etsy_listing_id:"${Number(listingId)}"` },
    );
    // Check the value again: a search that is ignored would return other products.
    return data.products.nodes.find((p) => p.etsy?.value === String(listingId)) ?? null;
  }

  async recentlySoldOut(minutes) {
    const since = new Date(Date.now() - minutes * 60_000).toISOString();
    const data = await this.graphql(
      `query($q: String!) { products(first: 100, sortKey: UPDATED_AT, reverse: true, query: $q) { nodes { ${PRODUCT} } } }`,
      { q: `inventory_total:<=0 AND updated_at:>'${since}'` },
    );
    return data.products.nodes;
  }

  /** Lowers stock to `left`. Never raises it. Returns true if a change was made. */
  async lowerStock(productId, left) {
    const data = await this.graphql(
      `query($id: ID!) { product(id: $id) { variants(first: 2) { nodes { inventoryItem {
        id tracked inventoryLevels(first: 5) { nodes { location { id }
          quantities(names: ["available"]) { quantity } } } } } } } }`,
      { id: productId },
    );
    const variants = data.product?.variants.nodes ?? [];
    if (variants.length !== 1) throw new Error(`${productId} does not have exactly 1 variant`);
    const item = variants[0].inventoryItem;
    if (!item.tracked) throw new Error(`${productId} does not track stock`);
    const levels = item.inventoryLevels.nodes.filter((l) => l.quantities[0].quantity > 0);
    if (!levels.length) return false;
    if (levels.length > 1 && left > 0) throw new Error(`${productId} has stock in 2 places`);
    const quantities = levels
      .filter((l) => l.quantities[0].quantity > left)
      .map((l) => ({
        inventoryItemId: item.id,
        locationId: l.location.id,
        quantity: left,
        changeFromQuantity: l.quantities[0].quantity,
      }));
    if (!quantities.length) return false;
    const done = await this.graphql(
      `mutation($input: InventorySetQuantitiesInput!, $key: String!) {
        inventorySetQuantities(input: $input) @idempotent(key: $key) { userErrors { code message } } }`,
      { input: { name: "available", reason: "correction", quantities }, key: crypto.randomUUID() },
    );
    const errors = done.inventorySetQuantities.userErrors;
    if (errors.length) throw new Error(`Stock not changed: ${JSON.stringify(errors)}`);
    return true;
  }

  // The Etsy sign-in is kept in this app's own private data in Shopify. Only this app can read it.
  async readPrivate(key) {
    const data = await this.graphql(
      `query($key: String!) { currentAppInstallation { id metafield(namespace: "private", key: $key) { value } } }`,
      { key },
    );
    const app = data.currentAppInstallation;
    return { ownerId: app.id, value: app.metafield ? JSON.parse(app.metafield.value) : null };
  }

  async writePrivate(key, value) {
    const { ownerId } = await this.readPrivate(key);
    const data = await this.graphql(
      `mutation($m: [MetafieldsSetInput!]!) { metafieldsSet(metafields: $m) { userErrors { message } } }`,
      { m: [{ ownerId, namespace: "private", key, type: "json", value: JSON.stringify(value) }] },
    );
    const errors = data.metafieldsSet.userErrors;
    if (errors.length) throw new Error(`Could not save ${key}: ${JSON.stringify(errors)}`);
  }
}
