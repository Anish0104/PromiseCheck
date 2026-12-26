"use strict";
// Chat text only ever goes in through textContent, so it is never read as HTML.
const $ = (id) => document.getElementById(id);
let state, at = 0, messages = [], label, replacing = null, lastOrder = 0;

function make(tag, props = {}, ...children) {
  const element = Object.assign(document.createElement(tag), props);
  element.append(...children);
  return element;
}

const amountOk = (text) => {
  const plain = text.replaceAll("$", "").replaceAll(",", "").trim();
  return plain === "" || Number(plain) >= 0;
};
const complete = (claim) => claim.action && claim.when && amountOk(claim.amount);
const finished = () => label.no_claims || (label.claims.length > 0 && label.claims.every(complete));

async function save() {
  const place = at;
  // Saves can arrive out of order. The server keeps the one with the highest number.
  lastOrder = Math.max(lastOrder + 1, Date.now());
  $("saved").textContent = "Saving…";
  $("saved").className = "hint";
  let error = "";
  try {
    const reply = await fetch(`/api/chat/${place}`, {
      method: "POST", keepalive: true, headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...label, order: lastOrder }),
    });
    const result = await reply.json();
    if (reply.ok) state.status[place] = result.status;
    else error = result.error;
  } catch { error = "the labeling program is not running"; }
  $("saved").textContent = error ? `NOT SAVED: ${error}` : "Saved";
  $("saved").className = error ? "bad" : "hint";
  showProgress();
  return !error;
}

function showProgress() {
  const done = state.status.filter((s) => s === "final").length;
  $("progress").textContent = `${done} of ${state.status.length} done`;
  const waiting = state.waiting ? `, ${state.waiting} more not ready yet` : "";
  const status = state.status[at] === "final" ? "done" : state.status[at] || "not started";
  $("place").textContent = `Look ${state.look}, chat ${at + 1} (${status})${waiting}`;
  $("none").classList.toggle("on", label.no_claims);
  $("none").setAttribute("aria-pressed", label.no_claims);
  $("back").disabled = at === 0;
}

function showMessages() {
  const rows = messages.map((m) => {
    const text = make("div", { className: "text" });
    // Highlight the quotes without changing the text.
    const on = new Array(m.text.length).fill(false);
    for (const claim of label.claims) {
      const start = claim.n === m.n ? m.text.indexOf(claim.quote) : -1;
      if (start >= 0) on.fill(true, start, start + claim.quote.length);
    }
    for (let i = 0, j; i < m.text.length; i = j) {
      for (j = i; j < m.text.length && on[j] === on[i]; ) j++;
      text.append(on[i] ? make("mark", { textContent: m.text.slice(i, j) }) : m.text.slice(i, j));
    }
    const box = make("div", { className: `message ${m.from}` },
      make("div", { className: "who", textContent: `${m.n} · ${m.from === "bot" ? "Bot" : "Customer"}` }), text);
    if (m.from === "bot") text.dataset.n = m.n;
    return box;
  });
  $("chat").replaceChildren(...rows);
}

function showClaims() {
  $("claims").replaceChildren(...label.claims.map((claim, i) => {
    const need = make("div", { className: "need" });
    const check = () => {
      const missing = [!claim.action && "action", !claim.when && "new or older event",
        !amountOk(claim.amount) && "a number for the amount"].filter(Boolean);
      need.textContent = missing.length ? `Still needed: ${missing.join(", ")}` : "";
    };
    const changed = () => { check(); save(); };
    const field = (name, element, read = () => element.value) => {
      element.addEventListener("input", () => { claim[name] = read(); changed(); });
      return element;
    };
    const action = field("action", make("select", {},
      make("option", { value: "", textContent: "Choose…" }),
      ...state.actions.map((a) => make("option", { value: a, textContent: a }))));
    action.value = claim.action;
    const items = make("textarea", { rows: 2, value: claim.items.join("\n") });
    const when = state.when.map((value) => {
      const radio = make("input", { type: "radio", name: `when${i}`, value, checked: claim.when === value });
      radio.addEventListener("change", () => { claim.when = value; changed(); });
      return make("label", { className: "radio" }, radio, ` ${value}`);
    });
    check();
    return make("div", { className: "claim" },
      make("div", { className: "who", textContent: `Claim ${i + 1}, message ${claim.n}` }),
      make("blockquote", { textContent: claim.quote }),
      make("button", { textContent: replacing === i ? "Now select the new text…" : "Change quote",
        onclick: () => { replacing = replacing === i ? null : i; showClaims(); } }), " ",
      make("button", { textContent: "Remove claim",
        onclick: () => { label.claims.splice(i, 1); replacing = null; show(); save(); } }),
      make("label", {}, "Action", action),
      make("div", {}, ...when),
      make("label", {}, "Order ID", field("order_id", make("input", { value: claim.order_id }))),
      make("label", {}, "Items (one per line)", field("items", items, () => items.value.split("\n"))),
      make("label", {}, "Amount", field("amount", make("input", { value: claim.amount, inputMode: "decimal" }))),
      make("label", {}, "Other values (address, payment method, dates…)",
        field("other", make("input", { value: claim.other }))),
      need);
  }));
}

