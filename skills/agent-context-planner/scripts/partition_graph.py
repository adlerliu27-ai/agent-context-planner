"""Bounded, deterministic partition suggestions and cross-partition impact."""
from collections import Counter
from graphlib import CycleError, TopologicalSorter
import re

import continuity as journal
from workflow import check

PART_SIZE = 100
MAX_PARTS = 100
MAX_IDS = MAX_PARTS * PART_SIZE
MAX_EDGES = 100_000


def name(value):
    journal.identifier(value)
    journal._portable(value)
    return value


def check_ids(items, *, combined=False):
    values = list(items)
    check(len(values) <= MAX_IDS * (2 if combined else 1), 'source_limit')
    check(len({name(k).casefold() for k in values}) == len(values), 'id_alias')


def check_part(part):
    check(type(part) is str and re.fullmatch(r'p[0-9]{3}', part)
          and 1 <= int(part[1:]) <= MAX_PARTS, 'partition_id')


def assign(ids, prior=None):
    """Keep surviving IDs in place. Only new IDs use available capacity."""
    ids = list(ids)
    check_ids(ids)
    check(ids, 'empty_inventory')
    if prior is None:
        prior = {}
    check(type(prior) is dict, 'prior')
    check_ids(prior)
    check_ids(prior.keys() | set(ids), combined=True)
    for part in prior.values():
        check_part(part)
    check(all(n <= PART_SIZE for n in Counter(prior.values()).values()), 'partition_size')
    out = {k:prior[k] for k in sorted(ids) if k in prior}
    counts = Counter(out.values())
    slots = (f'p{n:03}' for n in range(1, MAX_PARTS + 1)
             for _ in range(PART_SIZE - counts[f'p{n:03}']))
    for k in sorted(set(ids) - out.keys()):
        out[k] = next(slots)
    return out


def validate(graph, *, live=False):
    check(type(graph) is dict and 0 < len(graph) <= MAX_IDS, 'invalid_graph')
    ids = set(graph)
    edges = 0
    for k, deps in graph.items():
        check(type(deps) is list and len(deps) <= MAX_IDS, 'dependencies')
        edges += len(deps)
        check(edges <= MAX_EDGES, 'edge_limit')
        check_ids(deps)
        ids.update(deps)
    check_ids(ids)
    if not live:
        check(ids == graph.keys(), 'unknown_dependency')
    try:
        TopologicalSorter(graph).prepare()
    except CycleError:
        check(False, 'dependency_cycle')
    return ids


def closure(old, key):
    if key is None:
        return set(old)
    check(key in old, 'unknown_fact')
    found, pending = set(), [key]
    while pending:
        k = pending.pop()
        if k not in found:
            found.add(k)
            pending.extend(old[k])
    return found


def affected(old, live, seeds):
    """Old and new graphs may form cycles in union even if each is a DAG."""
    children = {}
    for graph in (old, live):
        for k, deps in graph.items():
            for dep in deps:
                children.setdefault(dep, set()).add(k)
    result, todo = set(seeds), list(seeds)
    while todo:
        new = children.get(todo.pop(), set()) - result
        todo.extend(new)
        result.update(new)
    return result
