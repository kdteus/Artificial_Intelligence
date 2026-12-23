"""Small, reusable graph-search implementations for the visualizer."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import heapq
from itertools import count
import math
import random
from typing import Callable, Generic, Hashable, TypeVar

State = TypeVar("State", bound=Hashable)
Action = TypeVar("Action")


@dataclass
class SearchResult(Generic[State, Action]):
    states: list[State]
    actions: list[Action]
    expanded: int
    discovered: int
    total_cost: float | int | None = None
    cutoff: bool = False
    reached_goal: bool = True
    plan: object = None
    meta: dict[str, object] | None = None


def _reconstruct(
    start: State,
    goal: State,
    parents: dict[State, tuple[State, Action] | None],
    expanded: int,
    total_cost: float | int | None = None,
) -> SearchResult[State, Action]:
    states = [goal]
    actions: list[Action] = []
    current = goal
    while current != start:
        parent = parents[current]
        assert parent is not None
        previous, action = parent
        states.append(previous)
        actions.append(action)
        current = previous
    states.reverse()
    actions.reverse()
    return SearchResult(states, actions, expanded, len(parents), total_cost)


def breadth_first_search(
    start: State,
    is_goal: Callable[[State], bool],
    successors: Callable[[State], list[tuple[Action, State]]],
) -> SearchResult[State, Action] | None:
    """Return a shortest path in an unweighted state graph."""
    frontier = deque([start])
    parents: dict[State, tuple[State, Action] | None] = {start: None}
    expanded = 0
    if is_goal(start):
        return _reconstruct(start, start, parents, expanded)
    while frontier:
        state = frontier.popleft()
        expanded += 1
        if is_goal(state):
            return _reconstruct(start, state, parents, expanded)
        for action, child in successors(state):
            if child in parents:
                continue
            parents[child] = (state, action)
            if is_goal(child):
                return _reconstruct(start, child, parents, expanded)
            frontier.append(child)
    return None


def depth_first_search(
    start: State,
    is_goal: Callable[[State], bool],
    successors: Callable[[State], list[tuple[Action, State]]],
) -> SearchResult[State, Action] | None:
    """Return a path found by iterative depth-first graph search."""
    frontier = [start]
    parents: dict[State, tuple[State, Action] | None] = {start: None}
    expanded = 0
    if is_goal(start):
        return _reconstruct(start, start, parents, expanded)
    while frontier:
        state = frontier.pop()
        expanded += 1
        if is_goal(state):
            return _reconstruct(start, state, parents, expanded)
        for action, child in successors(state):
            if child in parents:
                continue
            parents[child] = (state, action)
            if is_goal(child):
                return _reconstruct(start, child, parents, expanded)
            frontier.append(child)
    return None


def uniform_cost_search(
    start: State,
    is_goal: Callable[[State], bool],
    successors: Callable[[State], list[tuple[Action, State]]],
    cost_fn: Callable[[Action], float | int] | None = None,
) -> SearchResult[State, Action] | None:
    """Return a minimum-cost path using Uniform Cost Search."""
    if is_goal(start):
        return _reconstruct(start, start, {start: None}, 0, 0)

    order = count()
    frontier: list[tuple[float | int, int, State]] = [(0, next(order), start)]
    parents: dict[State, tuple[State, Action] | None] = {start: None}
    best_cost: dict[State, float | int] = {start: 0}
    closed: set[State] = set()
    expanded = 0

    while frontier:
        cost, _, state = heapq.heappop(frontier)
        if state in closed or cost > best_cost[state]:
            continue
        closed.add(state)
        expanded += 1
        if is_goal(state):
            return _reconstruct(start, state, parents, expanded, cost)
        for action, child in successors(state):
            if child in closed:
                continue
            step_cost = cost_fn(action) if cost_fn is not None else 1
            new_cost = cost + step_cost
            if new_cost < best_cost.get(child, float("inf")):
                best_cost[child] = new_cost
                parents[child] = (state, action)
                heapq.heappush(frontier, (new_cost, next(order), child))
    return None


def depth_limited_search(
    start: State,
    is_goal: Callable[[State], bool],
    successors: Callable[[State], list[tuple[Action, State]]],
    limit: int = 10,
) -> SearchResult[State, Action] | None:
    """Return a path found within depth ``limit``, or a cutoff SearchResult if stopped by limit."""
    expanded = 0
    best_depth: dict[State, int] = {start: 0}

    def recursive_dls(
        state: State,
        depth: int,
        states_path: list[State],
        actions_path: list[Action],
    ) -> tuple[str, SearchResult[State, Action] | None]:
        nonlocal expanded
        expanded += 1
        if is_goal(state):
            return "found", SearchResult(
                list(states_path),
                list(actions_path),
                expanded,
                len(best_depth),
            )
        if depth >= limit:
            return "cutoff", None

        cutoff_occurred = False
        for action, child in successors(state):
            next_depth = depth + 1
            if next_depth >= best_depth.get(child, limit + 1):
                continue
            best_depth[child] = next_depth
            states_path.append(child)
            actions_path.append(action)
            status, res = recursive_dls(child, next_depth, states_path, actions_path)
            states_path.pop()
            actions_path.pop()
            if status == "found":
                return "found", res
            if status == "cutoff":
                cutoff_occurred = True
        return ("cutoff" if cutoff_occurred else "failure"), None

    status, res = recursive_dls(start, 0, [start], [])
    if status == "found":
        return res
    if status == "cutoff":
        return SearchResult([start], [], expanded, len(best_depth), cutoff=True)
    return None


def iterative_deepening_search(
    start: State,
    is_goal: Callable[[State], bool],
    successors: Callable[[State], list[tuple[Action, State]]],
    max_depth: int = 60,
) -> SearchResult[State, Action] | None:
    """Return a shallowest path using Iterative Deepening Search."""
    total_expanded = 0
    max_discovered = 1
    for limit in range(max_depth + 1):
        res = depth_limited_search(start, is_goal, successors, limit=limit)
        if res is None:
            return None
        total_expanded += res.expanded
        max_discovered = max(max_discovered, res.discovered)
        if not res.cutoff:
            return SearchResult(
                res.states,
                res.actions,
                total_expanded,
                max_discovered,
            )
    return SearchResult([start], [], total_expanded, max_discovered, cutoff=True)


def greedy_best_first_search(
    start: State,
    is_goal: Callable[[State], bool],
    successors: Callable[[State], list[tuple[Action, State]]],
    heuristic_fn: Callable[[State], float | int],
    cost_fn: Callable[[Action], float | int] | None = None,
) -> SearchResult[State, Action] | None:
    """Return a path prioritizing lowest heuristic estimate h(n)."""
    if is_goal(start):
        return _reconstruct(start, start, {start: None}, 0, 0)

    order = count()
    frontier: list[tuple[float | int, int, float | int, State]] = [(heuristic_fn(start), next(order), 0, start)]
    parents: dict[State, tuple[State, Action] | None] = {start: None}
    closed: set[State] = set()
    expanded = 0

    while frontier:
        _, _, g_cost, state = heapq.heappop(frontier)
        if state in closed:
            continue
        closed.add(state)
        expanded += 1
        if is_goal(state):
            return _reconstruct(start, state, parents, expanded, g_cost)
        for action, child in successors(state):
            if child in parents:
                continue
            parents[child] = (state, action)
            step_cost = cost_fn(action) if cost_fn is not None else 1
            heapq.heappush(frontier, (heuristic_fn(child), next(order), g_cost + step_cost, child))
    return None


def a_star_search(
    start: State,
    is_goal: Callable[[State], bool],
    successors: Callable[[State], list[tuple[Action, State]]],
    heuristic_fn: Callable[[State], float | int],
    cost_fn: Callable[[Action], float | int] | None = None,
) -> SearchResult[State, Action] | None:
    """Return a minimum-cost path using A* Search (f(n) = g(n) + h(n))."""
    if is_goal(start):
        return _reconstruct(start, start, {start: None}, 0, 0)

    order = count()
    h0 = heuristic_fn(start)
    frontier: list[tuple[float | int, int, float | int, State]] = [(h0, next(order), 0, start)]
    parents: dict[State, tuple[State, Action] | None] = {start: None}
    best_g: dict[State, float | int] = {start: 0}
    closed: set[State] = set()
    expanded = 0

    while frontier:
        _, _, g_cost, state = heapq.heappop(frontier)
        if state in closed or g_cost > best_g[state]:
            continue
        closed.add(state)
        expanded += 1
        if is_goal(state):
            return _reconstruct(start, state, parents, expanded, g_cost)
        for action, child in successors(state):
            if child in closed:
                continue
            step_cost = cost_fn(action) if cost_fn is not None else 1
            new_g = g_cost + step_cost
            if new_g < best_g.get(child, float("inf")):
                best_g[child] = new_g
                parents[child] = (state, action)
                f_cost = new_g + heuristic_fn(child)
                heapq.heappush(frontier, (f_cost, next(order), new_g, child))
    return None


def recursive_best_first_search(
    start: State,
    is_goal: Callable[[State], bool],
    successors: Callable[[State], list[tuple[Action, State]]],
    heuristic_fn: Callable[[State], float | int],
    cost_fn: Callable[[Action], float | int] | None = None,
) -> SearchResult[State, Action] | None:
    """Return a minimum-cost path using RBFS without frontier or explored sets."""
    expanded = 0
    generated = 1
    active_path: set[State] = {start}

    def rbfs(
        state: State,
        g_cost: float | int,
        f_val: float | int,
        f_limit: float | int,
        states_path: list[State],
        actions_path: list[Action],
    ) -> tuple[SearchResult[State, Action] | None, float | int]:
        nonlocal expanded, generated
        expanded += 1
        if is_goal(state):
            return SearchResult(
                list(states_path),
                list(actions_path),
                expanded,
                generated,
                total_cost=g_cost,
            ), f_val

        children: list[list[object]] = []
        for action, child in successors(state):
            if child in active_path:
                continue
            generated += 1
            step_cost = cost_fn(action) if cost_fn is not None else 1
            child_g = g_cost + step_cost
            child_f = max(child_g + heuristic_fn(child), f_val)
            children.append([child_f, child, child_g, action])

        if not children:
            return None, math.inf

        while True:
            children.sort(key=lambda item: item[0])
            best = children[0]
            best_f = best[0]
            if best_f > f_limit:
                return None, best_f
            alt_f = children[1][0] if len(children) > 1 else math.inf
            best_state = best[1]
            best_g = best[2]
            best_action = best[3]
            active_path.add(best_state)
            states_path.append(best_state)
            actions_path.append(best_action)
            result, new_f = rbfs(
                best_state,
                best_g,
                best_f,
                min(f_limit, alt_f),
                states_path,
                actions_path,
            )
            states_path.pop()
            actions_path.pop()
            active_path.remove(best_state)
            best[0] = new_f
            if result is not None:
                return result, new_f

    result, _ = rbfs(start, 0, heuristic_fn(start), math.inf, [start], [])
    return result


def hill_climbing_search(
    start: State,
    is_goal: Callable[[State], bool],
    successors: Callable[[State], list[tuple[Action, State]]],
    value_fn: Callable[[State], float | int],
    cost_fn: Callable[[Action], float | int] | None = None,
) -> SearchResult[State, Action]:
    """Steepest-ascent Hill Climbing without frontier or explored sets."""
    current = start
    states: list[State] = [start]
    actions: list[Action] = []
    values: list[float | int] = [value_fn(start)]
    generated = 1
    expanded = 0
    total_cost: float | int = 0

    while True:
        succs = successors(current)
        expanded += 1
        if not succs:
            break
        generated += len(succs)
        best_action, neighbor = max(succs, key=lambda item: value_fn(item[1]))
        cur_val = values[-1]
        nb_val = value_fn(neighbor)
        if nb_val <= cur_val:
            break
        current = neighbor
        states.append(current)
        actions.append(best_action)
        values.append(nb_val)
        total_cost += cost_fn(best_action) if cost_fn is not None else 1

    return SearchResult(
        states,
        actions,
        expanded,
        generated,
        total_cost=total_cost,
        reached_goal=is_goal(current),
        meta={"values": values, "final_value": values[-1]},
    )


def simulated_annealing_search(
    start: State,
    is_goal: Callable[[State], bool],
    successors: Callable[[State], list[tuple[Action, State]]],
    value_fn: Callable[[State], float | int],
    cost_fn: Callable[[Action], float | int] | None = None,
    t0: float = 2.0,
    alpha: float = 0.99,
    min_t: float = 1e-4,
    seed: int = 42,
) -> SearchResult[State, Action]:
    """Simulated Annealing without frontier or explored sets."""
    rng = random.Random(seed)
    current = start
    cur_val = value_fn(current)
    states: list[State] = [start]
    actions: list[Action] = []
    values: list[float | int] = [cur_val]
    temps: list[float | None] = [t0]
    generated = 1
    total_cost: float | int = 0
    t = 1

    while True:
        if is_goal(current):
            break
        temp = t0 * (alpha ** t)
        if temp < min_t:
            break
        succs = successors(current)
        if not succs:
            break
        action, next_state = rng.choice(succs)
        generated += 1
        next_val = value_fn(next_state)
        delta = next_val - cur_val
        if delta > 0 or rng.random() < math.exp(delta / temp):
            current = next_state
            cur_val = next_val
            states.append(current)
            actions.append(action)
            values.append(cur_val)
            temps.append(temp)
            total_cost += cost_fn(action) if cost_fn is not None else 1
        t += 1

    return SearchResult(
        states,
        actions,
        t - 1,
        generated,
        total_cost=total_cost,
        reached_goal=is_goal(current),
        meta={"values": values, "temps": temps, "iters": t - 1},
    )


def local_beam_search(
    start: State,
    is_goal: Callable[[State], bool],
    successors: Callable[[State], list[tuple[Action, State]]],
    value_fn: Callable[[State], float | int],
    random_state_fn: Callable[[], State],
    k: int = 3,
    max_steps: int = 1000,
    seed: int = 42,
    cost_fn: Callable[[Action], float | int] | None = None,
) -> SearchResult[State, Action] | None:
    """Local Beam Search keeping only k active beams, without frontier or explored sets."""
    rng = random.Random(seed)
    prev_state = random.getstate()
    random.setstate(rng.getstate())
    try:
        initial_states: list[State] = [start]
        while len(initial_states) < max(1, k):
            candidate = random_state_fn()
            if candidate not in initial_states:
                initial_states.append(candidate)
    finally:
        random.setstate(prev_state)

    beams: list[tuple[State, list[State], list[Action]]] = [(s, [s], []) for s in initial_states]
    generated = len(beams)
    expanded = 0

    def build_result(
        beam: tuple[State, list[State], list[Action]],
        step: int,
        reached: bool,
    ) -> SearchResult[State, Action]:
        _, states_path, actions_path = beam
        values = [value_fn(s) for s in states_path]
        total_cost = sum(cost_fn(a) if cost_fn is not None else 1 for a in actions_path)
        return SearchResult(
            states_path,
            actions_path,
            expanded,
            generated,
            total_cost=total_cost,
            reached_goal=reached,
            meta={"k": k, "steps": step, "values": values, "final_value": values[-1]},
        )

    step = 0
    while step < max_steps:
        for beam in beams:
            if is_goal(beam[0]):
                return build_result(beam, step, True)

        unique_best: dict[State, tuple[int, Action]] = {}
        for idx, (state, _, _) in enumerate(beams):
            expanded += 1
            for action, child in successors(state):
                generated += 1
                if child not in unique_best:
                    unique_best[child] = (idx, action)

        if not unique_best:
            best_final = max(beams, key=lambda b: value_fn(b[0]))
            return build_result(best_final, step, False)

        ranked = sorted(unique_best.keys(), key=value_fn, reverse=True)
        next_beams: list[tuple[State, list[State], list[Action]]] = []
        for child in ranked[: max(1, k)]:
            parent_idx, act = unique_best[child]
            _, parent_states, parent_actions = beams[parent_idx]
            next_beams.append((child, parent_states + [child], parent_actions + [act]))
        beams = next_beams
        step += 1

    best_final = max(beams, key=lambda b: value_fn(b[0]))
    return build_result(best_final, step, is_goal(best_final[0]))


def format_plan_lines(
    plan: object,
    indent: int = 0,
    formatter: Callable[[object], str] = str,
) -> list[str]:
    pad = "  " * indent
    if plan is None:
        return [f"{pad}failure"]
    if plan == []:
        return [f"{pad}GOAL ✓"]
    if isinstance(plan, list):
        action, subplan = plan
        lines = [f"{pad}{action}"]
        lines.extend(format_plan_lines(subplan, indent + 1, formatter))
        return lines
    if isinstance(plan, dict):
        lines: list[str] = []
        for idx, (outcome, subplan) in enumerate(plan.items()):
            prefix = "if" if idx == 0 else "else if"
            lines.append(f"{pad}{prefix} {formatter(outcome)}:")
            lines.extend(format_plan_lines(subplan, indent + 1, formatter))
        return lines
    return [f"{pad}{plan}"]


def _sample_plan_path(start: State, plan: object) -> tuple[list[State], list[Action]]:
    states: list[State] = [start]
    actions: list[Action] = []
    cur_plan = plan
    while isinstance(cur_plan, list) and len(cur_plan) == 2:
        action, subplan = cur_plan
        actions.append(action)
        if isinstance(subplan, dict) and subplan:
            first_state, next_plan = next(iter(subplan.items()))
            states.append(first_state)
            cur_plan = next_plan
        else:
            break
    return states, actions


def and_or_search(
    start: State,
    is_goal: Callable[[State], bool],
    actions_fn: Callable[[State], list[Action]],
    results_fn: Callable[[State, Action], list[State]],
    max_depth: int | None = None,
    state_formatter: Callable[[object], str] = str,
) -> SearchResult[State, Action] | None:
    """AND-OR graph search without frontier or explored sets; tracks active path only."""
    expanded = 0
    generated = 1
    hit_cutoff = False

    def or_search(state: State, path: tuple[State, ...], depth: int) -> object:
        nonlocal expanded, generated, hit_cutoff
        expanded += 1
        if is_goal(state):
            return []
        if state in path:
            return None
        if max_depth is not None and depth >= max_depth:
            hit_cutoff = True
            return None
        for action in actions_fn(state):
            outcomes = results_fn(state, action)
            generated += len(outcomes)
            plan = and_search(outcomes, path + (state,), depth + 1)
            if plan is not None:
                return [action, plan]
        return None

    def and_search(states: list[State], path: tuple[State, ...], depth: int) -> dict[State, object] | None:
        conditional: dict[State, object] = {}
        for st in states:
            sub = or_search(st, path, depth)
            if sub is None:
                return None
            conditional[st] = sub
        return conditional

    plan = or_search(start, (), 0)
    if plan is None:
        if hit_cutoff:
            return SearchResult([start], [], expanded, generated, cutoff=True, reached_goal=False)
        return None
    sample_states, sample_actions = _sample_plan_path(start, plan)
    return SearchResult(
        sample_states,
        sample_actions,
        expanded,
        generated,
        total_cost=None,
        reached_goal=True,
        plan=plan,
        meta={"plan_lines": format_plan_lines(plan, formatter=state_formatter)},
    )


def belief_state_search(
    init_belief: frozenset[State],
    is_goal: Callable[[frozenset[State]], bool],
    successors: Callable[[frozenset[State]], list[tuple[Action, frozenset[State]]]],
    engine: str = "BFS",
    max_depth: int | None = None,
) -> SearchResult[frozenset[State], Action] | None:
    """Belief-state search backed by either BFS or DFS."""
    if engine == "DFS":
        if max_depth is not None:
            return depth_limited_search(init_belief, is_goal, successors, limit=max_depth)
        return depth_first_search(init_belief, is_goal, successors)
    return breadth_first_search(init_belief, is_goal, successors)
