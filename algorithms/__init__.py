"""Search algorithms used by the visualizer."""

from .search import (
    SearchResult,
    breadth_first_search,
    depth_first_search,
    depth_limited_search,
    uniform_cost_search,
)

__all__ = [
    "SearchResult",
    "breadth_first_search",
    "depth_first_search",
    "depth_limited_search",
    "uniform_cost_search",
]
