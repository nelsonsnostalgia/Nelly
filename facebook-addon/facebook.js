// Runs on Facebook. It does nothing until the person taps "Fill it in" on NELLY's box.
// It NEVER taps Next or Publish, never posts, and never reads other people's listings or messages.
(() => {
  const PATH = /^\/marketplace\/create\/item\/?$/;
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const clean = s => String(s || "").replace(/\s+/g, " ").trim();
  const until = async (fn, ms = 4000) => { for (const end = Date.now() + ms; ;) { const v = fn(); if (v) return v; if (Date.now() > end) return null; await wait(150); } };
  const named = (n, name) => { const a = clean(n.getAttribute("aria-label")), t = clean(n.textContent); return a === name || t === name || t.startsWith(name); };
  const el = (tag, text, css) => { const e = document.createElement(tag); if (text != null) e.textContent = text; if (css) e.style.cssText = css; return e; };

  const textBox = name => {
    for (const l of document.querySelectorAll("label")) {
      if (l.getAttribute("role") === "combobox" || !named(l, name)) continue;
      const f = l.querySelector("input:not([type=file]),textarea") || (l.htmlFor && document.getElementById(l.htmlFor));
      if (f) return f;
    }
    return document.querySelector(`input[aria-label="${name}"],textarea[aria-label="${name}"]`);
  };
  async function type(name, value) {
    const f = await until(() => textBox(name));
    if (!f) return false;
    const proto = f.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    f.focus();
    Object.getOwnPropertyDescriptor(proto, "value").set.call(f, value);
    f.dispatchEvent(new Event("input", { bubbles: true }));
    f.dispatchEvent(new Event("change", { bubbles: true }));
    f.blur();
    await wait(300);
    const now = textBox(name)?.value || "";
    return name === "Price" ? now.replace(/\D/g, "") === value : now.replace(/\r/g, "") === value;
  }
  async function pick(name, choice) {
    if (!choice) return false;
    const find = () => [...document.querySelectorAll('[role="combobox"]')].find(n => named(n, name));
    const box = await until(find);
    if (!box) return false;
    box.click();
    const opt = await until(() => [...document.querySelectorAll('[role="listbox"] *,[role="dialog"] *,[role="menu"] *')]
      .find(n => clean(n.textContent) === choice && !n.children.length), 3000);
    if (!opt) { document.activeElement?.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })); return false; }
    (opt.closest('[role="option"],[role="button"],[role="radio"],[role="menuitem"]') || opt).click();
    await wait(400);
    return clean(find()?.textContent).includes(choice);
  }
  async function photos(list) {
    if (!list.length) return false;
    const inp = await until(() => [...document.querySelectorAll('input[type="file"]')].find(f => /image/.test(f.accept) && f.multiple));
    if (!inp) return false;
    const dt = new DataTransfer();
    list.forEach((u, k) => {
      const raw = atob(u.split(",")[1]), b = new Uint8Array(raw.length);
      for (let n = 0; n < raw.length; n++) b[n] = raw.charCodeAt(n);
      dt.items.add(new File([b], `photo-${k + 1}.jpg`, { type: "image/jpeg" }));
    });
    inp.files = dt.files;
    inp.dispatchEvent(new Event("change", { bubbles: true }));
    return true;
  }

  let box = null, busy = false;
  const close = () => { box?.remove(); box = null; };
  function panel(item, before) {
    close();
    box = el("div", null, "position:fixed;right:20px;bottom:20px;z-index:2147483647;width:330px;max-height:80vh;overflow:auto;box-sizing:border-box;padding:16px;border:3px solid #12305c;border-radius:14px;background:#fff;color:#12305c;font:16px/1.4 Arial,sans-serif;box-shadow:0 8px 30px rgba(0,0,0,.35)");
    box.id = "nelly-fb-box";
    const x = el("button", "✕", "float:right;border:0;background:none;color:#12305c;font-size:20px;cursor:pointer"); x.setAttribute("aria-label", "Close"); x.onclick = close;
    box.append(x, el("b", "NELLY Facebook Helper", "display:block;margin-bottom:8px;font-size:18px"));
    box.append(el("div", item.title, "font-weight:bold"), el("div", `$${item.price} · ${item.photos.length} photos`));
    if (item.morePhotos) box.append(el("div", `${item.morePhotos} more photos are not included. This sends the first 10 at most. Add the rest by hand if you want them.`, "margin-top:6px"));
    if (before) box.append(el("div", `⚠ You already filled this one in on ${new Date(before).toLocaleDateString()}. Don't post it twice.`, "margin-top:8px;padding:8px;border-radius:8px;background:#fdeaea;color:#a3201a;font-weight:bold"));
    const done = new Set();
    const go = el("button", "Fill it in", "display:block;width:100%;min-height:48px;margin-top:12px;border:0;border-radius:10px;background:#0f9b96;color:#fff;font:bold 18px Arial,sans-serif;cursor:pointer");
    go.id = "nelly-fb-go";
    const out = el("div", null, "margin-top:10px"); out.id = "nelly-fb-out";
    go.onclick = async () => {
      if (busy) return;
      busy = true; go.disabled = true; go.textContent = "Filling it in…"; out.replaceChildren();
      const steps = [
        ["Photos", () => photos(item.photos)], ["Title", () => type("Title", item.title)], ["Price", () => type("Price", item.price)],
        ["Category", () => pick("Category", item.category)], ["Condition", () => pick("Condition", item.condition)],
        ["Description", () => type("Description", item.description)]
      ];
      for (const [name, run] of steps) {
        let ok = done.has(name); // a second tap only retries what was missed, so photos never go in twice
        if (!ok) try { ok = await run(); } catch (e) { ok = false; }
        if (ok) done.add(name);
        out.append(el("div", ok ? `✓ ${name}` : `✗ ${name}: please do this one by hand`, ok ? "" : "color:#a3201a;font-weight:bold"));
      }
      if (done.size) { out.append(el("div", "Now check everything, most of all the category and condition. Then tap Next and Publish yourself. After that, go back to NELLY and tap “I posted it”.", "margin-top:10px;font-weight:bold")); chrome.runtime.sendMessage({ type: "filled", id: item.id }).catch(() => {}); }
      else out.append(el("div", "Nothing could be filled in. Facebook may have changed its page. Use the Copy buttons in NELLY for now, and tell Diane.", "margin-top:10px;font-weight:bold"));
      busy = false; go.disabled = false; go.textContent = done.size === steps.length ? "✓ Filled in" : "Try the missed ones again"; go.disabled = done.size === steps.length;
    };
    const no = el("button", "Not this one", "display:block;width:100%;min-height:40px;margin-top:8px;border:2px solid #12305c;border-radius:10px;background:#fff;color:#12305c;font:bold 15px Arial,sans-serif;cursor:pointer");
    no.onclick = () => { chrome.runtime.sendMessage({ type: "clear" }).catch(() => {}); close(); };
    box.append(go, out, no);
    document.body.append(box);
  }
  async function start() {
    if (!PATH.test(location.pathname)) return;
    const r = await chrome.runtime.sendMessage({ type: "get" }).catch(() => null);
    if (r?.item) panel(r.item, r.before);
  }
  start();
})();
