/* searchLab.js - compares the search algorithms on the same problem. */
import { api } from "../api.js";
import { createCampusMap } from "../components/campusMap.js";
import { barChart } from "../components/charts.js";
import { h, readable } from "../components/dom.js";
import { createPlayer } from "../components/player.js";
import { button, card, chip, notice, pageHeader, segmented, selectField, table, toast } from "../components/ui.js";
import { getState } from "../store.js";

/** Draw the route-finding experiments. */
export async function render() {
  const { meta, graphType } = getState();
  const choice = { source: "Hostel", destination: "AI_Lab", graph_type: graphType };
  const results = h("div", { class: "stack", "aria-live": "polite" });
  let player = null;
  let runNumber = 0;

  /** Replay one algorithm's exploration on a map. */
  function replay(row, graph, holder) {
    player?.stop();
    const map = createCampusMap(graph);
    const order = row.exploration_order;
    player = createPlayer({ total: order.length + 1,
      /** Show the places explored so far, then the final path. */
      onStep: (position) => map.show({ ...choice, explored: order.slice(0, position), path: position > order.length ? row.path : [] }),
      /** Explain one step. */
      describe: (position) => (position === 0 ? `${row.algorithm_used} is ready.`
        : position > order.length ? "The final route is highlighted." : `Checking ${readable(order[position - 1])}.`) });
    holder.replaceChildren(h("h2", {}, `Route search: ${row.algorithm_used}`), map.element, player.element);
    holder.scrollIntoView({ behavior: "smooth", block: "nearest" });
    player.start();
  }

  /** Turn one algorithm's result into table cells. */
  function tableRow(row, graph, holder) {
    const name = h("div", { class: "stack-small" }, row.algorithm_used,
      row.operational && chip("Used by the app", "var(--primary)"));
    const cells = row.found
      ? [row.path.map(readable).join(" → "), row.cost, row.steps, row.nodes_expanded, row.execution_time_ms.toFixed(3),
        row.optimal ? "Yes" : "No", button("Replay", () => replay(row, graph, holder), { iconName: "play" })]
      : [row.note, "-", "-", "-", "-", "No", ""];
    return { highlight: row.operational, cells: [name, ...cells.map((cell) => (cell instanceof Node ? cell : String(cell)))] };
  }

  /** Compare the algorithms and draw the table, charts and replay area. */
  async function compare() {
    const thisRun = ++runNumber;
    try {
      const [data, graph] = await Promise.all([api.searchCompare(choice), api.graph(choice.graph_type)]);
      if (thisRun !== runNumber) return;
      player?.stop();
      const holder = h("section", { class: "card" }, h("p", { class: "muted" }, "Select Replay in a row to see which locations each method checks."));
      const found = data.rows.filter((row) => row.found);

      /** Create a bar chart for one measure. */
      const bars = (title, key) => barChart(title, found.map((row) => ({ label: row.algorithm_used, value: row[key],
        detail: `Path: ${row.path.map(readable).join(" → ")}` })));
      results.replaceChildren(
        notice("primary", `For this example, the app uses ${data.operational_algorithm} with ${readable(data.graph_type)} route costs. The lowest possible cost is ${data.optimal_cost}.`),
        card("Compare route-finding methods", table(["Method", "Route", "Route cost", "Steps", "Locations checked", "Run time (ms)", "Optimal?", "Replay"],
          data.rows.map((row) => tableRow(row, graph, holder)), "Search algorithm comparison")),
        h("div", { class: "split" }, card(null, bars("Locations checked (fewer is better)", "nodes_expanded")),
          card(null, bars("Path cost (lower is better)", "cost"))), holder);
    } catch (problem) {
      toast(problem.message, "danger");
    }
  }

  /** Save one choice and compare again. */
  const change = (name) => (value) => { choice[name] = value; compare(); };

  await compare();
  return {
    /** Stop the replay when the user leaves the page. */
    cleanup: () => { runNumber += 1; player?.stop(); },
    element: h("div", { class: "stack" },
      pageHeader("Search Experiments", "Compare ways of finding a campus route. These experiments do not change the app's route-finding policy."),
      card("Choose a route", h("div", { class: "form-grid" },
        selectField("Starting location", meta.nodes, choice.source, change("source")),
        selectField("Destination", meta.nodes, choice.destination, change("destination")),
        h("div", { class: "field" }, h("span", { class: "field-label" }, "How route costs are treated"),
          h("div", {}, segmented("Route cost setting", meta.graph_types.map((type) => [type, type === "weighted" ? "Road costs vary" : "All roads equal"]),
            choice.graph_type, change("graph_type")))))), results) };
}
