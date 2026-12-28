import { createHmac, timingSafeEqual } from "node:crypto";

function same(a, b) {
  const x = Buffer.from(String(a));
  const y = Buffer.from(String(b));
  return x.length === y.length && timingSafeEqual(x, y);
}

/** Shopify signs the raw body with the app's client secret. */
export function shopifyOk(rawBody, header, secret) {
  if (!header || !secret) return false;
  return same(createHmac("sha256", secret).update(rawBody).digest("base64"), header);
}

/** Etsy signs "<id>.<timestamp>.<raw body>" and rejects are due after 5 minutes. */
export function etsyOk(rawBody, headers, secret, now = Date.now()) {
  const id = headers.get("webhook-id");
  const at = headers.get("webhook-timestamp");
  const signatures = headers.get("webhook-signature");
  if (!id || !at || !signatures || !secret) return false;
  if (!(Math.abs(now / 1000 - Number(at)) <= 300)) return false;
  const key = Buffer.from(secret.replace(/^whsec_/, ""), "base64");
  const want = createHmac("sha256", key).update(`${id}.${at}.${rawBody}`).digest("base64");
  return signatures.split(" ").some((s) => same(s.replace(/^v\d+,/, ""), want));
}

export function bearerOk(header, secret) {
  return Boolean(secret) && same(header ?? "", `Bearer ${secret}`);
}
