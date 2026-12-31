"use strict";
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const hhmm = (iso) => new Date(iso).toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" });
const ICON = "👀", LINE = "他看了一眼你的电脑屏幕";

async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error || `出错了（${r.status}）`);
  return d;
}

let last = "";
function render(s) {
  $("#enabled").checked = s.enabled;
  $("#label").textContent = s.label;
  const key = JSON.stringify(s.messages);
  if (key === last) return;
  last = key;
  let html = "";
  for (const m of s.messages) {
    const peek = m.attachments.find((a) => a.type === "checkup");
    if (peek) {
      // 查岗那条不画成她的气泡：一行小字 + 小图（点开看大图）
      const img = m.attachments.find((a) => a.type === "image");
      html += `<div class="peek"><span>${ICON} ${LINE} · ${hhmm(m.created_at)}</span>${img ? `<img src="${esc(img.url)}" data-full alt="">` : ""}</div>`;
    } else if (m.role === "note") {
      html += `<div class="note">${esc(m.content)}</div>`;
    } else {
      html += `<div class="msg ${m.role}">${esc(m.content)}</div>`;
    }
  }
  const box = $("#chat");
  box.innerHTML = html || `<div class="empty">说「我在学习」试试</div>`;
  box.scrollTop = box.scrollHeight;
}

async function refresh() { try { render(await api("/api/state")); } catch {} }
async function say(t) { if (t) try { render(await api("/api/send", { text: t })); } catch (err) { alert(err.message); } }

$("#composer").addEventListener("submit", (e) => { e.preventDefault(); const t = $("#text").value.trim(); $("#text").value = ""; say(t); });
$("#examples").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) say(b.textContent); });
$("#enabled").addEventListener("change", async (e) => render(await api("/api/enabled", { on: e.target.checked })));
$("#reset").addEventListener("click", async () => render(await api("/api/reset", {})));
$("#chat").addEventListener("click", (e) => {
  const img = e.target.closest("img[data-full]");
  if (img) { $("#viewer img").src = img.src; $("#viewer").hidden = false; }
});
$("#viewer").addEventListener("click", () => { $("#viewer").hidden = true; });

refresh();
setInterval(refresh, 1500);
