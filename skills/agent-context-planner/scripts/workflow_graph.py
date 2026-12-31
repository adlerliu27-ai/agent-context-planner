"""Compare in-memory workflow declarations. No reads, writes or approval decisions."""
from graphlib import CycleError, TopologicalSorter

from continuity import identifier, need

_LIMIT = 100


def _id(name):
    need(type(name) is str, "invalid_id")
    try:
        identifier(name)
    except ValueError:
        raise ValueError("invalid_id") from None
    return name


def _check_aliases(values):
    names = {}
    for name in values:
        need(names.setdefault(name.casefold(), name) == name, "id_alias")


def _inputs(values):
    need(type(values) is list and len(values) <= _LIMIT, "invalid_inputs")
    unique = {_id(name) for name in values}
    need(len(unique) == len(values), "duplicate_input")
    return sorted(unique)


def _normalize(graph):
    need(type(graph) is dict and 0 < len(graph) <= _LIMIT, "invalid_graph")
    result = {}
    names = set()
    for output, inputs in graph.items():
        names.add(_id(output))
        result[output] = None if inputs is None else _inputs(inputs)
        names.update(result[output] or ())
        need(len(names) <= _LIMIT, "too_many_nodes")
    _check_aliases(names)
    try:
        TopologicalSorter({key: deps or () for key, deps in result.items()}).prepare()
    except CycleError:
        raise ValueError("cycle") from None
    return dict(sorted(result.items())), names


def _records(records, output, inputs):
    need(type(records) is list and 0 < len(records) <= _LIMIT, "invalid_records")
    graph = {}
    for record in records:
        need(type(record) is dict and output in record and record.keys() <= {output, inputs},
             "invalid_record")
        outputs = record[output] if output == "produces" else [record[output]]
        need(type(outputs) is list and 0 < len(outputs) <= _LIMIT, "invalid_outputs")
        for name in outputs:
            need(_id(name) not in graph, "duplicate_output")
            graph[name] = record.get(inputs)
            need(len(graph) <= _LIMIT, "too_many_nodes")
    return _normalize(graph)[0]


def draft(rows):
    """Map each output to its sorted used IDs. Missing or null means unknown."""
    return _records(rows, "output", "used")


def adapt(steps):
    """Assign each step's declared inputs to every ID in its produces list."""
    return _records(steps, "produces", "inputs")


def validate(graph):
    """Return a normalized graph only if every ID has an explicit input list."""
    normalized, names = _normalize(graph)
    need(names == normalized.keys() and None not in normalized.values(), "incomplete_graph")
    return normalized


def _downstream(graphs, changed):
    consumers = {}
    for graph in graphs:
        for output, inputs in graph.items():
            for source in inputs or ():
                consumers.setdefault(source, set()).add(output)
    # Two valid graphs may form a cycle together when an edge reverses direction.
    seen = set(changed)
    pending = list(seen)
    while pending:
        for output in consumers.get(pending.pop(), ()):
            if output not in seen:
                seen.add(output)
                pending.append(output)
    return sorted(seen)


def affected(graph, changed):
    """Return the changed IDs and all outputs reachable along known dependencies."""
    normalized, names = _normalize(graph)
    need(type(changed) in (list, set, frozenset) and len(changed) <= _LIMIT, "invalid_changes")
    ids = _inputs(list(changed))
    _check_aliases(names.union(ids))
    return _downstream((normalized,), ids)


def diff(approved, proposed):
    """Report changes and downstream effects using both old and proposed edges."""
    old = validate(approved)
    new, names = _normalize(proposed)
    _check_aliases(names.union(old))
    added = new.keys() - old.keys()
    removed = old.keys() - new.keys()
    unknown = (names - new.keys()) | {key for key, deps in new.items() if deps is None}
    details = {}
    for key in sorted(old.keys() & new.keys()):
        if old[key] != new[key]:
            # Unknown inputs warrant review without asserting an edge was removed.
            before = set(old[key])
            after = before if new[key] is None else set(new[key])
            details[key] = {"added": sorted(after - before), "removed": sorted(before - after)}
    seeds = added | removed | unknown | details.keys()
    return {"added": sorted(added), "removed": sorted(removed), "unknown": sorted(unknown),
            "changed": sorted(details), "impacted": _downstream((old, new), seeds),
            "details": details}
