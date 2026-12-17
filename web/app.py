"""
app.py   (shared integration layer)

A small JSON API and static file server for the web UI. Every endpoint calls
the same engine functions as the CLI, so no AI or business logic lives here.
Run with:  python -m web.app   then open http://127.0.0.1:8000
"""
from __future__ import annotations

import argparse
import itertools
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from flask import Flask, Response, jsonify, request
from werkzeug.exceptions import HTTPException

from campus_ai import config
from campus_ai.ann import explain_features, extract_features, load_models
from campus_ai.csp import (DEFAULT_TABLE, SolverOptions, load_csp_config, reset_bookings,
                           solve_groups)
from campus_ai.demo_scenarios import SCENARIOS, run_priority_demo, run_scenario
from campus_ai.logic import (answer_query, load_knowledge_base, pl_forward_chain,
                             truth_table_entails)
from campus_ai.pipeline import (PIPELINE_LOCK, PipelineOptions, process_batch,
                                process_request, summarize_batch)
from campus_ai.preprocessing import ValidationError, check_fields, field_applies
from campus_ai.preprocessing.request_builder import calculate_distance
from campus_ai.router import module_flags, select_pipeline
from campus_ai.schemas import REQUEST_TEMPLATE, build_from_template
from campus_ai.search import (ALGORITHMS, GRAPH_FAMILIES, compare_algorithms, find_route,
                              load_graph, run_algorithm, select_algorithm)

MAX_HISTORY = 500
MAX_QUEUE = 20
MAX_BODY_BYTES = 64 * 1024


@dataclass
class ServerState:
    """What the server remembers while it runs: graph type, history and waiting list."""

    graph_type: str = config.DEFAULT_GRAPH_TYPE
    history: list[dict[str, Any]] = field(default_factory=list)
    numbers: Any = field(default_factory=lambda: itertools.count(1))
    queue: list[dict[str, Any]] = field(default_factory=list)
    queue_numbers: Any = field(default_factory=lambda: itertools.count(1))

    def remember(self, result: dict[str, Any], fields: dict[str, Any]) -> dict[str, Any]:
        """Save one result in the history and return the saved entry."""
        standard = result["preprocessing"].get("request", {})
        entry = {"history_id": next(self.numbers),
                 "time": datetime.now().isoformat(timespec="seconds"),
                 "name": standard.get("name") or str(fields.get("name") or ""),
                 "request_type": (standard.get("request_type")
                                  or str(fields.get("request_type") or "")),
                 "decision": result["response"]["decision"], "result": result}
        self.history = [*self.history, entry][-MAX_HISTORY:]
        return entry


def read_body() -> dict[str, Any]:
    """Return the JSON object sent by the browser; raises ValueError otherwise."""
    body = request.get_json()
    if not isinstance(body, dict):
        raise ValueError("The request body must be a JSON object.")
    return body


def read_text(body: dict[str, Any], name: str, default: str = "") -> str:
    """Return one text value from the body; raises ValueError for another type."""
    value = body.get(name, default)
    if not isinstance(value, str):
        raise ValueError(f"{name} must be text.")
    return value


def clean_places(body: dict[str, Any]) -> tuple[str, str]:
    """Use preprocessing to clean a source and a destination."""
    clean, errors = check_fields({
        "name": "Guest", "role": "student", "request_type": config.NAVIGATION,
        "current_location": body.get("source"), "destination": body.get("destination")})
    if errors:
        raise ValidationError(errors)
    return clean["current_location"], clean["destination"]


