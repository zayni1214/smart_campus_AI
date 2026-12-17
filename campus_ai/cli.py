"""
cli.py   (shared integration layer)

The structured command-line form, which is the main input mode of the project.
Run with:  python -m campus_ai.cli   (or python main.py)
It contains no business rules: prompts come from config.FORM_FIELDS, messages
come from preprocessing, and results come from process_request.

Input: typed answers and command-line options.
Output: a readable result or JSON, and a process exit code.
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Optional, Sequence, TextIO

from campus_ai import config
from campus_ai.cli_output import format_comparison, format_result, format_waiting_list
from campus_ai.csp import reset_bookings
from campus_ai.demo_scenarios import SCENARIOS, run_scenario
from campus_ai.pipeline import (PipelineOptions, process_batch, process_request,
                                summarize_batch)
from campus_ai.preprocessing import check_fields, field_applies
from campus_ai.search import compare_algorithms


def read_answer(prompt: str, stream: TextIO) -> str:
    """Show a prompt and return the typed line without surrounding spaces."""
    print(prompt, end="", file=stream, flush=True)
    return input().strip()


def ask_field(name: str, prompt: str, values: dict[str, Any], stream: TextIO) -> Any:
    """
    Ask for one field until preprocessing accepts it.
    Input: the field name, its prompt, the earlier answers and the output stream.
    Output: the clean value, or None for a blank optional field.
    """
    while True:
        answer = read_answer(prompt, stream)
        if name == "request_type" and answer in ("1", "2", "3", "4", "5"):
            answer = config.REQUEST_TYPES[int(answer) - 1]
        clean, errors = check_fields({**values, name: answer})
        if name not in errors:
            return clean.get(name)
        print(f"  {errors[name]}", file=stream)


def collect_form(stream: TextIO) -> dict[str, Any]:
    """Ask the form questions, using only the fields that the request type needs."""
    values: dict[str, Any] = {}
    values["name"] = ask_field("name", "Enter Name: ", values, stream)
    values["role"] = ask_field("role", "Enter Role (student/instructor/staff): ",
                               values, stream)
    print("Enter Request Type:", file=stream)
    for number, request_type in enumerate(config.REQUEST_TYPES, 1):
        print(f"{number}. {request_type}", file=stream)
    values["request_type"] = ask_field("request_type", "Enter choice: ", values, stream)
    for field in config.FORM_FIELDS[values["request_type"]]:
        if field_applies(field, values):
            values[field["name"]] = ask_field(field["name"], field["prompt"], values, stream)
    return values


def show_result(result: dict[str, Any], as_json: bool) -> None:
    """Print the raw response object or the readable summary."""
    print(json.dumps(result["response"], indent=2) if as_json else format_result(result))


def ask_yes_no(prompt: str, stream: TextIO) -> bool:
    """Ask until the user answers yes or no."""
    while (answer := read_answer(prompt, stream).lower()) not in ("y", "yes", "n", "no"):
        print("  Please answer y or n.", file=stream)
    return answer in ("y", "yes")


def run_form(options: PipelineOptions, as_json: bool, reset_each_time: bool) -> None:
    """Process requests until the user stops. With --json, prompts go to stderr."""
    stream = sys.stderr if as_json else sys.stdout
    print("Smart Campus AI - service desk\n", file=stream)
    while True:
        if reset_each_time:
            reset_bookings()
        show_result(process_request(collect_form(stream), options), as_json)
        if not ask_yes_no("\nProcess another request? (y/n): ", stream):
            return


def run_waiting_list(options: PipelineOptions, as_json: bool) -> None:
    """
    Collect several requests, then schedule them together by MLP priority.
    Output: a summary and every result, in the order CSP served them. With --json,
    the output is one list of response objects in that order.
    """
    stream = sys.stderr if as_json else sys.stdout
    print("Smart Campus AI - waiting list\n", file=stream)
    requests = [collect_form(stream)]
    while ask_yes_no("\nAdd another request to the waiting list? (y/n): ", stream):
        requests.append(collect_form(stream))
    results = process_batch(requests, options)
    rows = summarize_batch(results)
    ordered = [results[row["arrival"] - 1] for row in rows]
    if as_json:
        print(json.dumps([result["response"] for result in ordered], indent=2))
        return
    print("\n" + format_waiting_list(rows))
    for result in ordered:
        show_result(result, as_json)


def run_demo(options: PipelineOptions, as_json: bool) -> None:
    """Run every scripted scenario with the real engine."""
    if as_json:
        responses = [run_scenario(item["id"], options)["response"] for item in SCENARIOS]
        print(json.dumps(responses, indent=2))
        return
    for scenario in SCENARIOS:
        print(f"\n### {scenario['title']}\n{scenario['summary']}")
        show_result(run_scenario(scenario["id"], options), as_json)


def run_comparison(source: Optional[str], destination: Optional[str],
                   graph_type: Optional[str], as_json: bool) -> int:
    """
    Compare the search algorithms.
    Missing places are asked for. Without a graph type, both graphs (all nine
    algorithms) are compared. Output: the process exit code.
    """
    stream = sys.stderr if as_json else sys.stdout
    values = {"name": "Guest", "role": "student", "request_type": config.NAVIGATION,
              "current_location": source, "destination": destination}
    for field in config.FORM_FIELDS[config.NAVIGATION]:
        if not values[field["name"]]:
            values[field["name"]] = ask_field(field["name"], field["prompt"], values, stream)
    clean, errors = check_fields(values)
    if errors:
        print("\n".join(errors.values()), file=sys.stderr)
        return 2
    tables = [compare_algorithms(clean["current_location"], clean["destination"], kind)
              for kind in ([graph_type] if graph_type else config.GRAPH_TYPES)]
    if as_json:
        print(json.dumps(tables, indent=2))
    else:
        print("\n".join(format_comparison(table) for table in tables))
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Describe the command-line options."""
    parser = argparse.ArgumentParser(prog="python -m campus_ai.cli",
                                     description="Smart Campus AI structured service desk.")
    parser.add_argument("--json", action="store_true", help="print raw response objects")
    parser.add_argument("--graph-type", choices=config.GRAPH_TYPES,
                        help=f"campus map to use (default: {config.DEFAULT_GRAPH_TYPE})")
    parser.add_argument("--no-heuristic", action="store_true",
                        help="pretend no heuristic exists, so weighted routes use UCS")
    parser.add_argument("--reset-bookings", action="store_true",
                        help="restore the seeded bookings before every request "
                             "(or once, before a waiting list)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true", help="run all scripted scenarios")
    mode.add_argument("--waiting-list", action="store_true",
                      help="enter several requests and schedule them by MLP priority")
    mode.add_argument("--compare-search", action="store_true",
                      help="compare the search algorithms")
    parser.add_argument("--source", help="start place for --compare-search")
    parser.add_argument("--destination", help="end place for --compare-search")
    return parser


def main(arguments: Optional[Sequence[str]] = None) -> int:
    """Run the CLI and return the exit code. Users never see a stack trace."""
    args = build_parser().parse_args(arguments)
    options = PipelineOptions(graph_type=args.graph_type or config.DEFAULT_GRAPH_TYPE,
                              use_heuristic=not args.no_heuristic)
    try:
        if args.compare_search:
            return run_comparison(args.source, args.destination, args.graph_type, args.json)
        if args.demo:
            run_demo(options, args.json)
        elif args.waiting_list:
            if args.reset_bookings:
                reset_bookings()
            run_waiting_list(options, args.json)
        else:
            run_form(options, args.json, args.reset_bookings)
        return 0
    except (EOFError, KeyboardInterrupt):
        print("\nGoodbye!", file=sys.stderr)
        return 0
    except Exception as problem:  # last safety net, so the program never crashes
        print(f"\nSorry, something unexpected went wrong: {problem}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
