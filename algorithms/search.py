"""Small, reusable graph-search implementations for the visualizer."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import heapq
from itertools import count
import math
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
    """Return a minimum-cost path using Recursive Best-First Search (RBFS)."""
    expanded = 0
    seen: set[State] = {start}
    active_path: set[State] = {start}

    def rbfs(
        state: State,
        g_cost: float | int,
        f_val: float | int,
        f_limit: float | int,
        states_path: list[State],
        actions_path: list[Action],
    ) -> tuple[SearchResult[State, Action] | None, float | int]:
        nonlocal expanded
        expanded += 1
        if is_goal(state):
            return SearchResult(
                list(states_path),
                list(actions_path),
                expanded,
                len(seen),
                total_cost=g_cost,
            ), f_val

        children: list[list[object]] = []
        for action, child in successors(state):
            if child in active_path:
                continue
            seen.add(child)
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
