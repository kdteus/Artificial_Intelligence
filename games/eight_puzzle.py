"""State transitions for the 8-puzzle."""

from __future__ import annotations

import random

State = tuple[int, ...]
GOAL: State = (1, 2, 3, 4, 5, 6, 7, 8, 0)
ACTION_ORDER = ("UP", "DOWN", "LEFT", "RIGHT")
ACTION_COSTS = {"UP": 1, "DOWN": 1, "LEFT": 2, "RIGHT": 2}
INVERSE = {"UP": "DOWN", "DOWN": "UP", "LEFT": "RIGHT", "RIGHT": "LEFT"}


def action_cost(action: str) -> int:
    return ACTION_COSTS.get(action, 1)


def heuristic(state: State) -> int:
    total = 0
    for idx, val in enumerate(state):
        if val != 0:
            r1, c1 = divmod(idx, 3)
            r2, c2 = divmod(GOAL.index(val), 3)
            total += abs(r1 - r2) + 2 * abs(c1 - c2)
    return total


def value(state: State) -> int:
    return -heuristic(state)


def belief_step(state: State, action: str) -> State:
    board = list(state)
    blank = board.index(0)
    row, col = divmod(blank, 3)
    if action == "UP" and row > 0:
        target = blank - 3
    elif action == "DOWN" and row < 2:
        target = blank + 3
    elif action == "LEFT" and col > 0:
        target = blank - 1
    elif action == "RIGHT" and col < 2:
        target = blank + 1
    else:
        return state
    board[blank], board[target] = board[target], board[blank]
    return tuple(board)


def belief_successors(belief: frozenset[State]) -> list[tuple[str, frozenset[State]]]:
    return [
        (action, frozenset(belief_step(s, action) for s in belief))
        for action in ACTION_ORDER
    ]


def belief_is_goal(belief: frozenset[State]) -> bool:
    return all(state == GOAL for state in belief)


def default_belief_state(mode: str) -> frozenset[State]:
    if mode == "sensorless":
        return frozenset([
            (1, 2, 3, 4, 0, 6, 7, 5, 8),
            (1, 2, 3, 4, 5, 6, 7, 0, 8),
            (1, 2, 3, 4, 5, 0, 7, 8, 6),
            (1, 2, 3, 4, 5, 6, 7, 8, 0),
        ])
    return frozenset([
        (1, 2, 3, 4, 0, 6, 7, 5, 8),
        (1, 2, 3, 4, 5, 6, 7, 0, 8),
    ])


def and_or_actions(state: State) -> list[str]:
    return [action for action, _ in successors(state)]


def and_or_results(state: State, action: str) -> list[State]:
    return [belief_step(state, action)]


def successors(state: State) -> list[tuple[str, State]]:
    blank = state.index(0)
    row, col = divmod(blank, 3)
    moves: list[tuple[str, int]] = []
    if row > 0:
        moves.append(("UP", blank - 3))
    if row < 2:
        moves.append(("DOWN", blank + 3))
    if col > 0:
        moves.append(("LEFT", blank - 1))
    if col < 2:
        moves.append(("RIGHT", blank + 1))
    result = []
    for action, target in moves:
        board = list(state)
        board[blank], board[target] = board[target], board[blank]
        result.append((action, tuple(board)))
    return result


def scramble(steps: int = 12, seed: int | None = None) -> State:
    """Create a solvable board by making legal moves from the goal."""
    rng = random.Random(seed)
    state = GOAL
    previous: str | None = None
    for _ in range(steps):
        choices = [(action, child) for action, child in successors(state)
                   if action != INVERSE.get(previous)]
        action, state = rng.choice(choices)
        previous = action
    return state
