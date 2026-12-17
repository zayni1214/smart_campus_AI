/* map.js - the interactive campus map with animated search. */
import { api } from "../api.js";
import { createCampusMap } from "../components/campusMap.js";
import { h, readable } from "../components/dom.js";
import { createPlayer } from "../components/player.js";
import { button, card, pageHeader, selectField, toast } from "../components/ui.js";
import { getState } from "../store.js";

/** Draw the Campus Map page. */
export async function render() {
  const { meta, graphType } = getState();
  const choice = { source: "Hostel", destination: "AI_Lab", algorithm: "" };
  const controls = h("div", { class: "form-grid" });
  const mapHolder = h("div");
  const output = h("div", { class: "stack-small", "aria-live": "polite" });
  const graphs = Object.fromEntries(await Promise.all(meta.graph_types.map(async (type) => [type, await api.graph(type)])));
  let map;
  let player = null;
  let pickSource = true;
  let runNumber = 0;

  /** Draw the map for one graph type. */
  function drawMap(type) {
    map = createCampusMap(graphs[type], { onSelect: selectPlace });
    mapHolder.replaceChildren(map.element);
    map.show(choice);
  }

  /** Remove the last run after a choice changes. */
  function clearRun() {
    runNumber += 1;
    player?.stop();
    player = null;
    output.replaceChildren();
    map.show(choice);
  }

  /** Use clicks on the map to choose the source and then the destination. */
  function selectPlace(name) {
    choice[pickSource ? "source" : "destination"] = name;
    toast(`${pickSource ? "Source" : "Destination"}: ${readable(name)}`, "primary");
    pickSource = !pickSource;
    clearRun();
    drawControls();
  }

  /** Draw the drop-down lists with the current choices. */
  function drawControls() {
    /** Save one choice and clear the old route. */
    const change = (name) => (value) => { choice[name] = value; clearRun(); };
    controls.replaceChildren(selectField("Source (A)", meta.nodes, choice.source, change("source")),
      selectField("Destination (B)", meta.nodes, choice.destination, change("destination")),
      selectField("Algorithm", [["", "Official policy"], ...meta.algorithms.map((name) => [name, name])], choice.algorithm, change("algorithm")));
  }

  /** Run the search and replay its exploration. */
  async function run() {
    const thisRun = ++runNumber;
    try {
      const result = await api.searchRun(choice);
      if (thisRun !== runNumber) return;
      player?.stop();
      drawMap(result.graph_type);
      const order = result.exploration_order;
      player = createPlayer({ total: order.length + 1,
        /** Show the places explored so far, then the final path. */
        onStep: (position) => map.show({ ...choice, explored: order.slice(0, position), path: position > order.length ? result.path : [] }),
        /** Explain one step. */
        describe: (position) => (position === 0 ? "Ready to search."
          : position > order.length ? "The final path is highlighted." : `Exploring ${readable(order[position - 1])}.`) });
      output.replaceChildren(h("p", { class: "big-value" }, result.path.map(readable).join(" → ")),
        h("p", { class: "muted" }, `${result.algorithm_used} on the ${result.graph_type} graph: cost ${result.cost}, `
          + `${result.steps} steps, ${result.nodes_expanded} nodes expanded, ${result.execution_time_ms.toFixed(3)} ms`),
        player.element);
      player.start();
    } catch (problem) {
      toast(problem.message, "danger");
    }
  }

  drawMap(graphType);
  drawControls();
  return {
    /** Stop the replay when the user leaves the page. */
    cleanup: () => { runNumber += 1; player?.stop(); },
    element: h("div", { class: "stack" },
      pageHeader("Campus Map", "Click one place for the source and another for the destination, then run a search."),
      card("Route finder", controls, button("Find route", run, { kind: "primary", iconName: "search" }), output),
      card("Map", h("p", { class: "muted small" }, "Numbers on roads are costs. Numbers in places show when each place was first explored."), mapHolder)) };
}
