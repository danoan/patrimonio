// Tab / segment toggles. Panels may live outside the [data-tab-group]
// element (e.g. inside an htmx-swapped container), so panel visibility is
// applied document-wide and re-run after every swap to survive refreshes.
// A tab may contain another group: each one only acts on the panels it names.
function applyActiveTab() {
  document.querySelectorAll("[data-tab-group]").forEach((group) => {
    const names = [...group.querySelectorAll("[data-tab]")].map((b) => b.dataset.tab);
    const active = group.querySelector("[data-tab].active")?.dataset.tab;
    document.querySelectorAll("[data-panel]").forEach((p) => {
      if (names.includes(p.dataset.panel)) p.hidden = p.dataset.panel !== active;
    });
  });
}

function selectTab(group, btn) {
  group.querySelectorAll("[data-tab]").forEach((b) => b.classList.remove("active"));
  btn.classList.add("active");
  applyActiveTab();
  // For panels that are loaded again when opened, with hx-trigger="shown".
  document.querySelectorAll(`[data-panel="${btn.dataset.tab}"]`).forEach((p) => {
    p.dispatchEvent(new Event("shown"));
  });
}

document.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-tab]");
  if (!btn) return;
  const group = btn.closest("[data-tab-group]");
  if (!group) return;
  selectTab(group, btn);
  if ("tabHash" in group.dataset) history.replaceState(null, "", `#${btn.dataset.tab}`);
});

// With data-tab-hash, the tab is part of the address (/settings#split): it can be
// linked to, and survives a reload.
const hashGroup = document.querySelector("[data-tab-group][data-tab-hash]");
const hashTab = [...(hashGroup?.querySelectorAll("[data-tab]") ?? [])].find(
  (b) => `#${b.dataset.tab}` === location.hash,
);
if (hashTab) selectTab(hashGroup, hashTab);

document.body.addEventListener("htmx:afterSwap", applyActiveTab);

// What is typed as an amount, in cents, or null if it is not an amount. It is read as the server
// does (patrimonio_core/money.py), half a cent rounded up. Whole cents: floating point numbers
// would lose some.
function centsOf(typed) {
  let text = typed.trim();
  const grouped = /^-?\d{1,3}(?:([\s.,])\d{3})(?:\1\d{3})*([.,]\d*)?$/.exec(text);
  if (grouped) {
    const [, sep, decimals] = grouped;
    const isDecimal = ".,".includes(sep) && text.split(sep).length === 2 && !decimals;
    if (!isDecimal) text = text.replaceAll(sep, "");
  }
  const amount = /^(-?)(\d+)(?:[.,](\d*))?$/.exec(text);
  if (!amount) return null;
  const [, sign, units, decimals = ""] = amount;
  const cents = BigInt(units + decimals.slice(0, 2).padEnd(2, "0")) + (decimals[2] >= "5" ? 1n : 0n);
  return sign ? -cents : cents;
}

// Amounts are written as "1234,50" on leaving their field, so that it shows the amount that will
// be saved. What is not an amount is left alone, and the server refuses it.
function formatAmount(typed) {
  const cents = centsOf(typed);
  if (cents === null) return typed;
  const size = cents < 0n ? -cents : cents;
  return `${typed.trim().startsWith("-") ? "-" : ""}${size / 100n},${String(size % 100n).padStart(2, "0")}`;
}

document.addEventListener("blur", (e) => {
  // Not quantities, percentages or exchange rates (class plain-number), which stay as typed.
  if (e.target.classList?.contains("num-input")) e.target.value = formatAmount(e.target.value);
}, true);

// Inline edit: Escape restores the cell's pre-edit text and marks the
// input as cancelled so the queued blur[...] htmx trigger does not save it.
function cancelEdit(input) {
  input.dataset.cancelled = "1";
  const cell = input.closest("td");
  if (cell) cell.textContent = input.dataset.original;
}

document.addEventListener("keydown", (e) => {
  const input = e.target.closest("[data-editable-input]");
  if (!input || e.key !== "Escape") return;
  const cell = input.closest("td");
  cancelEdit(input);
  cell?.focus();
});

