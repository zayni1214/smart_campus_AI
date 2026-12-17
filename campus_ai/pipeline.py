"""
pipeline.py   (shared integration layer)

The orchestrator. The CLI, the web API, the demos and the tests all call
process_request, so every front end gives identical results.

Preprocessing -> Router -> selected modules -> (Rejected/Explain) -> Final Response

Input: raw form values and optional settings.
Output: the response, preprocessing, router and module outputs, trace and rejection.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Any, Optional

from campus_ai import config
from campus_ai.ann import explain_features
from campus_ai.csp import DEFAULT_TABLE, BookingTable, priority_order, schedule
from campus_ai.logic import answer_query, check_permission
from campus_ai.preprocessing import ValidationError, choose_request_id, preprocess
from campus_ai.response import Rejection, build_final_response, build_rejection
from campus_ai.router import (UnsupportedRequestTypeError, expected_outputs, route_request,
                              select_pipeline)
from campus_ai.schemas import (CSP_OUTPUT_TEMPLATE, LOGIC_OUTPUT_TEMPLATE,
                               SEARCH_OUTPUT_TEMPLATE)
from campus_ai.search import CampusGraph, SearchError, find_route
from campus_ai.trace import (DECISION, FINAL, GUIDANCE, PREPROCESSING, REJECTED, ROUTER, USER,
                             Trace)

# Bookings are shared, so only one request may be processed at a time.
PIPELINE_LOCK = threading.RLock()


@dataclass(frozen=True)
class PipelineOptions:
    """Settings that are not part of the user's form."""

    graph_type: str = config.DEFAULT_GRAPH_TYPE
    use_heuristic: bool = True
    request_id: Optional[str] = None          # set only by scripted demos
    graph: Optional[CampusGraph] = None       # custom map for tests
    bookings: Optional[BookingTable] = None   # separate bookings for demos and tests