def register_request_routes(app: Flask, state: ServerState) -> None:
    """Add the endpoints for metadata, requests, history and settings."""

    @app.get("/api/meta")
    def get_meta() -> Response:
        """Return the vocabularies, form descriptions, pipelines and demo scenarios."""
        return jsonify(
            roles=config.ROLES, request_types=config.REQUEST_TYPES,
            categories=config.CATEGORIES, nodes=config.CAMPUS_NODES, slots=config.SLOTS,
            groups=config.GROUPS, score_range=[config.SCORE_MIN, config.SCORE_MAX],
            form_fields=config.FORM_FIELDS, feature_order=config.FEATURE_ORDER,
            optional_search_types=sorted(config.OPTIONAL_SEARCH_TYPES),
            algorithms=list(ALGORITHMS), graph_families=GRAPH_FAMILIES,
            graph_types=config.GRAPH_TYPES, graph_type=state.graph_type,
            pipelines={kind: select_pipeline(kind) for kind in config.REQUEST_TYPES},
            scenarios=[{key: item[key] for key in ("id", "title", "summary")}
                       for item in SCENARIOS])

    @app.post("/api/validate")
    def post_validate() -> Response:
        """
        Check a partly or fully completed form using the backend's own rules.
        Output: the errors, the visible fields and the pipeline preview.
        """
        fields = read_body()
        if any(isinstance(value, (dict, list)) for value in fields.values()):
            raise ValueError("Every form field must be a single value.")
        clean, errors = check_fields(fields)
        kind = clean.get("request_type")
        visible = [item["name"] for item in config.FORM_FIELDS.get(kind, [])
                   if field_applies(item, clean)]
        pipeline = select_pipeline(kind, clean.get("route_guidance", False)) if kind else []
        standard = {name: value for name, value in clean.items() if name in REQUEST_TEMPLATE}
        preview = build_from_template(REQUEST_TEMPLATE, **standard)
        if "eligibility_claim" in visible and "eligibility_claim" not in clean:
            preview["eligibility_claim"] = True
        return jsonify(errors=errors, visible_fields=visible, pipeline=pipeline,
                       request={**preview, **module_flags(pipeline)})

    @app.post("/api/request")
    def post_request() -> Response:
        """Process form fields, or run a demo scenario if scenario_id is given."""
        body = read_body()
        options = PipelineOptions(graph_type=state.graph_type)
        if "scenario_id" in body:
            result = run_scenario(read_text(body, "scenario_id"), options)
        else:
            result = process_request(body, options)
        with PIPELINE_LOCK:
            entry = state.remember(result, body)
        return jsonify({**result, "history_id": entry["history_id"]})

    @app.get("/api/history")
    def get_history() -> Response:
        """Return all saved results (newest first) and the dashboard counters."""
        items = list(reversed(state.history))
        rejected = sum(1 for item in items if item["decision"] == "rejected")
        accepted = sum(1 for item in items if item["decision"] == "accepted")
        return jsonify(items=items, counters={
            "processed": len(items), "accepted": accepted, "rejected": rejected,
            "answered_or_completed": len(items) - accepted - rejected})

    @app.post("/api/settings")
    def post_settings() -> Response:
        """Change the graph type used for new requests."""
        graph_type = read_text(read_body(), "graph_type")
        select_algorithm(graph_type, True)  # raises ValueError for an unknown type
        state.graph_type = graph_type
        return jsonify(graph_type=state.graph_type)


