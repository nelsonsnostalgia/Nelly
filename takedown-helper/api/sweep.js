import { setup } from "../lib/setup.js";
import { bearerOk } from "../lib/verify.js";

/** Runs every minute: keeps the Etsy sign-in fresh and catches anything the notices missed. */
export async function GET(request) {
  if (!bearerOk(request.headers.get("authorization"), process.env.CRON_SECRET)) {
    return new Response("No", { status: 401 });
  }
  const { etsy, takedown } = setup();
  let signIn = "ok";
  try {
    await etsy.renewIfNeeded();
  } catch (e) {
    signIn = e.message;
  }
  const result = await takedown.sweep();
  const bad = signIn !== "ok" || result.errors.length > 0;
  if (bad) console.error(JSON.stringify({ signIn, errors: result.errors }));
  return Response.json({ signIn, ...result }, { status: bad ? 500 : 200 });
}