// Inline edit: with the keyboard, the arrows only move along a closed list, and Enter saves. With
// the mouse, the option chosen is saved at once.
document.addEventListener("keydown", (e) => {
  if (!e.target.matches?.("select[data-editable-input]")) return;
  e.target.dataset.keyboard = "1";
  if (e.key === "Enter") e.preventDefault(); // some browsers would open the list
});
document.addEventListener("mousedown", (e) => {
  delete e.target.closest?.("select[data-editable-input]")?.dataset.keyboard;
});

// Inline edit: once saved, the focus goes back to the cell, in the table that was loaded again.
let editedCell = null;
document.addEventListener("keyup", (e) => {
  const input = e.key === "Enter" && e.target.closest?.("[data-editable-input]");
  if (input) editedCell = input.closest("td")?.getAttribute("hx-get");
});
document.body.addEventListener("htmx:afterSettle", () => {
  if (editedCell && document.activeElement === document.body) {
    document.querySelector(`[hx-get="${CSS.escape(editedCell)}"]`)?.focus();
  }
  editedCell = null;
});

// Leaving a cell that was empty, and still is, changes nothing. In the capture phase, to run
// before htmx saves on blur.
document.addEventListener("blur", (e) => {
  const input = e.target;
  if (!input.matches?.("input[data-editable-input]") || input.dataset.cancelled) return;
  if (input.value === "" && input.defaultValue === "") cancelEdit(input);
}, true);

// New entry in a table: the button in the last row is replaced by a row of inputs, until
// it is saved (the server sends the table again) or cancelled.
function toggleNewRow(row, open) {
  row.hidden = !open;
  row.previousElementSibling.hidden = open;
  if (open) {
    row.querySelector("input").focus();
  } else {
    row.querySelector("form").reset();
    row.previousElementSibling.querySelector("[data-new-row-open]").focus();
  }
}

document.addEventListener("click", (e) => {
  const open = e.target.closest("[data-new-row-open]");
  if (open) toggleNewRow(open.closest("tr").nextElementSibling, true);
  const cancel = e.target.closest("[data-new-row-cancel]");
  if (cancel) toggleNewRow(cancel.closest("[data-new-row]"), false);
});

document.addEventListener("keydown", (e) => {
  const row = e.target.closest("[data-new-row]");
  if (!row) return;
  if (e.key === "Escape") toggleNewRow(row, false);
  if (e.key === "Enter" && e.target.matches("select")) {
    e.preventDefault(); // inputs already submit their form with Enter, lists do not
    e.target.form.requestSubmit();
  }
});

// A button that opens the window to choose a file, whose form is sent once one is chosen. The one
// chosen before is forgotten, or choosing it again after an error would not count as a change.
document.addEventListener("click", (e) => {
  const button = e.target.closest("[data-choose-file]");
  if (!button) return;
  const input = button.form.querySelector("input[type=file]");
  input.value = "";
  input.click();
});

// Modal: open/close via data-modal-open="<dialog id>" / data-modal-close,
// plus a click on the native ::backdrop (target === the <dialog> itself).
document.addEventListener("click", (e) => {
  const opener = e.target.closest("[data-modal-open]");
  if (opener) {
    document.getElementById(opener.dataset.modalOpen)?.showModal();
    return;
  }
  const closer = e.target.closest("[data-modal-close]");
  if (closer) {
    closer.closest("dialog")?.close();
    return;
  }
  if (e.target.tagName === "DIALOG") {
    e.target.close();
  }
});

// Modal forms (data-modal-form): after a successful htmx submit, close the
// dialog and reset the fields so the modal starts empty next time it opens.
// Ignores GET requests so a nested live-search input (e.g. the resolve
// modal's pair picker) doesn't close the modal just by being focused/typed in.
document.body.addEventListener("htmx:afterRequest", (e) => {
  const form = e.target.closest?.("[data-modal-form]");
  if (!form || !e.detail.successful) return;
  if (e.detail.requestConfig?.verb === "get") return;
  form.closest("dialog")?.close();
  form.reset();
});