class _RequestRun:
    """The state of one request while it moves through the pipeline."""

    def __init__(self, raw_fields: Any, options: PipelineOptions) -> None:
        """Prepare an empty run with its own ID and trace."""
        self.raw_fields = raw_fields
        self.options = options
        self.table = options.bookings if options.bookings is not None else DEFAULT_TABLE
        self.request_id = choose_request_id(options.request_id)
        self.trace = Trace()
        self.prepared: dict[str, Any] = {}
        self.router: dict[str, Any] = {}
        self.outputs: dict[str, dict[str, Any]] = {}
        self.rejection: Optional[Rejection] = None

    @property
    def request_type(self) -> str:
        """Return the validated request type, or an empty string."""
        return self.prepared["request"]["request_type"] if self.prepared else ""

    @property
    def priority(self) -> Optional[str]:
        """Return the MLP priority, or None if the ANN did not run."""
        return self.outputs.get(config.ANN, {}).get("final_priority")

    @property
    def csp_job(self) -> Optional[dict[str, Any]]:
        """Return the job that is waiting for CSP, or None if there is none."""
        return self.prepared["module_inputs"]["csp"] if self.needs(config.CSP) else None

    def _distance_note(self) -> str:
        """Say how the ANN's distance was calculated, or return an empty text."""
        ann_input = self.prepared.get("module_inputs", {}).get("ann")
        if not ann_input:
            return ""
        distance = ann_input["distance_calculation"]
        return (f" The ANN distance to {distance['destination']} is {distance['cost']} "
                f"(algorithm: {distance['algorithm']}). This is not route guidance.")

    def needs(self, module: str) -> bool:
        """Return True if the module is selected and nothing has been rejected."""
        return self.rejection is None and module in self.router.get("selected_pipeline", [])

    def reject(self, module: str, reason: str) -> None:
        """Stop the request and create its Rejected/Explain object."""
        self.rejection = build_rejection(module, reason)

    # ------------------------------------------------ stages before CSP

    def run_until_allowed(self) -> None:
        """Run preprocessing, the router, the ANN and the Logic/KB gatekeeper."""
        self._preprocess()
        if self.rejection is None:
            self._route()
        if self.needs(config.ANN):
            self._predict_priority()
        if self.needs(config.LOGIC):
            self._check_logic()

    def _preprocess(self) -> None:
        """Clean the form and build the standard request (rejection stage A)."""
        self.trace.add(USER, detail="Structured form received.")
        self.trace.hand_off(USER, PREPROCESSING, "structured form input")
        try:
            with self.trace.stage(PREPROCESSING) as entry:
                self.prepared = preprocess(self.raw_fields, self.request_id)
                entry["detail"] = ("Fields validated and the standard request built."
                                   + self._distance_note())
        except ValidationError as problem:
            self.reject(PREPROCESSING, str(problem))
            return
        self.trace.hand_off(PREPROCESSING, ROUTER, "standard request",
                            self.prepared["request"])

    def _route(self) -> None:
        """Let the router choose the pipeline and pass it to the request-type box."""
        try:
            with self.trace.stage(ROUTER) as entry:
                self.router = route_request(self.prepared["request"],
                                            self.prepared["route_guidance"])
                pipeline = self.router["selected_pipeline"]
                entry["detail"] = "Selected pipeline: " + ", ".join(pipeline)
                entry["expected_outputs"] = expected_outputs(pipeline)
        except UnsupportedRequestTypeError as problem:
            self.reject(ROUTER, str(problem))
            return
        self.trace.hand_off(ROUTER, self.request_type, "pipeline decision", self.router)
        self.trace.add(self.request_type, detail="Request type chosen by the user.")
        labels = {config.ANN: "priority features", config.SEARCH: "source + destination provided",
                  config.LOGIC: ("query / facts" if self.request_type == config.ELIGIBILITY
                                 else "request validation")}
        self.trace.hand_off(self.request_type, pipeline[0], labels[pipeline[0]])

    def _predict_priority(self) -> None:
        """Predict the priority only. Nothing here can approve or reject."""
        with self.trace.stage(config.ANN) as entry:
            features = self.prepared["module_inputs"]["ann"]["features"]
            result = explain_features(features)
            self.outputs[config.ANN] = {**result["priority"], "details": result["details"]}
            entry["detail"] = f"Predicted priority: {self.priority}."
        # The diagram passes the priority along, but the gatekeeper does not read it.
        self.trace.hand_off(config.ANN, config.LOGIC, "priority level", self.priority)
        self.trace.hand_off(config.ANN, FINAL, "priority summary", result["priority"])

    def _check_logic(self) -> None:
        """Answer an eligibility query or act as the gatekeeper (rejection stage B)."""
        request = self.prepared["request"]
        is_query = self.request_type == config.ELIGIBILITY
        with self.trace.stage(config.LOGIC) as entry:
            queries = self.prepared["module_inputs"]["logic"]
            output = (answer_query(queries["query"]) if is_query
                      else check_permission(request, queries))
            self.outputs[config.LOGIC] = output
            entry["detail"] = output["sentence"] if is_query else output["explanation"]
        if is_query:
            self.trace.hand_off(config.LOGIC, FINAL, "query result only", output["entailed"])
            return
        allowed = output["allowed"]
        self.trace.hand_off(config.LOGIC, DECISION, "validation result", allowed)
        self.trace.hand_off(config.LOGIC, FINAL, "status / explanation",
                            {name: output[name] for name in LOGIC_OUTPUT_TEMPLATE})
        self.trace.add(DECISION, detail="Yes: allowed." if allowed else "No: not allowed.")
        if allowed:
            job = self.prepared["module_inputs"]["csp"]
            job["priority"] = self.priority  # used to order waiting jobs
            self.trace.hand_off(DECISION, config.CSP, "Yes", job)
        else:
            self.trace.hand_off(DECISION, REJECTED, "No")
            self.reject(config.LOGIC, output["explanation"])

    # ------------------------------------------------ CSP and Search

    def run_from_csp(self) -> None:
        """Run CSP and Search; undo the booking if the request does not succeed."""
        saved = self.table.snapshot()
        try:
            if self.needs(config.CSP):
                self._schedule()
            if self.needs(config.SEARCH):
                self._search()
        except Exception:
            self.table.restore(saved)
            raise
        if self.rejection and config.CSP in self.outputs:
            self.table.restore(saved)

    def _schedule(self) -> None:
        """Find a conflict-free assignment (rejection stage C)."""
        with self.trace.stage(config.CSP) as entry:
            output = schedule(self.csp_job, self.table)
            self.outputs[config.CSP] = output
            entry["detail"] = output["notes"]
            if output["decision"] == "rejected":
                entry["status"] = "failed"
        if output["decision"] == "rejected":
            self.reject(config.CSP, output["notes"])
            return
        self.trace.hand_off(config.CSP, FINAL, "assignment summary",
                            {name: output[name] for name in CSP_OUTPUT_TEMPLATE})
        self._hand_assignment_to_search(output["destination"])

    def _hand_assignment_to_search(self, destination: str) -> None:
        """Follow the diagram's direct arrow or its 'Route guidance needed?' decision."""
        wants_route = self.needs(config.SEARCH)
        if wants_route:
            self.prepared["module_inputs"]["search"]["destination"] = destination
        if self.request_type == config.FULL_SERVICE:
            self.trace.hand_off(config.CSP, config.SEARCH, "assigned destination", destination)
            return
        self.trace.hand_off(config.CSP, GUIDANCE, "assignment ready")
        self.trace.add(GUIDANCE, detail="Yes: find a route." if wants_route
                       else "No: assignment only.")
        if wants_route:
            self.trace.hand_off(GUIDANCE, config.SEARCH, "Yes: assigned destination",
                                destination)
        else:
            self.trace.hand_off(GUIDANCE, FINAL, "No: assignment only")

    def _search(self) -> None:
        """Find the one operational route (rejection stage D)."""
        target = self.prepared["module_inputs"]["search"]
        try:
            with self.trace.stage(config.SEARCH) as entry:
                output = find_route(target["source"], target["destination"],
                                    self.options.graph_type, self.options.use_heuristic,
                                    self.options.graph)
                self.outputs[config.SEARCH] = output
                entry["detail"] = (f"{output['algorithm_used']} found a route "
                                   f"with cost {output['cost']}.")
        except SearchError as problem:
            self.reject(config.SEARCH, str(problem))
            return
        self.trace.hand_off(config.SEARCH, FINAL, "route result",
                            {name: output[name] for name in SEARCH_OUTPUT_TEMPLATE})

    # ------------------------------------------------ result

    def finish(self) -> dict[str, Any]:
        """Build the final response and return it with everything that happened."""
        if self.rejection:
            self._record_rejection()
        self._record_skipped()
        with self.trace.stage(FINAL) as entry:
            response = build_final_response(self.request_id, self.request_type,
                                            self.outputs, self.rejection)
            entry["detail"] = response["message"]
        return {"response": response, "preprocessing": self.prepared, "router": self.router,
                "module_outputs": self.outputs, "trace": self.trace.ordered(),
                "rejection": self.rejection.to_dict() if self.rejection else None}

    def _record_rejection(self) -> None:
        """Add the Rejected/Explain stage and the arrows around it."""
        rejection = self.rejection
        if rejection.module != config.LOGIC:  # Logic/KB already goes through the decision
            self.trace.hand_off(rejection.module, REJECTED, "failure detected",
                                rejection.reason)
        self.trace.add(REJECTED, detail=f"Stage {rejection.stage}: {rejection.reason}")
        self.trace.hand_off(REJECTED, FINAL, "decision / reason", rejection.reason)

    def _record_skipped(self) -> None:
        """Explain why each module that did not run was skipped."""
        selected = self.router.get("selected_pipeline", [])
        for module in (ROUTER, config.ANN, config.LOGIC, config.CSP, config.SEARCH):
            if self.trace.has(module):
                continue
            if self.rejection and (module in selected or not self.router):
                reason = f"The request was rejected at stage {self.rejection.stage}."
            elif module in select_pipeline(self.request_type, True):
                reason = "Route guidance was not requested."
            else:
                reason = f"{self.request_type} does not need this module."
            if module == config.SEARCH:
                reason += self._distance_note()
            self.trace.add(module, "skipped", reason)


