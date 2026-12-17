/* request.js - the guided 3-step form. All rules and messages come from the backend. */
import { openResult } from "../actions.js";
import { api } from "../api.js";
import { debounce, h, readable } from "../components/dom.js";
import { icon } from "../components/icons.js";
import { button, card, notice, pageHeader, pipelineStrip, slider, stageChip, toast, toggleSwitch, withBusy }
  from "../components/ui.js";
import { navigate } from "../router.js";
import { getState } from "../store.js";

const TYPE_TEXT = {
  Navigation_Only: ["map", "Find a route between two campus locations."],
  Eligibility_Check: ["check", "Check which campus rules apply."],
  Booking_or_Scheduling: ["csp", "Book a room or schedule a group viva."],
  Urgent_Service_Request: ["urgent", "Get a priority estimate and request a time slot."],
  Full_Service_Request: ["full", "Request a priority estimate, a time slot, and a route."],
};
const TYPE_LABELS = {
  Navigation_Only: "Find a route",
  Eligibility_Check: "Check a rule",
  Booking_or_Scheduling: "Book or schedule a service",
  Urgent_Service_Request: "Urgent help",
  Full_Service_Request: "Full service request",
};
const FIELD_COPY = {
  current_location: { label: "Starting location" },
  preferred_slot: { label: "Preferred time slot" },
  description_note: { label: "Additional details" },
  query: {
    label: "Question about the rules",
    help: "Choose an example or enter a question using the format shown.",
  },
  eligibility_claim: {
    label: "Do you believe you meet the requirements?",
    help: "This answer is used only to estimate priority. The rules independently check permission.",
  },
  severity: { label: "How serious is the issue?" },
  time_sensitivity: { label: "How soon is help needed?" },
  crowd_level: { label: "How busy is the location?" },
  route_guidance: {
    label: "Do you need route directions?",
    help: "For booking or urgent requests, choose yes to include route finding.",
  },
};
const QUERY_EXAMPLES = ["UsesLab(DrKhan, Lab1)", "Eligible(Ali, AI)", "Eligible(Sara, AI)"];
const STEP_NAMES = ["Who and what", "Details", "Review"];
const FIRST_STEP_FIELDS = ["name", "role", "request_type"];

