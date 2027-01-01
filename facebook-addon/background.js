// Holds one item at a time, only on this computer. Nothing is sent anywhere else.
const HOUR = 36e5;
async function handle(m) {
  const { item, filled = {} } = await chrome.storage.local.get(["item", "filled"]);
  if (m.type === "send") {
    if (!m.item?.id || !m.item.title || !m.item.price) return { ok: false };
    await chrome.storage.local.set({ item: { ...m.item, at: Date.now() } });
    await chrome.tabs.create({ url: "https://www.facebook.com/marketplace/create/item" });
    return { ok: true };
  }
  if (m.type === "get") {
    if (!item) return { item: null };
    if (Date.now() - item.at > HOUR) { await chrome.storage.local.remove("item"); return { item: null }; }
    return { item, before: filled[item.id] || null };
  }
  if (m.type === "filled") {
    await chrome.storage.local.set({ filled: { ...filled, [m.id]: Date.now() } });
    return { ok: true };
  }
  if (m.type === "clear") { await chrome.storage.local.remove("item"); return { ok: true }; }
}
chrome.runtime.onMessage.addListener((m, s, reply) => { handle(m).then(reply, () => reply({ ok: false })); return true; });