// Form of a new recurring rule (data-rule-form). Some fields are only for one kind of rule: those
// of the other one are neither shown nor sent.
function showFieldsOfKind(form) {
  form.querySelectorAll("[data-for-kind]").forEach((field) => {
    field.hidden = field.dataset.forKind !== form.elements.kind.value;
    field.querySelector("input").disabled = field.hidden;
  });
}

document.addEventListener("change", (e) => {
  if (e.target.matches("[data-rule-form] [name=kind]")) showFieldsOfKind(e.target.form);
});

// Once added, the form is ready for another one. The event comes before the fields are reset.
document.addEventListener("reset", (e) => {
  if (!e.target.matches("[data-rule-form]")) return;
  setTimeout(() => {
    showFieldsOfKind(e.target);
    e.target.querySelector("[data-tab]").click();
  });
});

const openTab = (name) => document.querySelector(`[data-tab="${name}"]`)?.click();

document.addEventListener("click", (e) => {
  const next = e.target.closest("[data-open-tab]");
  if (next) openTab(next.dataset.openTab);
});

// The browser can only point at a missing or wrong field if its tab is open. This event comes
// once for each such field, in order: the first one decides.
document.addEventListener("invalid", (e) => {
  const form = e.target.closest("[data-rule-form]");
  if (form?.querySelector(":invalid") !== e.target) return;
  openTab(e.target.closest("[data-panel]").dataset.panel);
}, true);

// The search of entries is replaced with their table: what was typed while it was loading is kept,
// and searched for once htmx listens to the new input.
let typedSearch = null;
document.body.addEventListener("htmx:beforeSwap", () => {
  const { id, value } = document.activeElement;
  typedSearch = id === "entry-search" ? value : null;
});
document.body.addEventListener("htmx:afterSwap", () => {
  const search = document.getElementById("entry-search");
  if (search && typedSearch !== null) search.value = typedSearch;
  typedSearch = null;
});
document.body.addEventListener("htmx:afterSettle", () => {
  const search = document.getElementById("entry-search");
  if (search && search.value !== search.defaultValue) {
    search.dispatchEvent(new Event("input", { bubbles: true }));
  }
});

// Tags are separated by commas, but a <datalist> replaces the whole field: each tag not used yet is
// offered together with those typed before it.
function offerTags(input) {
  const list = document.getElementById("known-tags");
  if (!list) return;
  list.dataset.tags ??= JSON.stringify([...list.options].map((option) => option.value));
  const typed = input.value.split(",").slice(0, -1).map((tag) => tag.trim()).filter(Boolean);
  const unused = JSON.parse(list.dataset.tags).filter((tag) => !typed.includes(tag));
  list.replaceChildren(
    ...unused.map((tag) => {
      const option = document.createElement("option");
      option.value = [...typed, tag].join(", ");
      return option;
    }),
  );
}

for (const event of ["focusin", "input"]) {
  document.addEventListener(event, (e) => {
    if (e.target.getAttribute?.("list") === "known-tags") offerTags(e.target);
  });
}

// Recurring rules to post (data-posting): the sums, and the number in the button, are those of the
// ticked ones.
const inEuros = (cents) =>
  (Number(cents) / 100).toLocaleString("fr-FR", { style: "currency", currency: "EUR" });

function showPostingSums(form) {
  const sums = { in: 0n, out: 0n, between: 0n };
  const rows = [...form.querySelectorAll("tr[data-flow]")];
  const ticked = rows.filter((row) => row.querySelector("[name=rule]").checked);
  if (!rows.length) return;
  rows.forEach((row) => row.classList.toggle("row--off", !ticked.includes(row)));
  ticked.forEach((row) => {
    sums[row.dataset.flow] += centsOf(row.querySelector("[name=amount_str]").value) ?? 0n;
  });
  form.querySelectorAll("[data-sum]").forEach((e) => { e.textContent = inEuros(sums[e.dataset.sum]); });
  form.querySelector("[data-count]").textContent = ticked.length;
  form.querySelector("[type=submit]").disabled = ticked.length === 0;
  const all = form.querySelector("[data-check-all]");
  all.checked = ticked.length === rows.length;
  all.indeterminate = ticked.length > 0 && !all.checked;
}

