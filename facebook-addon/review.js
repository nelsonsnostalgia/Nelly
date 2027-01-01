// Runs on the NELLY review page. Tells the page the helper is here, and passes on the one item the person tapped.
(() => {
  const hello = () => window.postMessage({ type: "nelly-fb-ready" }, "*");
  window.addEventListener("message", async e => {
    if (e.source !== window || !e.data) return;
    if (e.data.type === "nelly-fb-hello") return hello();
    if (e.data.type !== "nelly-fb-send") return;
    const i = e.data.item || {};
    const item = {
      id: String(i.id || ""), title: String(i.title || ""), price: String(i.price || ""),
      description: String(i.description || ""), category: String(i.category || ""), condition: String(i.condition || ""),
      morePhotos: Number(i.morePhotos) || 0,
      photos: (Array.isArray(i.photos) ? i.photos : []).filter(p => /^data:image\/jpeg;base64,/.test(p)).slice(0, 10)
    };
    let ok = false;
    try { ok = !!(await chrome.runtime.sendMessage({ type: "send", item }))?.ok; } catch (x) { /* helper was reloaded: page shows the message */ }
    window.postMessage({ type: "nelly-fb-sent", id: item.id, ok }, "*");
  });
  hello();
})();
