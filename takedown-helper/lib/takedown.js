/**
 * The rule: an item that sold on one site comes off the other.
 * This code only takes things DOWN. It never lists, restocks or changes a price.
 */
export class Takedown {
  constructor({ shopify, etsy, dryRun = false, log = console.log }) {
    Object.assign(this, { shopify, etsy, dryRun, log });
  }

  /** Sold out on Shopify (a Shopify or eBay sale): end the Etsy copy. */
  async soldOutOnShopify(product) {
    const listingId = product?.etsy?.value;
    if (!listingId || product.totalInventory > 0) return null;
    if (this.dryRun) return this.note("WOULD end Etsy", product, listingId);
    return (await this.etsy.end(listingId)) ? this.note("Ended Etsy", product, listingId) : null;
  }

  /** Sold on Etsy: bring Shopify down to what Etsy has left. Shopify's eBay app then ends eBay. */
  async soldOnEtsy(receipt) {
    if ((receipt.status ?? "").toLowerCase() === "canceled") return [];
    const done = [];
    for (const sale of receipt.transactions ?? []) {
      const product = await this.shopify.productOfEtsyListing(sale.listing_id);
      if (!product || product.totalInventory <= 0) continue;
      const listing = await this.etsy.listing(sale.listing_id);
      const left = listing.state === "active" ? listing.quantity : 0;
      if (left >= product.totalInventory) continue;
      if (this.dryRun) {
        done.push(this.note(`WOULD set Shopify to ${left}`, product, sale.listing_id));
      } else if (await this.shopify.lowerStock(product.id, left)) {
        done.push(this.note(`Set Shopify to ${left}`, product, sale.listing_id));
      }
    }
    return done;
  }

  /** Safety net, every minute: catches any notice that never arrived. One bad item never stops the rest. */
  async sweep(minutes = 15) {
    const done = [];
    const errors = [];
    const tryEach = async (load, handle) => {
      let list = [];
      try {
        list = await load();
      } catch (e) {
        errors.push(e.message);
      }
      for (const one of list) {
        try {
          done.push(...[await handle(one)].flat().filter(Boolean));
        } catch (e) {
          errors.push(e.message);
        }
      }
    };
    await tryEach(() => this.etsy.recentReceipts(minutes), (r) => this.soldOnEtsy(r));
    await tryEach(() => this.shopify.recentlySoldOut(minutes), (p) => this.soldOutOnShopify(p));
    return { done, errors };
  }

  note(what, product, listingId) {
    const line = { what, title: product.title, shopify: product.id, etsy: String(listingId) };
    this.log(JSON.stringify(line));
    return line;
  }
}