document.addEventListener("input", (e) => {
  const form = e.target.closest("[data-posting]");
  if (!form) return;
  if (e.target.matches("[data-check-all]")) {
    form.querySelectorAll("[name=rule]").forEach((box) => { box.checked = e.target.checked; });
  }
  showPostingSums(form);
});

document.body.addEventListener("htmx:afterSwap", (e) => {
  e.target.querySelectorAll("[data-posting]").forEach(showPostingSums);
});

// Tables that show a few rows at first, and more with the button in the last one (data-few-rows).
// Those with category chips only show the rows of the chosen categories: any of them, or all if
// none is chosen. The chips live outside the tables, and the limits here, so that both survive
// every refresh of the tables by htmx. The table of entries does the same in the server (FEW_ROWS
// in routers/transactions.py), as it does not load all of them.
const FEW_ROWS = 5;
const MORE_ROWS = 20;
const rowLimits = {}; // by id of the table

function rowsOf(table) {
  const chips = document.querySelectorAll(
    `[data-category-filter-bar="${table.id}"] .chip.active`,
  );
  const chosen = [...chips].map((chip) => chip.dataset.categoryChip);
  const all = [...table.querySelectorAll("tr[data-row]")];
  const matching = all.filter((r) => chosen.length === 0 || chosen.includes(r.dataset.category));
  return { all, matching, limit: rowLimits[table.id] ?? FEW_ROWS };
}

function showRows() {
  document.querySelectorAll("[data-few-rows]").forEach((table) => {
    const { all, matching, limit } = rowsOf(table);
    const shown = new Set(matching.slice(0, limit));
    all.forEach((row) => { row.hidden = !shown.has(row); });
    const button = table.querySelector("[data-show-more]");
    if (!button) return;
    const left = matching.length - shown.size;
    button.closest("tr").hidden = matching.length <= FEW_ROWS;
    button.textContent = left > 0 ? button.dataset.more.replace("{count}", left) : button.dataset.less;
  });
}

document.addEventListener("click", (e) => {
  const chip = e.target.closest("[data-category-chip]");
  if (chip) chip.classList.toggle("active");
  const table = e.target.closest("[data-show-more]")?.closest("[data-few-rows]");
  if (table) {
    const { matching, limit } = rowsOf(table);
    if (matching.length <= limit) rowLimits[table.id] = FEW_ROWS;
    else rowLimits[table.id] = limit < MORE_ROWS ? MORE_ROWS : limit + MORE_ROWS;
  }
  if (chip || table) showRows();
});

document.body.addEventListener("htmx:afterSwap", showRows);
showRows();

// htmx-fetched modals: each lives in an always-present empty container that
// htmx swaps the <dialog> markup into; call showModal() explicitly (rather
// than the `open` attribute) so it gets a real backdrop and native
// Escape-to-close.
const HTMX_MODAL_CONTAINERS = {
  "resolve-modal-container": "resolve-modal",
  "config-modal-container": "config-modal",
  "notes-modal-container": "notes-modal",
  "payslip-modal-container": "payslip-modal",
  "apply-modal-container": "apply-modal",
  "delete-rule-modal-container": "delete-rule-modal",
  "new-agent-modal-container": "new-agent-modal",
};
document.body.addEventListener("htmx:afterSwap", (e) => {
  const dialogId = HTMX_MODAL_CONTAINERS[e.target.id];
  if (dialogId) {
    document.getElementById(dialogId)?.showModal();
  }
});

