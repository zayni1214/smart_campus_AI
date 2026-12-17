/* actions.js - request actions that are shared by several pages. */
import { api } from "./api.js";
import { withBusy } from "./components/ui.js";
import { navigate } from "./router.js";
import { setState } from "./store.js";

/** Remember a finished request and open its result page. */
export function openResult(result) {
  setState({ lastResult: result });
  navigate(`result/${result.history_id}`);
}

/** Run a demo scenario and open its result. */
export async function runScenario(id, buttonElement) {
  const result = await withBusy(buttonElement, () => api.scenario(id));
  if (result) openResult(result);
}

/** Return a saved result by its history number, or the newest result. */
export async function findResult(historyId, lastResult) {
  if (lastResult && (!historyId || String(lastResult.history_id) === historyId)) return lastResult;
  const { items } = await api.history();
  const item = historyId ? items.find((entry) => String(entry.history_id) === historyId) : items[0];
  return item ? { ...item.result, history_id: item.history_id } : null;
}