def process_request(raw_fields: Any,
                    options: Optional[PipelineOptions] = None) -> dict[str, Any]:
    """
    Process one request from raw form values to the final response.
    Output: response, preprocessing, router, module_outputs, trace and rejection.
    User mistakes never raise an error; they produce a rejected response.
    """
    with PIPELINE_LOCK:
        run = _RequestRun(raw_fields, options or PipelineOptions())
        run.run_until_allowed()
        run.run_from_csp()
        return run.finish()


def process_batch(raw_requests: list[Any],
                  options: Optional[PipelineOptions] = None) -> list[dict[str, Any]]:
    """
    Process a waiting list of competing requests.
    Every request first passes its own checks, so Logic/KB always runs before CSP.
    CSP then serves the allowed requests by MLP priority: highest first, and arrival
    order for ties. Confirmed bookings never move. If something unexpected fails,
    every booking made for this list is undone.
    Output: the results in arrival order. processing_position is the place in the
    CSP order, or None if the request did not reach CSP.
    """
    settings = options or PipelineOptions()
    with PIPELINE_LOCK:
        table = settings.bookings if settings.bookings is not None else DEFAULT_TABLE
        saved = table.snapshot()
        try:
            runs = [_RequestRun(raw, settings) for raw in raw_requests]
            for run in runs:
                run.run_until_allowed()
            order = priority_order([run.csp_job for run in runs])
            others = [index for index in range(len(runs)) if index not in order]
            for index in [*order, *others]:
                runs[index].run_from_csp()
            return [{**run.finish(), "processing_position":
                     order.index(index) + 1 if index in order else None}
                    for index, run in enumerate(runs)]
        except Exception:
            table.restore(saved)
            raise


def summarize_batch(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Summarize a processed waiting list for the CLI, the demo and the web UI.
    Input: the results of process_batch.
    Output: one row for each request. Requests that reached CSP come first, in the
    order they were served. `arrival` is the request's place in the waiting list.
    """
    rows = []
    for arrival, result in enumerate(results, 1):
        request, response = result["preprocessing"].get("request", {}), result["response"]
        rows.append({
            "position": result["processing_position"], "arrival": arrival,
            "request_id": response["request_id"], "name": request.get("name", ""),
            "request_type": request.get("request_type", ""),
            "priority": response["priority"].get("final_priority"),
            "decision": response["decision"], "room": response["assignment"].get("room"),
            "slot": response["assignment"].get("slot"), "message": response["message"]})
    return sorted(rows, key=lambda row: (row["position"] is None, row["position"] or 0))