// Pair picker (resolve modal): clicking a search result fills the hidden
// resolved_txn_id field and the visible search box, then clears the results;
// the clear ("×") button resets the picker back to unset.
document.addEventListener("click", (e) => {
  const item = e.target.closest("[data-pair-candidate]");
  if (item) {
    const picker = item.closest(".pair-picker");
    picker.querySelector("[data-pair-hidden]").value = item.dataset.pairId;
    picker.querySelector("[data-pair-search]").value = item.dataset.pairLabel;
    picker.querySelector("[data-pair-results]").innerHTML = "";
    return;
  }
  const clear = e.target.closest("[data-pair-clear]");
  if (clear) {
    const picker = clear.closest(".pair-picker");
    picker.querySelector("[data-pair-hidden]").value = "";
    picker.querySelector("[data-pair-search]").value = "";
    picker.querySelector("[data-pair-results]").innerHTML = "";
  }
});

// Form with data-changes-only: its submit button is enabled only while something differs from
// what is saved, and only that is sent, so as not to undo what someone else saved meanwhile.
const changedInputs = (form) =>
  [...form.elements].filter((el) => el.name && el.value !== el.defaultValue);

function updateSaveButtons() {
  document.querySelectorAll("form[data-changes-only]").forEach((form) => {
    const button = document.querySelector(`button[type=submit][form="${form.id}"]`);
    button.disabled = changedInputs(form).length === 0;
  });
}

document.addEventListener("input", updateSaveButtons);
document.body.addEventListener("htmx:afterSwap", updateSaveButtons);
window.addEventListener("pageshow", updateSaveButtons); // browsers can restore typed text

document.body.addEventListener("htmx:configRequest", (e) => {
  if (!e.target.matches("form[data-changes-only]")) return;
  const changed = changedInputs(e.target).map((el) => el.name);
  for (const name of Object.keys(e.detail.parameters)) {
    if (!changed.includes(name)) delete e.detail.parameters[name];
  }
});

// Tag picker: a click on a suggestion, or the arrows and Enter, put it in the field. Enter
// also saves, either the suggestion or what was typed (which may be a new tag).
function chooseTag(option) {
  const picker = option.closest("[data-tag-picker]");
  picker.querySelector("input").value = option.dataset.tagOption;
  picker.querySelector("[data-tag-options]").innerHTML = "";
  updateSaveButtons();
}

document.addEventListener("keydown", (e) => {
  const picker = e.target.closest?.("[data-tag-picker]");
  if (!picker) return;
  const options = [...picker.querySelectorAll("[data-tag-option]")];
  const current = options.findIndex((o) => o.classList.contains("active"));
  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    e.preventDefault();
    options[current]?.classList.remove("active");
    const next = e.key === "ArrowDown" ? current + 1 : Math.max(current, 0) - 1;
    const option = options.at(next % options.length);
    option?.classList.add("active");
    option?.scrollIntoView({ block: "nearest" });
  } else if (e.key === "Enter" && current >= 0) {
    e.preventDefault();
    const { form } = e.target;
    chooseTag(options[current]);
    if (changedInputs(form).length > 0) form.requestSubmit();
  } else if (e.key === "Escape") {
    picker.querySelector("[data-tag-options]").innerHTML = "";
  }
});

// Keep the focus in the input: the suggestions are only shown while it has it.
document.addEventListener("mousedown", (e) => {
  if (e.target.closest("[data-tag-option]")) e.preventDefault();
});

document.addEventListener("click", (e) => {
  const option = e.target.closest("[data-tag-option]");
  if (option) chooseTag(option);
});

// Notifications: whatever the user has to know, but not to answer, is shown for a moment in
// the corner of the page. A new one replaces the previous one.
const notification = document.getElementById("notification");
let notificationTimer;

function notify(text, isError = false) {
  clearTimeout(notificationTimer);
  if (notification.matches(":popover-open")) notification.hidePopover();
  notification.textContent = text;
  notification.classList.toggle("notification--error", isError);
  notification.showPopover(); // above everything, open dialogs included
  notificationTimer = setTimeout(() => notification.hidePopover(), isError ? 6000 : 2500);
}

