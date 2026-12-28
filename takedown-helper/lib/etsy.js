const API = "https://openapi.etsy.com/v3/application";
const TOKEN_URL = "https://api.etsy.com/v3/public/oauth/token";
const KEY = "etsy_sign_in";

/**
 * Etsy client. Etsy hands out a NEW refresh token on every refresh, so this program needs its own
 * sign-in, separate from the one etsy_post.py uses. Only the minute-by-minute sweep renews it, well
 * before it runs out, so two calls never renew at the same time.
 */
export class Etsy {
  constructor({ shopId, keystring, sharedSecret, store, fetch = globalThis.fetch }) {
    Object.assign(this, { shopId, keystring, sharedSecret, store, fetch });
  }

  async requestToken(form) {
    const res = await this.fetch(TOKEN_URL, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ client_id: this.keystring, ...form }),
    });
    if (!res.ok) throw new Error(`ETSY_SIGN_IN_NEEDED: Etsy answered ${res.status}`);
    const body = await res.json();
    const saved = {
      access: body.access_token,
      refresh: body.refresh_token,
      ends: Date.now() + body.expires_in * 1000,
    };
    await this.store.writePrivate(KEY, saved);
    return saved;
  }

  async renewIfNeeded(minutesLeft = 20) {
    const { value } = await this.store.readPrivate(KEY);
    if (!value) throw new Error("ETSY_SIGN_IN_NEEDED: no Etsy sign-in saved");
    if (value.ends - Date.now() > minutesLeft * 60_000) return value;
    return this.requestToken({ grant_type: "refresh_token", refresh_token: value.refresh });
  }

  async call(method, path, form) {
    const { value } = await this.store.readPrivate(KEY);
    if (!value) throw new Error("ETSY_SIGN_IN_NEEDED: no Etsy sign-in saved");
    const res = await this.fetch(API + path, {
      method,
      headers: {
        "x-api-key": `${this.keystring}:${this.sharedSecret}`,
        Authorization: `Bearer ${value.access}`,
        ...(form ? { "Content-Type": "application/x-www-form-urlencoded" } : {}),
      },
      body: form ? new URLSearchParams(form) : undefined,
    });
    if (!res.ok) throw new Error(`Etsy ${method} ${path}: ${res.status}`);
    return res.json();
  }

  listing(id) {
    return this.call("GET", `/listings/${Number(id)}`);
  }

  /** Takes a listing off sale and looks again to be sure. Returns true if this call took it down. */
  async end(id) {
    if ((await this.listing(id)).state !== "active") return false;
    await this.call("PATCH", `/shops/${this.shopId}/listings/${Number(id)}`, { state: "inactive" });
    if ((await this.listing(id)).state === "active") throw new Error(`Etsy ${id} is still up`);
    return true;
  }

  async receipt(id) {
    return this.call("GET", `/shops/${this.shopId}/receipts/${Number(id)}`);
  }

  async recentReceipts(minutes) {
    const since = Math.floor(Date.now() / 1000) - minutes * 60;
    const body = await this.call("GET", `/shops/${this.shopId}/receipts?min_created=${since}&limit=100`);
    return body.results ?? [];
  }
}