/** Draw the request form. */
export async function render() {
  const { meta } = getState();
  const values = { role: meta.roles[0] };
  const touched = new Set();
  let step = 0;
  let check = { errors: {}, visible_fields: [], pipeline: [], request: {} };
  let checkNumber = 0;
  let wrappers = {};

  const stepList = h("ol", { class: "steps" });
  const body = h("div", { class: "stack" });
  const preview = h("div", { "aria-live": "polite" });
  const formCard = h("section", { class: "card" }, stepList, body);

  /** Return the form fields of the chosen request type. */
  const typeFields = () => meta.form_fields[values.request_type] ?? [];

  /** Return the names of the fields on the current step. */
  const stepFields = () => (step === 0 ? FIRST_STEP_FIELDS : typeFields().map((field) => field.name));

  /** Show backend messages and visible fields without redrawing (this keeps the focus). */
  function refresh() {
    Object.entries(wrappers).forEach(([name, { element, error, control }]) => {
      element.hidden = !FIRST_STEP_FIELDS.includes(name) && !check.visible_fields.includes(name);
      const message = touched.has(name) ? check.errors[name] ?? "" : "";
      error.textContent = message;
      control?.setAttribute("aria-invalid", String(Boolean(message)));
    });
    preview.replaceChildren(pipelineStrip(check.pipeline, { vertical: true, showState: Boolean(values.request_type) }));
  }

  /** Ask the backend to check the form. Older replies are ignored. */
  async function validate() {
    const thisCheck = ++checkNumber;
    const reply = await api.validate(values);
    if (thisCheck !== checkNumber) return false;
    const hidden = typeFields().map((field) => field.name)
      .filter((name) => name in values && !reply.visible_fields.includes(name));
    if (hidden.length) { // forget the answers of fields that are no longer shown
      hidden.forEach((name) => delete values[name]);
      return validate();
    }
    check = reply;
    refresh();
    return true;
  }

  /** Check the form after a short pause in typing. */
  const validateSoon = debounce(() => validate().catch((problem) => toast(problem.message, "danger")));

  /** Save one answer and check the form again. */
  function setValue(name, value) {
    values[name] = value;
    touched.add(name);
    validateSoon();
  }

  /** Wrap a control with its label, help text and error message. */
  function wrap(name, label, control, { help, group = false, required = true } = {}) {
    const error = h("span", { class: "field-error", id: `error-${name}`, role: "alert" });
    const text = [label, !required && h("span", { class: "muted" }, " (optional)")];
    const input = control.matches(".input") ? control : control.querySelector("input:not([type=checkbox])");
    input?.setAttribute("aria-describedby", error.id);
    const element = group
      ? h("fieldset", { class: "field" }, h("legend", { class: "field-label" }, text), control)
      : h("label", { class: "field" }, h("span", { class: "field-label" }, text), control);
    element.append(...[help && h("span", { class: "muted small" }, help), error].filter(Boolean));
    wrappers[name] = { element, error, control: input };
    return element;
  }

  /** Create a text input. */
  function textInput(name, properties = {}) {
    return h("input", { class: "input", type: "text", autocomplete: "off", value: values[name] ?? "", ...properties,
      onInput: (event) => setValue(name, event.target.value) });
  }

  /** Create a drop-down list with an empty first choice. */
  function dropdown(name, options) {
    return h("select", { class: "input", value: values[name] ?? "", onChange: (event) => setValue(name, event.target.value) },
      h("option", { value: "" }, "Choose one"), options.map((option) => h("option", { value: option }, readable(option))));
  }

  /** Create slot buttons. Clicking a selected slot clears it. */
  function slotPills(name) {
    const pills = meta.slots.map((slot) => h("button", { type: "button", class: "pill",
      "aria-pressed": String(values[name] === slot), onClick: () => {
        setValue(name, values[name] === slot ? "" : slot);
        pills.forEach((pill, index) => pill.setAttribute("aria-pressed", String(meta.slots[index] === values[name])));
      } }, `Slot ${slot}`));
    return h("div", { class: "row" }, pills);
  }

  /** Create the query box with examples that can be clicked. */
  function queryInput(name) {
    const input = textInput(name, { placeholder: QUERY_EXAMPLES[0] });
    return h("div", { class: "stack-small" },
      h("p", { class: "muted small" }, "Choose an example question, or enter your own."),
      input, h("div", { class: "row" }, QUERY_EXAMPLES.map((example) =>
      button(example, () => { input.value = example; setValue(name, example); }))));
  }

  /** Create the control for one backend field description. */
  function createField(field) {
    const { name, kind, label, help, required } = field;
    const copy = FIELD_COPY[name] ?? {};
    const displayLabel = copy.label ?? label;
    const displayHelp = copy.help ?? help;
    const builders = {
      /** Choose a category. */
      category: () => dropdown(name, meta.categories),
      /** Choose a campus location. */
      location: () => dropdown(name, meta.nodes),
      /** Choose a viva group. */
      group: () => dropdown(name, meta.groups),
      /** Choose a slot with buttons. */
      slot: () => slotPills(name),
      /** Choose a score with a slider. */
      score: () => slider(displayLabel, meta.score_range, values[name], (value) => setValue(name, value)),
      /** Turn an option on or off. */
      bool: () => toggleSwitch(displayLabel, values[name], (value) => setValue(name, value)),
      /** Write a logic query or use an example. */
      query: () => queryInput(name),
      /** Write a related name. */
      related: () => textInput(name),
      /** Write a longer note. */
      note: () => h("textarea", { class: "input", value: values[name] ?? "", onInput: (event) => setValue(name, event.target.value) }),
    };
    return wrap(name, displayLabel, builders[kind](), { help: displayHelp, required: required || kind === "bool",
      group: ["slot", "score", "bool", "query"].includes(kind) });
  }

  /** Choose a request type, clear the old details and set the starting values. */
  function chooseType(type) {
    Object.keys(values).filter((name) => !FIRST_STEP_FIELDS.includes(name)).forEach((name) => delete values[name]);
    values.request_type = type;
    meta.form_fields[type].forEach(({ name, kind, default: initial }) => {
      if (kind === "score") values[name] = Math.round((meta.score_range[0] + meta.score_range[1]) / 2);
      if (kind === "bool") values[name] = initial;
    });
    touched.clear();
    check = { ...check, pipeline: meta.pipelines[type] };
    refresh();
    validateSoon();
  }

  /** Create a card for one request type. */
  function typeCard(type) {
    const [iconName, text] = TYPE_TEXT[type];
    const radio = h("input", { type: "radio", name: "request_type", value: type, onChange: () => chooseType(type) });
    radio.checked = values.request_type === type;
    return h("label", { class: "type-card" }, radio, icon(iconName, 26), h("strong", {}, TYPE_LABELS[type] ?? readable(type)),
      h("span", { class: "muted small" }, text), h("span", { class: "row" },
        meta.pipelines[type].map((module) => stageChip(module)),
        meta.optional_search_types.includes(type) && stageChip("Search", " (optional)")));
  }

  /** Draw step 1: name, role and request type. */
  function drawFirstStep() {
    return [h("div", { class: "form-grid" }, wrap("name", "Name", textInput("name", { placeholder: "Ali" })),
      wrap("role", "Role", dropdown("role", meta.roles))),
    wrap("request_type", "Request type", h("div", { class: "type-cards" }, meta.request_types.map(typeCard)), { group: true })];
  }

  /** Draw step 3: the standard request and the original JSON. */
  function drawReview() {
    const rows = Object.entries(check.request).filter(([name]) => name in values && values[name] !== "");
    return [h("h2", {}, "Check your request"),
      h("div", { class: "table-wrap" }, h("table", {}, h("tbody", {}, rows.map(([name, value]) => h("tr", {},
        h("th", { scope: "row" }, FIELD_COPY[name]?.label ?? readable(name)), h("td", { class: "break" }, String(value))))))),
      h("details", {}, h("summary", {}, "Technical request details (JSON)"), h("pre", {}, JSON.stringify(check.request, null, 2))),
      notice("primary", "Submit processes this request now. The waiting list checks each request against the rules first, then uses priority estimates to order the requests that can be scheduled. A request ID is added when a request is processed.")];
  }

  /** Check this step with the backend and move on if it has no errors. */
  async function goNext(event) {
    const names = stepFields();
    const checked = await withBusy(event.currentTarget, validate);
    if (checked === null) return;
    names.forEach((name) => touched.add(name));
    refresh();
    const firstWrong = names.find((name) => check.errors[name]);
    if (firstWrong) {
      const { element } = wrappers[firstWrong];
      element.querySelector("input, select, textarea, button")?.focus();
      return;
    }
    step += 1;
    draw();
  }

  /** Send the finished request to the engine. */
  async function submit(event) {
    const result = await withBusy(event.currentTarget, () => api.request(values));
    if (result) openResult(result);
  }

  /** Add the finished request to the waiting list instead of processing it now. */
  async function addToQueue(event) {
    const reply = await withBusy(event.currentTarget, () => api.queueAdd(values));
    if (!reply) return;
    toast("The request was added to the waiting list.");
    navigate("queue");
  }

  /** Draw the current step. */
  function draw() {
    wrappers = {};
    stepList.replaceChildren(...STEP_NAMES.map((name, index) =>
      h("li", { "aria-current": index === step && "step" }, `${index + 1}. ${name}`)));
    const content = [drawFirstStep, () => [h("div", { class: "form-grid" }, typeFields().map(createField))], drawReview][step]();
    const actions = h("div", { class: "row between" },
      step > 0 ? button("Back", () => { step -= 1; draw(); }, { iconName: "previous" }) : h("span"),
      step < 2 ? button("Next", goNext, { kind: "primary", iconName: "next" })
        : h("div", { class: "row" }, button("Add to waiting list", addToQueue, { iconName: "queue" }),
          button("Submit request", submit, { kind: "primary", iconName: "check" })));
    body.replaceChildren(...content, actions);
    refresh();
  }

  draw();
  return { element: h("div", { class: "stack" },
    pageHeader("New request", "Choose what you need and answer a few questions. The system will show the checks and services required."),
    h("div", { class: "grid-wide" }, formCard,
      card("Steps in this request", h("p", { class: "muted small" }, "These are the steps the system will take."), preview))) };
}