// Something was saved, unless the answer is the same input again, with an error next to it.
// An element can say which message fits, if its verb does not, with data-notify. It is read
// before the request, as the element may be gone from the page after it.
document.body.addEventListener("htmx:beforeRequest", (e) => {
  e.detail.requestConfig.message = e.detail.elt.dataset.notify;
});
document.body.addEventListener("htmx:afterRequest", (e) => {
  const { successful, requestConfig, xhr } = e.detail;
  if (!successful || requestConfig.verb === "get" || xhr.getResponseHeader("X-Rejected")) return;
  const message =
    xhr.getResponseHeader("X-Message") ??
    requestConfig.message ??
    (requestConfig.verb === "delete" ? "removed" : "saved");
  notify(notification.dataset[message]);
});

// 422 and 503 bodies carry a message for the user.
document.body.addEventListener("htmx:responseError", (e) => {
  const { status, responseText } = e.detail.xhr;
  const isMessage = [422, 503].includes(status) && responseText;
  notify(isMessage ? responseText : notification.dataset.error, true);
});

document.body.addEventListener("htmx:sendError", () => {
  notify(notification.dataset.unavailable, true);
});

// On phones the menu scrolls sideways: show where the current page is.
document.querySelector(".sidebar__nav .active")?.scrollIntoView({ block: "nearest", inline: "center" });

// Copy the value of the field that data-copy names.
document.addEventListener("click", async (e) => {
  const button = e.target.closest("[data-copy]");
  if (!button) return;
  const field = document.getElementById(button.dataset.copy);
  field.select();
  try {
    await navigator.clipboard.writeText(field.value);
  } catch {
    if (!document.execCommand("copy")) return; // the text is selected, to copy it by hand
  }
  notify(notification.dataset.copied);
});

// A dialog with a secret leaves nothing in the page. In the capture phase, as "close" stays in
// the dialog.
document.addEventListener("close", (e) => {
  if (e.target.matches("[data-forget-when-closed]")) e.target.remove();
}, true);

// Charts of the overview (data-chart): the month and the amount of the point closest to the mouse
// or, with the keyboard, of the one the arrows chose.
function showPoint(chart, point) {
  chart.querySelector(".chart__point.active")?.classList.remove("active");
  const tip = chart.querySelector(".chart__tip");
  tip.hidden = !point;
  if (!point) return;
  point.classList.add("active");
  const { x, y, value, period } = point.dataset;
  tip.querySelector("strong").textContent = value;
  tip.querySelector("span").textContent = period;
  tip.style.left = `${x}%`;
  tip.style.top = `${y}%`;
  tip.style.transform = `translate(-${x}%, calc(-100% - 12px))`; // never past the sides
}

function showClosestPoint(e) {
  const chart = e.target.closest?.("[data-chart]");
  if (!chart) return;
  const { left, width } = chart.getBoundingClientRect();
  const x = ((e.clientX - left) / width) * 100;
  const distance = (point) => Math.abs(point.dataset.x - x);
  const points = [...chart.querySelectorAll(".chart__point")];
  showPoint(chart, points.reduce((a, b) => (distance(b) < distance(a) ? b : a)));
}
document.addEventListener("pointermove", showClosestPoint);
document.addEventListener("pointerdown", showClosestPoint);

document.addEventListener("pointerout", (e) => {
  const chart = e.target.closest?.("[data-chart]");
  if (chart && e.pointerType === "mouse" && !chart.contains(e.relatedTarget)) showPoint(chart, null);
});
document.addEventListener("focusout", (e) => {
  if (e.target.matches("[data-chart]")) showPoint(e.target, null);
});

document.addEventListener("keydown", (e) => {
  if (!e.target.matches?.("[data-chart]")) return;
  const points = [...e.target.querySelectorAll(".chart__point")];
  const current = points.findIndex((point) => point.classList.contains("active"));
  const last = points.length - 1;
  const next = {
    ArrowLeft: current < 0 ? last : Math.max(current - 1, 0),
    ArrowRight: current < 0 ? 0 : Math.min(current + 1, last),
    Home: 0,
    End: last,
  }[e.key];
  if (next === undefined) return;
  e.preventDefault();
  showPoint(e.target, points[next]);
});
