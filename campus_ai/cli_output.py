"""
cli_output.py   (shared integration layer)

Turns engine results into clean text for the terminal. It only formats results
and makes no decisions.

Input: a complete pipeline result or a search comparison.
Output: text that is ready to print.
"""
from __future__ import annotations

from typing import Any

from campus_ai import config

_WIDTH = 72


def _priority_lines(output: dict[str, Any]) -> list[str]:
    """Format the ANN result."""
    return [f"Priority     : {output['final_priority']} "
            f"(MLP, confidence {output['confidence']:.2f})",
            f"               {output['binary_priority']} (Perceptron baseline)"]


def _logic_lines(output: dict[str, Any]) -> list[str]:
    """Format the Logic/KB result and its proof steps."""
    is_query = isinstance(output["explanation"], list)
    status = (("entailed" if output["entailed"] else "not entailed") if is_query
              else ("allowed" if output["allowed"] else "not allowed"))
    sentence = output["sentence"] if is_query else output["explanation"]
    steps = output["explanation"] if is_query else output["proof_steps"]
    lines = [f"Eligibility  : {status}", f"               {sentence}"]
    if output["entailed"]:
        lines += [f"  Proof {number}    : {step}" for number, step in enumerate(steps, 1)]
    return lines + [f"  Not known  : {fact}" for fact in output["missing"]]


def _csp_lines(output: dict[str, Any]) -> list[str]:
    """Format the CSP result."""
    if output["decision"] == "rejected":
        return [f"Assignment   : none. {output['notes']}"]
    lines = [f"Assignment   : {output['assigned_room']}, slot {output['assigned_slot']}",
             f"               {output['notes']}"]
    if "timetable" in output:
        table = ", ".join(f"{g}={s}" for g, s in sorted(output["timetable"].items()))
        lines.append(f"  Possible   : {table}")
    return lines


def _search_lines(output: dict[str, Any]) -> list[str]:
    """Format the route."""
    return [f"Route        : {' -> '.join(output['path'])}",
            f"               {output['algorithm_used']}, cost {output['cost']}, "
            f"steps {output['steps']}"]


_FORMATTERS = {config.ANN: _priority_lines, config.LOGIC: _logic_lines,
               config.CSP: _csp_lines, config.SEARCH: _search_lines}


def format_result(result: dict[str, Any]) -> str:
    """
    Format one complete pipeline result.
    Output: a decision banner, one section per executed module, the pipeline
    summary and the final message.
    """
    response, rejection = result["response"], result["rejection"]
    title = f"{response['request_id']}: {response['decision'].upper()}"
    if rejection:
        title += f" (stage {rejection['stage']}, {rejection['module']})"
    lines = ["=" * _WIDTH, title, "=" * _WIDTH]
    for module, output in result["module_outputs"].items():
        lines += _FORMATTERS[module](output)
    if rejection:
        lines.append(f"Reason       : {rejection['reason']}")
        if rejection["module"] == config.SEARCH and config.CSP in result["module_outputs"]:
            lines.append("               The assignment above was cancelled.")
    modules = [entry for entry in result["trace"] if entry["module"] in _FORMATTERS]
    ran = [entry["module"] for entry in modules if entry["status"] != "skipped"]
    skipped = [entry["module"] for entry in modules if entry["status"] == "skipped"]
    lines += [f"Modules run  : {', '.join(ran) or 'none'}",
              f"Skipped      : {', '.join(skipped) or 'none'}",
              "-" * _WIDTH, response["message"], "=" * _WIDTH]
    return "\n".join(lines)


def format_comparison(table: dict[str, Any]) -> str:
    """Format one search comparison table. '*' marks the operational algorithm."""
    lines = [f"\n{table['source']} to {table['destination']} on the {table['graph_type']} graph",
             f"{'Algorithm':<20}{'Cost':>5}{'Steps':>7}{'Expanded':>10}{'ms':>9}"
             f"{'Optimal':>9}  Path"]
    for row in table["rows"]:
        name = row["algorithm_used"] + (" *" if row["operational"] else "")
        if not row["found"]:
            lines.append(f"{name:<20}{row['note']}")
            continue
        lines.append(f"{name:<20}{row['cost']:>5}{row['steps']:>7}{row['nodes_expanded']:>10}"
                     f"{row['execution_time_ms']:>9.3f}{'yes' if row['optimal'] else 'no':>9}"
                     f"  {' -> '.join(row['path'])}")
    lines.append(f"* The official policy uses {table['operational_algorithm']} for this graph.")
    return "\n".join(lines)


def format_waiting_list(rows: list[dict[str, Any]]) -> str:
    """Format the summary of a processed waiting list, in the order CSP served it."""
    lines = ["Waiting list: CSP serves the highest MLP priority first.",
             f"{'Order':<7}{'Added':<7}{'Request':<9}{'Name':<14}{'Priority':<10}"
             f"{'Decision':<11}Assignment"]
    for row in rows:
        place = f"{row['room']}, slot {row['slot']}" if row["room"] else "-"
        lines.append(f"{row['position'] or '-':<7}{row['arrival']:<7}{row['request_id']:<9}"
                     f"{row['name']:<14}{row['priority'] or '-':<10}{row['decision']:<11}"
                     f"{place}")
    lines.append("Added is the order in which the requests were added. A request without an "
                 "ANN priority\ncounts as normal. '-' under Order means it did not reach CSP.")
    return "\n".join(lines)
