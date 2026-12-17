/* history.js - all processed requests, with search, filters and export. */
import { api } from "../api.js";
import { h, readable } from "../components/dom.js";
import { button, card, chip, decisionLook, downloadJson, emptyState, pageHeader, selectField, table } from "../components/ui.js";
import { getState } from "../store.js";

/** Draw the History page. */
export async function render() {
  const { items } = await api.history();
  if (!items.length) {
    return { element: h("div", { class: "stack" }, pageHeader("History", "Requests processed since the server started."),
      emptyState("Nothing here yet", "Processed requests will appear on this page.",
        h("a", { class: "button primary", href: "#/request" }, "New request"))) };
  }
  const filters = { text: "", type: "", decision: "" };
  const list = h("div", { "aria-live": "polite" });

  /** Return the items that match the search box and both filters. */
  const matching = () => items.filter((item) => {
    const text = `${item.result.response.request_id} ${item.name} ${item.request_type} ${item.result.response.message}`;
    return readable(text).toLowerCase().includes(readable(filters.text).toLowerCase())
      && (!filters.type || item.request_type === filters.type)
      && (!filters.decision || item.decision === filters.decision);
  });

  /** Draw the matching requests. */
  function draw() {
    const rows = matching().map((item) => ({ cells: [
      h("a", { href: `#/result/${item.history_id}` }, item.result.response.request_id),
      item.name || "-", readable(item.request_type) || "-",
      chip(item.decision, decisionLook(item.decision).color), new Date(item.time).toLocaleString(),
      h("span", { class: "break" }, item.result.response.message)] }));
    list.replaceChildren(rows.length
      ? table(["Request", "Name", "Type", "Decision", "Time", "Message"], rows, "Processed requests")
      : h("p", { class: "muted" }, "No request matches these filters."));
  }

  /** Save one filter and redraw the list. */
  const change = (name) => (value) => { filters[name] = value; draw(); };

  draw();
  const decisions = ["accepted", "answered", "completed", "rejected"];
  return { element: h("div", { class: "stack" },
    h("div", { class: "row between" }, pageHeader("History", "Requests processed since the server started."),
      button("Export JSON", () => downloadJson("smart-campus-history.json", matching()), { iconName: "download" })),
    card(null, h("div", { class: "form-grid" },
      h("label", { class: "field" }, h("span", { class: "field-label" }, "Search"),
        h("input", { class: "input", type: "search", placeholder: "Name, request ID or message", onInput: (event) => change("text")(event.target.value) })),
      selectField("Request type", [["", "All types"], ...getState().meta.request_types.map((type) => [type, readable(type)])], "", change("type")),
      selectField("Decision", [["", "All decisions"], ...decisions.map((item) => [item, item])], "", change("decision"))), list)) };
}
