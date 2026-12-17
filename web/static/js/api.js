/* api.js - the only file that talks to the server. */

/** An error that carries the stage and message sent by the API. */
export class ApiError extends Error {
  /** Store the stage, the message and any messages for single fields. */
  constructor(stage, message, errors = {}) {
    super(message);
    this.stage = stage;
    this.errors = errors;
  }
}

/** Send one request; return its JSON or throw an ApiError with a friendly message. */
async function send(path, options) {
  let reply;
  try {
    reply = await fetch(path, options);
  } catch {
    throw new ApiError("Connection", "The server cannot be reached. Start it with: python -m web.app");
  }
  const data = await reply.json().catch(() => ({}));
  if (!reply.ok) {
    throw new ApiError(data.stage ?? "Server", data.message ?? "Something went wrong.", data.errors);
  }
  return data;
}

/** Send a GET request. */
const get = (path) => send(path);

/** Send a POST request with a JSON body. */
const post = (path, body = {}) => send(path, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

/** Every API call that the UI uses. */
export const api = {
  /** Load the form descriptions, pipelines and demo scenarios. */
  meta: () => get("/api/meta"),
  /** Check the form with the backend's rules. */
  validate: (fields) => post("/api/validate", fields),
  /** Process one request. */
  request: (fields) => post("/api/request", fields),
  /** Run one demo scenario. */
  scenario: (id) => post("/api/request", { scenario_id: id }),
  /** Load the saved results and counters. */
  history: () => get("/api/history"),
  /** Change the graph type for new requests. */
  settings: (graphType) => post("/api/settings", { graph_type: graphType }),
  /** Load the campus map for one graph type. */
  graph: (graphType) => get(`/api/graph${graphType ? `?graph_type=${encodeURIComponent(graphType)}` : ""}`),
  /** Run one search algorithm or the official policy. */
  searchRun: (body) => post("/api/search/run", body),
  /** Compare all algorithms for one graph type. */
  searchCompare: (body) => post("/api/search/compare", body),
  /** Load the rooms, bookings and viva constraints. */
  cspState: () => get("/api/csp/state"),
  /** Solve the group timetable with the chosen techniques. */
  solveGroups: (options) => post("/api/csp/solve-groups", options),
  /** Restore the seeded bookings. */
  resetBookings: () => post("/api/csp/reset"),
  /** Load the waiting list. */
  queue: () => get("/api/queue"),
  /** Check a request and add it to the waiting list. */
  queueAdd: (fields) => post("/api/queue/add", fields),
  /** Remove one request from the waiting list. */
  queueRemove: (queueId) => post("/api/queue/remove", { queue_id: queueId }),
  /** Schedule the whole waiting list by MLP priority. */
  queueProcess: () => post("/api/queue/process"),
  /** Run the priority demo on separate bookings. */
  queueDemo: () => post("/api/queue/demo"),
  /** Load the ANN training report. */
  annReport: () => get("/api/ann/report"),
  /** Predict a priority without processing a request. */
  predict: (fields) => post("/api/ann/predict", fields),
};
