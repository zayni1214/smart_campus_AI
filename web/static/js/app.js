/* app.js - starts the UI: navigation, top bar and pages. */
import { api } from "./api.js";
import { h } from "./components/dom.js";
import { icon } from "./components/icons.js";
import { button, errorCard, segmented, skeleton, toast, withBusy } from "./components/ui.js";
import { currentRoute, navigate, startRouter } from "./router.js";
import { setState } from "./store.js";
import * as about from "./views/about.js";
import * as csp from "./views/csp.js";
import * as dashboard from "./views/dashboard.js";
import * as history from "./views/history.js";
import * as map from "./views/map.js";
import * as pipeline from "./views/pipeline.js";
import * as request from "./views/request.js";
import * as result from "./views/result.js";
import * as searchLab from "./views/searchLab.js";
import * as waitingList from "./views/waitingList.js";
import * as learning from "./views/learning.js";
import * as results from "./views/results.js";

const PAGES = {
  overview: { title: "Overview", iconName: "dashboard", render: dashboard.render },
  request: { title: "New Request", iconName: "request", render: request.render },
  queue: { title: "Waiting List", iconName: "queue", render: waitingList.render },
  results: { title: "Results", iconName: "result", render: results.render },
  map: { title: "Campus Map", iconName: "map", render: map.render },
  learning: { title: "AI Learning", iconName: "pipeline", render: learning.render },
  // Compatibility routes keep every existing page and direct link available.
  dashboard: { title: "Overview", iconName: "dashboard", render: dashboard.render },
  result: { title: "Result", iconName: "result", render: result.render },
  pipeline: { title: "How a Request Is Processed", iconName: "pipeline", render: pipeline.render },
  search: { title: "Search Experiments", iconName: "search", render: searchLab.render },
  csp: { title: "Room & Viva Scheduling", iconName: "csp", render: csp.render },
  history: { title: "History", iconName: "history", render: history.render },
  about: { title: "About", iconName: "about", render: about.render },
};
const MAIN_PAGES = ["overview", "request", "queue", "results", "map", "learning"];
const SECTIONS = {
  dashboard: "overview",
  result: "results",
  history: "results",
  pipeline: "learning",
  search: "learning",
  csp: "learning",
  about: "learning",
};
// These pages show data that changes with the graph type or the bookings.
const GRAPH_PAGES = ["map", "search"];
const main = document.getElementById("main");

/** Create the sidebar links. */
function drawNavigation() {
  document.getElementById("nav").append(...MAIN_PAGES.map((name) => ({ name, ...PAGES[name] })).map(({ name, title, iconName }) =>
    h("a", { href: `#/${name}`, "data-page": name }, icon(iconName, 20), h("span", {}, title))));
}

/** Mark the current page in the sidebar and keep it visible on phones. */
function markCurrentPage(name) {
  const section = SECTIONS[name] ?? name;
  document.querySelectorAll("#nav a").forEach((link) => {
    if (link.dataset.page !== section) {
      link.removeAttribute("aria-current");
      return;
    }
    link.setAttribute("aria-current", "page");
    link.scrollIntoView({ block: "nearest", inline: "center" });
  });
}

/** Create the button that switches between the dark and light themes. */
function themeButton() {
  const root = document.documentElement;
  const element = h("button", { type: "button", class: "button icon-only", onClick: () => {
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    try {
      localStorage.setItem("theme", root.dataset.theme);
    } catch {
      toast("The theme changed, but the browser could not save it.", "warning");
    }
    update();
  } });

  /** Show the icon and label for the theme that a click will choose. */
  function update() {
    const next = root.dataset.theme === "dark" ? "light" : "dark";
    element.replaceChildren(icon(next === "light" ? "sun" : "moon", 19));
    element.setAttribute("aria-label", `Use the ${next} theme`);
    element.title = `Use the ${next} theme`;
  }

  update();
  return element;
}

/** Create the graph-type switch. */
function graphSwitch(graphType) {
  const graphNames = { weighted: "road costs", unweighted: "equal road costs" };
  return segmented("Road cost setting", [["weighted", "Road costs vary"], ["unweighted", "All roads equal"]], graphType, async (type) => {
    try {
      setState({ graphType: (await api.settings(type)).graph_type });
      toast(`New routes will use ${graphNames[type]}.`);
      const { page, parameter } = currentRoute();
      if (GRAPH_PAGES.includes(page)) navigate(page);
      else if (page === "learning" && ["search", "map"].includes(parameter)) {
        navigate(`learning/${parameter}`);
      }
    } catch (problem) {
      toast(problem.message, "danger");
    }
  });
}

/** Create the button that restores the seeded bookings. */
function resetButton() {
  const element = button("Reset bookings", async () => {
    const reply = await withBusy(element, api.resetBookings);
    if (!reply) return;
    toast(reply.message);
    const { page, parameter } = currentRoute();
    if (page === "csp") navigate("csp");
    else if (page === "learning" && parameter === "csp") navigate("learning/csp");
  }, { iconName: "reset", "aria-label": "Reset bookings", title: "Reset bookings" });
  element.querySelector("span").className = "button-label";
  return element;
}

/** Load the shared data and start the app. */
async function start() {
  main.replaceChildren(skeleton());
  try {
    const meta = await api.meta();
    setState({ meta, graphType: meta.graph_type });
    document.getElementById("topbar-actions").replaceChildren(graphSwitch(meta.graph_type), resetButton(), themeButton());
    await startRouter(PAGES, main, markCurrentPage);
  } catch (problem) {
    main.replaceChildren(errorCard(problem, start));
  }
}

document.getElementById("skip-link").addEventListener("click", (event) => {
  event.preventDefault(); // the address hash is used for pages
  main.focus();
});
drawNavigation();
start();
