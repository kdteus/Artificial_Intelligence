"""Configurable linear-room vacuum-world state transitions."""

from __future__ import annotations

from itertools import product

State = tuple[int, tuple[bool, ...]]
ACTION_COSTS = {"LEFT": 1, "RIGHT": 1, "SUCK": 2}


def action_cost(action: str) -> int:
    return ACTION_COSTS.get(action, 1)


def heuristic(state: State) -> int:
    _, dirty = state
    return 2 * sum(1 for is_dirty in dirty if is_dirty)


def value(state: State) -> int:
    position, dirty = state
    dirty_count = sum(1 for is_dirty in dirty if is_dirty)
    need_move = 1 if (dirty_count > 0 and not dirty[position]) else 0
    return -(2 * dirty_count + need_move)


def make_start(room_count: int, dirty: tuple[bool, ...] | None = None, start: int = 0) -> State:
    if room_count < 2:
        raise ValueError("The vacuum world needs at least two rooms.")
    if dirty is None:
        dirty = (True,) * room_count
    if len(dirty) != room_count:
        raise ValueError("There must be one cleanliness value per room.")
    return start, tuple(dirty)


def is_goal(state: State) -> bool:
    return not any(state[1])


def successors(state: State) -> list[tuple[str, State]]:
    position, dirty = state
    result: list[tuple[str, State]] = []
    if position > 0:
        result.append(("LEFT", (position - 1, dirty)))
    if position < len(dirty) - 1:
        result.append(("RIGHT", (position + 1, dirty)))
    if dirty[position]:
        clean = list(dirty)
        clean[position] = False
        result.append(("SUCK", (position, tuple(clean))))
    return result


def and_or_actions(state: State) -> list[str]:
    position, dirty = state
    actions = ["SUCK"]
    if position > 0:
        actions.append("LEFT")
    if position < len(dirty) - 1:
        actions.append("RIGHT")
    return actions


def and_or_results(state: State, action: str, mode: str = "erratic") -> list[State]:
    position, dirty = state
    count = len(dirty)
    if action == "LEFT":
        return [(max(0, position - 1), dirty)]
    if action == "RIGHT":
        return [(min(count - 1, position + 1), dirty)]
    if action == "SUCK":
        if mode == "unreliable":
            if dirty[position]:
                cleaned = list(dirty)
                cleaned[position] = False
                return [(position, tuple(cleaned)), state]
            return [state]
        if dirty[position]:
            cleaned = list(dirty)
            cleaned[position] = False
            outcomes: list[State] = [(position, tuple(cleaned))]
            other_dirty = [i for i, d in enumerate(cleaned) if d]
            if other_dirty:
                bonus = list(cleaned)
                bonus[other_dirty[0]] = False
                outcomes.append((position, tuple(bonus)))
            return outcomes
        dirtied = list(dirty)
        dirtied[position] = True
        return [state, (position, tuple(dirtied))]
    return [state]


def belief_step(state: State, action: str) -> State:
    position, dirty = state
    count = len(dirty)
    if action == "LEFT":
        return (max(0, position - 1), dirty)
    if action == "RIGHT":
        return (min(count - 1, position + 1), dirty)
    if action == "SUCK":
        cleaned = list(dirty)
        cleaned[position] = False
        return (position, tuple(cleaned))
    return state


def belief_successors(belief: frozenset[State]) -> list[tuple[str, frozenset[State]]]:
    return [
        (action, frozenset(belief_step(s, action) for s in belief))
        for action in ("SUCK", "LEFT", "RIGHT")
    ]


def belief_is_goal(belief: frozenset[State]) -> bool:
    return all(is_goal(state) for state in belief)


def default_belief_state(room_count: int, mode: str) -> frozenset[State]:
    count = max(2, min(room_count, 3))
    if count == 2:
        if mode == "sensorless":
            return frozenset(
                (loc, (a, b))
                for loc in (0, 1)
                for a in (True, False)
                for b in (True, False)
            )
        return frozenset([
            (0, (True, True)),
            (0, (True, False)),
            (1, (True, True)),
            (1, (False, True)),
        ])
    if mode == "sensorless":
        return frozenset(
            (loc, dirty)
            for loc in range(count)
            for dirty in product((True, False), repeat=count)
        )
    return frozenset([
        (0, (True,) * count),
        (0, (True,) + (False,) * (count - 2) + (True,)),
        (count - 1, (True,) * count),
        (count - 1, (False,) + (True,) * (count - 1)),
    ])


def format_belief_state(state: State) -> str:
    pos, dirty = state
    room_code = "".join("D" if d else "C" for d in dirty)
    return f"P{pos + 1}:{room_code}"
