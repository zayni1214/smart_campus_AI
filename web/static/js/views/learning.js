/* learning.js - grouped access to the project's AI demonstrations and explanations. */
import { h } from "../components/dom.js";
import { card, pageHeader, segmented } from "../components/ui.js";
import { navigate } from "../router.js";
import * as csp from "./csp.js";
import * as pipeline from "./pipeline.js";
import * as searchLab from "./searchLab.js";

const SECTIONS = {
  search: { title: "Search Experiments", render: searchLab.render },
  csp: { title: "Room & Viva Scheduling", render: csp.render },
  pipeline: { title: "How a Request Is Processed", render: pipeline.render },
};

/** Draw one selected AI learning subsection. */
export async function render(parameter) {
  if (parameter === "map") {
    navigate("map");
    return { element: h("p", { class: "muted" }, "Opening Campus Map...") };
  }
  const holder = h("div", { class: "stack" });
  let cleanup = null;
  let selected = parameter && SECTIONS[parameter] ? parameter : "search";

  /** Stop any active demonstration before opening another subsection. */
  async function show(name) {
    cleanup?.();
    cleanup = null;
    selected = name;
    holder.replaceChildren(h("p", { class: "muted" }, "Loading..."));
    const view = await SECTIONS[name].render();
    cleanup = view.cleanup ?? null;
    holder.replaceChildren(view.element);
  }

  await show(selected);
  const tabs = segmented("AI learning subsection",
    [["search", "Search Experiments"], ["csp", "Room & Viva Schedule"], ["pipeline", "How It Works"]],
    selected, (name) => navigate(`learning/${name}`));

  return {
    /** Stop the active Search or CSP demonstration. */
    cleanup: () => cleanup?.(),
    element: h("div", { class: "stack" },
      pageHeader("AI Learning", "Explore route-finding experiments, room scheduling, and how requests are processed."),
      card("Choose a topic", tabs),
      holder),
  };
}
