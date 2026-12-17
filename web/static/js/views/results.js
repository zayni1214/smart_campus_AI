/* results.js - one beginner-facing view for latest results and request history. */
import { h } from "../components/dom.js";
import { card, pageHeader, segmented } from "../components/ui.js";
import { navigate } from "../router.js";
import * as history from "./history.js";
import * as result from "./result.js";

/** Draw a latest result or the processed request history. */
export async function render(parameter) {
  const holder = h("div", { class: "stack" });
  let cleanup = null;
  let selected = parameter === "history" ? "history" : "latest";

  /** Replace the content area with the selected results view. */
  async function show(name) {
    cleanup?.();
    cleanup = null;
    selected = name;
    holder.replaceChildren(h("p", { class: "muted" }, "Loading..."));
    const view = name === "history" ? await history.render() : await result.render();
    cleanup = view.cleanup ?? null;
    holder.replaceChildren(view.element);
  }

  await show(selected);
  const tabs = segmented("Results section",
    [["latest", "Latest result"], ["history", "Request history"]],
    selected, (name) => navigate(`results/${name}`));

  return {
    /** Stop any demonstration cleanup owned by the selected results view. */
    cleanup: () => cleanup?.(),
    element: h("div", { class: "stack" },
      pageHeader("Results", "Review the latest decision or find an earlier request."),
      card("Choose what to view", tabs),
      holder),
  };
}