function show() {
  const top = $("chat").scrollTop;
  showMessages(); showClaims(); showProgress();
  $("chat").scrollTop = top;
}

async function open(place) {
  const reply = await (await fetch(`/api/chat/${place}`)).json();
  at = place;
  messages = reply.messages;
  const old = reply.label;
  label = { claims: old ? old.claims : [], no_claims: old ? old.no_claims : false, done: old?.status === "final" };
  replacing = null;
  $("message").textContent = $("saved").textContent = "";
  show();
  $("chat").scrollTop = $("side").scrollTop = 0;
}

let moving = false;
async function move(step) {
  if (moving) return;
  moving = true;
  try {
    if (step > 0 && finished()) {
      label.done = true;
      if (!(await save())) return;
    }
    const place = at + step;
    if (place >= 0 && place < state.status.length) await open(place);
    else if (step > 0) $("message").textContent = "This is the last chat.";
  } finally { moving = false; }
}

function noClaims() {
  if (label.claims.length) {
    $("message").textContent = "This chat has claims. Remove them first.";
    return;
  }
  label.no_claims = label.done = !label.no_claims;
  $("message").textContent = "";
  showProgress();
  save();
}

document.addEventListener("mouseup", () => setTimeout(() => {
  const selection = getSelection();
  if (selection.isCollapsed || !selection.rangeCount) return;
  const range = selection.getRangeAt(0);
  const from = range.startContainer;
  const box = (from.nodeType === 1 ? from : from.parentElement).closest(".text[data-n]");
  if (!box) return;
  const message = messages.find((m) => m.n === Number(box.dataset.n));
  // Measure positions in the original text. A selection that runs on stops at this message.
  const before = document.createRange();
  before.selectNodeContents(box);
  before.setEnd(range.startContainer, range.startOffset);
  const start = before.toString().length;
  let end = message.text.length;
  if (box.contains(range.endContainer)) {
    before.setEnd(range.endContainer, range.endOffset);
    end = before.toString().length;
  }
  const quote = message.text.slice(start, end).trim();
  if (!quote) return;
  selection.removeAllRanges();
  if (replacing !== null) {
    Object.assign(label.claims[replacing], { quote, n: message.n });
    replacing = null;
  } else {
    label.claims.push({ quote, n: message.n, action: "", order_id: "", items: [], amount: "", other: "", when: "" });
    label.no_claims = false;
  }
  $("message").textContent = "";
  show();
  save();
}));

document.addEventListener("keydown", (event) => {
  if (event.ctrlKey || event.metaKey || event.altKey || event.repeat) return;
  const typing = event.target.matches("textarea, select, input:not([type=radio])");
  if (event.key === "Escape") event.target.blur();
  if (typing) return;
  const radio = event.target.matches("input[type=radio]") && event.key.startsWith("Arrow");
  const key = event.key.toLowerCase();
  if (radio) return;
  if (key === "n" || key === "arrowright") move(1);
  else if (key === "b" || key === "arrowleft") move(-1);
  else if (key === "0") noClaims();
  else return;
  event.preventDefault();
});
$("next").onclick = () => move(1);
$("back").onclick = () => move(-1);
$("none").onclick = noClaims;

(async () => {
  state = await (await fetch("/api/state")).json();
  const next = state.status.findIndex((s) => s !== "final");
  await open(next < 0 ? 0 : next);
})();
