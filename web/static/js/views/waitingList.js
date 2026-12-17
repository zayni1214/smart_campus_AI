/* waitingList.js - review requests before processing them together. */
import { api } from "../api.js";
import { h, readable } from "../components/dom.js";
import { icon } from "../components/icons.js";
import { button, card, chip, decisionLook, notice, pageHeader, table, toast, withBusy } from "../components/ui.js";

/** Show an estimated priority, or explain that no estimate was made. */
function priorityCell(priority) {
  return priority ? h("span", { class: "priority-badge", style: { "--chip": `var(--${priority})` } }, priority)
    : h("span", { class: "muted" }, "No estimate");
}

/** Show a processed list in the order that requests were scheduled. */
function resultCard(title, rows) {
  return card(title, h("p", { class: "muted small" },
    "The main neural network (MLP) estimates priority. Items are shown in processing order; Added shows the original order. Requests without an estimate use normal priority. A dash means the request did not reach room and time scheduling."),
  table(["Schedule order", "Entry order", "Request ID", "Name", "Priority estimate", "Decision", "Room and time"], rows.map((row) => ({ cells: [
    String(row.position ?? "-"), String(row.arrival), h("a", { href: `#/result/${row.history_id}` }, row.request_id),
    row.name || "-", priorityCell(row.priority), chip(row.decision, decisionLook(row.decision).color),
    row.room ? `${readable(row.room)}, slot ${row.slot}` : "-"] })), title));
}

/** Draw the Waiting List page. */
export async function render() {
  const list = h("div", { class: "stack-small", "aria-live": "polite" });
  const output = h("div", { "aria-live": "polite" });

  /** Remove one request and redraw the list. */
  async function remove(event, queueId) {
    const reply = await withBusy(event.currentTarget, () => api.queueRemove(queueId));
    if (reply) draw(reply);
  }

  /** Draw the waiting requests and allow processing if there are any. */
  function draw({ items, limit }) {
    processButton.disabled = !items.length;
    list.replaceChildren(h("p", { class: "muted" }, `${items.length} of ${limit} places are used.`),
      items.length ? table(["Added", "Name", "Request type", "Category", "Preferred slot", "Remove"], items.map((item, index) => ({ cells: [
        String(index + 1), item.fields.name, readable(item.fields.request_type), readable(item.fields.category) || "-",
        String(item.fields.preferred_slot ?? "-"),
        button("Remove", (event) => remove(event, item.queue_id), { iconName: "cross", "aria-label": `Remove request ${index + 1}` })] })), "Waiting requests")
        : h("p", {}, "The waiting list is empty. Create a request, then choose Add to waiting list in step 3."));
  }

  /** Process the whole list and show the order. */
  async function process() {
    const reply = await withBusy(processButton, api.queueProcess);
    if (!reply) return;
    output.replaceChildren(resultCard("Processing order", reply.rows));
    toast("The waiting list was processed.");
    draw(await api.queue());
  }

  /** Run the separate priority demo. */
  async function demo() {
    const reply = await withBusy(demoButton, api.queueDemo);
    if (reply) output.replaceChildren(resultCard("Priority example: who gets the slot first?", reply.rows));
  }

  const processButton = button("Process waiting list", process, { kind: "primary", iconName: "queue" });
  const demoButton = button("Try the priority example", demo, { iconName: "play" });
  draw(await api.queue());
  return { element: h("div", { class: "stack" },
    pageHeader("Waiting List", "Add requests here and process them together. Priority estimates help set the order."),
    notice("primary", h("strong", {}, "Priority changes only the order. "),
      "Rules still check every request, and confirmed bookings never move. Submit processes a request right away."),
    card("Requests waiting to be processed", list, h("div", { class: "row" },
      h("a", { class: "button", href: "#/request" }, icon("request", 18), "New request"), processButton, demoButton)), output) };
}
