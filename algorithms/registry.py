"""Register search algorithms once; the UI and problems consume this registry."""

from .search import (
    a_star_search,
    breadth_first_search,
    depth_first_search,
    depth_limited_search,
    greedy_best_first_search,
    iterative_deepening_search,
    recursive_best_first_search,
    uniform_cost_search,
)

ALGORITHMS = {
    "BFS": {
        "search": breadth_first_search,
        "subtitle": "Duyệt theo từng lớp · tìm đường ngắn nhất",
        "theme": "blue",
    },
    "DFS": {
        "search": depth_first_search,
        "subtitle": "Đi sâu theo nhánh · quay lui",
        "theme": "purple",
    },
    "UCS": {
        "search": uniform_cost_search,
        "subtitle": "Mở rộng chi phí thấp nhất · tối ưu trọng số",
        "theme": "green",
        "uses_cost": True,
    },
    "DLS": {
        "search": depth_limited_search,
        "subtitle": "Tìm theo chiều sâu có giới hạn độ sâu",
        "theme": "amber",
        "uses_limit": True,
    },
    "IDS": {
        "search": iterative_deepening_search,
        "subtitle": "Tăng dần giới hạn độ sâu · tìm đường ngắn nhất",
        "theme": "teal",
    },
    "Greedy": {
        "search": greedy_best_first_search,
        "subtitle": "Ưu tiên heuristic h(n) nhỏ nhất · tìm nhanh",
        "theme": "red",
        "uses_cost": True,
        "uses_heuristic": True,
    },
    "A*": {
        "search": a_star_search,
        "subtitle": "Kết hợp f(n) = g(n) + h(n) · tối ưu trọng số",
        "theme": "indigo",
        "uses_cost": True,
        "uses_heuristic": True,
    },
    "RBFS": {
        "search": recursive_best_first_search,
        "subtitle": "Tìm tốt nhất đầu tiên đệ quy · tiết kiệm bộ nhớ",
        "theme": "cyan",
        "uses_cost": True,
        "uses_heuristic": True,
    },
}