def register_queue_routes(app: Flask, state: ServerState) -> None:
    """Add the endpoints for the waiting list, which is scheduled by MLP priority."""

    def remember_batch(results: list[dict[str, Any]],
                       requests: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Save a processed list in the history; return its summary with links to it."""
        entries = [state.remember(result, fields)
                   for result, fields in zip(results, requests)]
        return [{**row, "history_id": entries[row["arrival"] - 1]["history_id"]}
                for row in summarize_batch(results)]

    @app.get("/api/queue")
    def get_queue() -> Response:
        """Return the waiting requests in the order they were added."""
        return jsonify(items=state.queue, limit=MAX_QUEUE)

    @app.post("/api/queue/add")
    def post_queue_add() -> Response:
        """Check the form and add it to the waiting list. Nothing is processed yet."""
        fields = read_body()
        if any(isinstance(value, (dict, list)) for value in fields.values()):
            raise ValueError("Every form field must be a single value.")
        clean, errors = check_fields(fields)
        if errors:
            raise ValidationError(errors)
        with PIPELINE_LOCK:
            if len(state.queue) >= MAX_QUEUE:
                raise ValueError(f"The waiting list is full ({MAX_QUEUE} requests). "
                                 "Process it first.")
            state.queue = [*state.queue,
                           {"queue_id": next(state.queue_numbers), "fields": clean}]
            return jsonify(items=state.queue, limit=MAX_QUEUE)

    @app.post("/api/queue/remove")
    def post_queue_remove() -> Response:
        """Remove one waiting request."""
        queue_id = read_body().get("queue_id")
        with PIPELINE_LOCK:
            kept = [item for item in state.queue if item["queue_id"] != queue_id]
            if len(kept) == len(state.queue):
                raise ValueError("This request is no longer in the waiting list.")
            state.queue = kept
            return jsonify(items=state.queue, limit=MAX_QUEUE)

    @app.post("/api/queue/process")
    def post_queue_process() -> Response:
        """Process the whole list. It is emptied only after everything has succeeded."""
        read_body()
        with PIPELINE_LOCK:
            if not state.queue:
                raise ValueError("The waiting list is empty.")
            requests = [item["fields"] for item in state.queue]
            results = process_batch(requests, PipelineOptions(graph_type=state.graph_type))
            state.queue = []
            return jsonify(rows=remember_batch(results, requests))

    @app.post("/api/queue/demo")
    def post_queue_demo() -> Response:
        """Run the priority demo without using the real bookings or waiting list."""
        read_body()
        results = run_priority_demo(PipelineOptions(graph_type=state.graph_type))
        with PIPELINE_LOCK:
            return jsonify(rows=remember_batch(results, [{} for _ in results]))


def register_search_routes(app: Flask, state: ServerState) -> None:
    """Add the endpoints for the map and the search algorithms."""

    @app.get("/api/graph")
    def get_graph() -> Response:
        """Return the map's coordinates and the weights of the chosen graph type."""
        graph = load_graph(request.args.get("graph_type", state.graph_type))
        return jsonify(graph_type=graph.graph_type, nodes=graph.nodes, edges=graph.edges)

    @app.post("/api/search/run")
    def post_search_run() -> Response:
        """Run one named algorithm, or the policy's choice if none is named."""
        body = read_body()
        source, destination = clean_places(body)
        name = read_text(body, "algorithm")
        if name:
            graph_type = read_text(body, "graph_type") or None
            return jsonify(run_algorithm(name, source, destination, graph_type))
        graph_type = read_text(body, "graph_type", state.graph_type)
        return jsonify(find_route(source, destination, graph_type))

    @app.post("/api/search/compare")
    def post_search_compare() -> Response:
        """Compare every algorithm that applies to a graph type."""
        body = read_body()
        source, destination = clean_places(body)
        return jsonify(compare_algorithms(source, destination,
                                          read_text(body, "graph_type", state.graph_type)))


def register_logic_routes(app: Flask) -> None:
    """Add the endpoints for the knowledge base."""

    @app.get("/api/kb")
    def get_kb() -> Response:
        """Return the facts, rules, forward-chaining result and PL symbols."""
        kb = load_knowledge_base()
        symbols = sorted({s for c in kb.clauses for s in (*c.premises, c.conclusion)})
        return jsonify(
            facts=kb.data["facts"],
            rules=[{"name": rule.name, "text": str(rule), "source": raw["source"]}
                   for rule, raw in zip(kb.rules, kb.data["rules"])],
            closure=kb.closure(), propositional_symbols=symbols,
            propositional_rules=[{"name": c.name, "text": str(c)} for c in kb.clauses])

    @app.post("/api/logic/query")
    def post_logic_query() -> Response:
        """Prove an FOL query, or a PL symbol if a list of true symbols is given."""
        body = read_body()
        query = read_text(body, "query").strip()
        if "symbols" not in body:
            return jsonify(answer_query(query))
        clauses = load_knowledge_base().clauses
        known = {s for c in clauses for s in (*c.premises, c.conclusion)}
        facts = body["symbols"]
        if (not isinstance(facts, list) or query not in known
                or any(not isinstance(s, str) or s not in known for s in facts)):
            raise ValueError("Choose the propositional symbols from the list.")
        derived, trace = pl_forward_chain(clauses, facts)
        entailed, models = truth_table_entails(clauses, facts, query)
        return jsonify(query=query, forward_chaining=query in derived, trace=trace,
                       derived=sorted(derived - set(facts)), truth_table=entailed,
                       models_checked=models)


def register_csp_routes(app: Flask) -> None:
    """Add the endpoints for bookings and the group viva problem."""

    @app.get("/api/csp/state")
    def get_csp_state() -> Response:
        """Return rooms, bookings, confirmed groups and the viva constraints."""
        settings = load_csp_config()
        with PIPELINE_LOCK:
            bookings, group_slots = DEFAULT_TABLE.snapshot(), DEFAULT_TABLE.group_slots
        members = {group: load_knowledge_base().group_members(group)
                   for group in settings["viva_problem"]["groups"]}
        return jsonify(slots=settings["slots"], rooms=settings["rooms"], bookings=bookings,
                       viva_problem=settings["viva_problem"], group_slots=group_slots,
                       group_members=members)

    @app.post("/api/csp/solve-groups")
    def post_solve_groups() -> Response:
        """Solve the viva timetable with the chosen techniques."""
        body = read_body()
        names = ("mrv", "degree", "lcv", "forward_checking")
        if any(not isinstance(body.get(name, True), bool) for name in names):
            raise ValueError("Each technique must be true or false.")
        result = solve_groups(SolverOptions(**{name: body.get(name, True) for name in names}))
        return jsonify(assignment=result.assignment, steps=result.steps,
                       statistics=result.statistics())

    @app.post("/api/csp/reset")
    def post_csp_reset() -> Response:
        """Restore the seeded bookings."""
        read_body()
        with PIPELINE_LOCK:
            reset_bookings()
        return jsonify(message="Bookings were reset to the seeded state.")


def register_ann_routes(app: Flask) -> None:
    """Add the endpoints for the training report and live predictions."""

    @app.get("/api/ann/report")
    def get_ann_report() -> Response:
        """Return the saved training report."""
        return jsonify(load_models()[2])

    @app.post("/api/ann/predict")
    def post_ann_predict() -> Response:
        """Predict a priority for the ANN Lab. Nothing is approved or booked."""
        fields = {**read_body(), "name": "Guest", "request_type": config.URGENT}
        if any(isinstance(value, (dict, list)) for value in fields.values()):
            raise ValueError("Every form field must be a single value.")
        clean, errors = check_fields(fields)
        if errors:
            raise ValidationError(errors)
        clean.setdefault("eligibility_claim", True)
        standard = build_from_template(REQUEST_TEMPLATE, **{
            name: value for name, value in clean.items() if name in REQUEST_TEMPLATE})
        distance = calculate_distance(clean["current_location"], clean["category"])
        return jsonify(explain_features(extract_features(standard, distance["cost"])))


def register_error_handlers(app: Flask) -> None:
    """Return every API error as JSON with a stage and a message."""

    @app.errorhandler(ValidationError)
    def handle_validation(problem: ValidationError) -> tuple[Response, int]:
        """Report illegal form values together with their field names."""
        return jsonify(stage="A", message=str(problem), errors=problem.errors), 400

    @app.errorhandler(ValueError)
    def handle_value_error(problem: ValueError) -> tuple[Response, int]:
        """Report any other invalid input."""
        return jsonify(stage="API", message=str(problem)), 400

    @app.errorhandler(HTTPException)
    def handle_http_error(problem: HTTPException) -> tuple[Response, int]:
        """Report problems such as an unknown address or a body that is not JSON."""
        return jsonify(stage="API", message=problem.description), problem.code or 500

    @app.errorhandler(Exception)
    def handle_unexpected(problem: Exception) -> tuple[Response, int]:
        """Log an unexpected error without showing its details to the user."""
        app.logger.exception("Unexpected error", exc_info=problem)
        return jsonify(stage="Server", message="Something unexpected went wrong."), 500


def create_app() -> Flask:
    """Create the web application with its own history and settings."""
    app = Flask(__name__, static_folder="static", static_url_path="/static")
    app.config["MAX_CONTENT_LENGTH"] = MAX_BODY_BYTES
    app.json.sort_keys = False  # keep the standard field order
    state = ServerState()

    @app.get("/")
    def get_index() -> Response:
        """Serve the single-page web UI."""
        return app.send_static_file("index.html")

    @app.after_request
    def add_headers(response: Response) -> Response:
        """Allow only local resources, which also guarantees that the UI works offline."""
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-cache"
        return response

    register_request_routes(app, state)
    register_queue_routes(app, state)
    register_search_routes(app, state)
    register_logic_routes(app)
    register_csp_routes(app)
    register_ann_routes(app)
    register_error_handlers(app)
    return app


def main() -> None:
    """Start the server on this computer only."""
    parser = argparse.ArgumentParser(description="Smart Campus AI web UI")
    parser.add_argument("--port", type=int, default=8000, help="port number (default 8000)")
    create_app().run(host="127.0.0.1", port=parser.parse_args().port, threaded=True)


if __name__ == "__main__":
    main()
