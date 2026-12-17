/* router.js - hash-based page navigation (for example #/result/3). */
import { errorCard, skeleton } from "./components/ui.js";

let cleanup = null;
let visit = 0;

/** Split the address into a page name and an optional parameter. */
export function currentRoute() {
  const [page, parameter] = location.hash.replace(/^#\/?/, "").split("/");
  return { page: page || "dashboard", parameter };
}

/** Open a page, for example navigate("result/3"). */
export function navigate(path) {
  if (location.hash === `#/${path}`) window.dispatchEvent(new HashChangeEvent("hashchange"));
  else location.hash = `#/${path}`;
}

/** Draw the current page. A slow page is dropped if the user has already moved on. */
async function showPage(pages, container, onChange) {
  const thisVisit = ++visit;
  const { page, parameter } = currentRoute();
  const name = pages[page] ? page : "dashboard";
  cleanup?.();
  cleanup = null;
  onChange(name);
  container.replaceChildren(skeleton());
  window.scrollTo(0, 0);
  try {
    const view = await pages[name].render(parameter);
    if (thisVisit !== visit) {
      view.cleanup?.();
      return;
    }
    cleanup = view.cleanup ?? null;
    container.replaceChildren(view.element);
    document.title = `${pages[name].title} - Smart Campus AI`;
  } catch (problem) {
    if (thisVisit === visit) {
      container.replaceChildren(errorCard(problem, () => showPage(pages, container, onChange)));
    }
  }
}

/** Start the router and draw the first page. */
export function startRouter(pages, container, onChange) {
  window.addEventListener("hashchange", async () => {
    await showPage(pages, container, onChange);
    container.focus({ preventScroll: true });
  });
  return showPage(pages, container, onChange);
}
