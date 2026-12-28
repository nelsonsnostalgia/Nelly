import { setup } from "../lib/setup.js";
import { etsyOk } from "../lib/verify.js";

/** Etsy calls this the moment an order is paid (event order.paid). */
export async function POST(request) {
  const raw = await request.text();
  if (!etsyOk(raw, request.headers, process.env.ETSY_WEBHOOK_SECRET)) {
    return new Response("Not from Etsy", { status: 401 });
  }
  const event = JSON.parse(raw);
  const receiptId = String(event.resource_url ?? "").match(/\/receipts\/(\d+)/)?.[1];
  if (event.event_type !== "order.paid" || !receiptId) return new Response("Nothing to do");
  const { etsy, takedown } = setup();
  await takedown.soldOnEtsy(await etsy.receipt(receiptId));
  return new Response("OK");
}
