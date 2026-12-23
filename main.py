"""Interactive search-algorithm visualizer.

Run from the repository root with ``python src/main.py``.
"""

from __future__ import annotations

import ctypes
import sys
import time
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

if sys.platform == "win32":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

try:
    import pygame
except ImportError as exc:
    raise SystemExit("Thiếu Pygame") from exc

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from algorithms.registry import ALGORITHMS, ALGORITHM_GROUPS
from algorithms.search import SearchResult
from games import eight_puzzle, vacuum
from ui_theme import (
    DARK_THEME,
    LIGHT_THEME,
    FontSet,
    Theme,
    blend,
    draw_andor_icon,
    draw_anneal_icon,
    draw_astar_icon,
    draw_beam_icon,
    draw_bfs_icon,
    draw_card,
    draw_check_icon,
    draw_chevron,
    draw_cross_icon,
    draw_dashed_rect,
    draw_dfs_icon,
    draw_direction_arrow,
    draw_dls_icon,
    draw_greedy_icon,
    draw_hill_icon,
    draw_ids_icon,
    draw_logo,
    draw_partial_icon,
    draw_pause_icon,
    draw_play_icon,
    draw_popover,
    draw_puzzle_icon,
    draw_rbfs_icon,
    draw_robot,
    draw_rounded,
    draw_sensorless_icon,
    draw_shuffle_icon,
    draw_stage_grid,
    draw_step_icon,
    draw_theme_icon,
    draw_ucs_icon,
    draw_vacuum_icon,
)

WIDTH, HEIGHT = 1280, 820
FPS = 60

ACTION_LABELS = {
    "UP": "LÊN",
    "DOWN": "XUỐNG",
    "LEFT": "TRÁI",
    "RIGHT": "PHẢI",
    "SUCK": "HÚT BỤI",
    "START": "BẮT ĐẦU",
}

ACTION_SHORT = {
    "UP": "LÊN",
    "DOWN": "XUỐNG",
    "LEFT": "TRÁI",
    "RIGHT": "PHẢI",
    "SUCK": "HÚT",
    "START": "BĐ",
}

ALGO_NOTES = {
    "BFS": "Mở rộng theo từng tầng độ sâu, đảm bảo tìm thấy lời giải có số bước ít nhất.",
    "DFS": "Đi sâu hết nhánh hiện tại rồi quay lui; tốn ít bộ nhớ hơn nhưng không đảm bảo ngắn nhất.",
    "UCS": "Luôn mở rộng trạng thái có tổng chi phí thấp nhất từ gốc, đảm bảo tối ưu theo trọng số.",
    "DLS": "Duyệt theo chiều sâu nhưng dừng ở độ sâu tối đa (limit) để tránh đi quá xa.",
    "IDS": "Chạy DLS lặp với limit tăng dần 0, 1, 2... giúp tiết kiệm bộ nhớ mà vẫn tối ưu số bước.",
    "Greedy": "Chọn nút có ước lượng tới đích h(n) nhỏ nhất; tìm rất nhanh nhưng chưa chắc tối ưu chi phí.",
    "A*": "Đánh giá f(n) = g(n) + h(n); tìm lời giải chi phí tối ưu và mở rộng ít trạng thái hơn UCS.",
    "RBFS": "Không lưu frontier/explored; chỉ dùng đệ quy theo f_limit và đường đi hiện tại.",
    "Hill Climbing": "Không lưu frontier/explored; chỉ giữ trạng thái hiện tại và chọn lân cận VALUE cao nhất.",
    "Simulated Annealing": "Không lưu frontier/explored; chấp nhận bước xấu theo exp(Δ/T) khi T còn cao.",
    "Local Beam Search": "Không lưu frontier/explored; chỉ giữ k trạng thái tốt nhất mỗi bước.",
    "AND-OR Search": "Không lưu frontier/explored; chỉ giữ path nhánh hiện tại để tránh lặp vô hạn.",
    "Partially Observable": "Tìm kiếm trên tập trạng thái niềm tin (quan sát một phần) bằng BFS hoặc DFS.",
    "Sensorless": "Tìm kế hoạch áp dụng đúng cho mọi trạng thái khả dĩ mà không cần cảm biến (BFS/DFS).",
}

ALGO_BADGES = {
    "BFS": "Ngắn nhất",
    "DFS": "Tìm sâu",
    "UCS": "Chi phí tối ưu",
    "DLS": "Giới hạn sâu",
    "IDS": "Lặp sâu",
    "Greedy": "Tham lam h(n)",
    "A*": "f = g + h",
    "RBFS": "Đệ quy f-limit",
    "Hill Climbing": "Leo đồi",
    "Simulated Annealing": "Tôi thép T",
    "Local Beam Search": "k trạng thái",
    "AND-OR Search": "If / Else",
    "Partially Observable": "Belief BFS/DFS",
    "Sensorless": "Không cảm biến",
}

GAME_OPTIONS = [
    ("puzzle", "8 Puzzle", "3×3", "Sắp xếp các số về trạng thái đích.", "puzzle", "blue"),
    ("vacuum", "Máy hút bụi", "2–10 phòng", "Điều khiển robot dọn sạch các phòng bẩn.", "vacuum", "purple"),
]


class SearchStudio:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Search Studio · Trực quan hóa thuật toán tìm kiếm")

        info = pygame.display.Info()
        scale = min((info.current_w - 72) / WIDTH, (info.current_h - 96) / HEIGHT, 1.0)
        if scale >= 0.99:
            win_size = (WIDTH, HEIGHT)
        else:
            win_size = (max(960, int(WIDTH * scale)), max(620, int(HEIGHT * scale)))

        self.window = pygame.display.set_mode(win_size, pygame.RESIZABLE)
        self.screen = pygame.Surface((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.fonts = FontSet()
        self.theme: Theme = LIGHT_THEME

        self.game = "puzzle"
        self.selected_algorithm = next(iter(ALGORITHMS))
        self.algorithm_offset = 0
        self.dls_limit = 10
        self.beam_k = 3
        self.and_or_mode = "erratic"
        self.belief_engine = "BFS"

        self.puzzle_state = eight_puzzle.scramble(10)
        self.puzzle_selected: int | None = None
        self.vacuum_count = 5
        self.vacuum_dirty = [True] * self.vacuum_count
        self.vacuum_start = 0

        self.results: dict[str, SearchResult | None] = {name: None for name in ALGORITHMS}
        self.elapsed_by_algorithm = {name: 0.0 for name in ALGORITHMS}
        self.frame_index = 0
        self.playing = False
        self.step_delay = 0.48
        self.elapsed = 0.0
        self.anim_time = 0.0
        self.notice = "BFS · Chọn trò chơi, tùy chỉnh đầu vào rồi nhấn Chạy."
        self.future: Future | None = None
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.job_version = 0

        self.buttons: list[tuple[pygame.Rect, str, object, str, str | None]] = []
        self.puzzle_cells: list[pygame.Rect] = []
        self.room_cells: list[pygame.Rect] = []
        self.step_chips: list[tuple[pygame.Rect, int]] = []
        self.open_menu: str | None = None
        self.menu_rect: pygame.Rect | None = None
        self.menu_items: list[tuple[pygame.Rect, object]] = []
        self._current_cursor = pygame.SYSTEM_CURSOR_ARROW

    def _accent(self, theme_key: str | None = None):
        key = theme_key or ALGORITHMS[self.selected_algorithm].get("theme", "blue")
        return self.theme.accents.get(key, self.theme.accents["blue"])

    def _toggle_theme(self):
        self.theme = DARK_THEME if self.theme.name == "light" else LIGHT_THEME

    def _invalidate(self, notice: str | None = None):
        self.job_version += 1
        if self.future is not None:
            self.future.cancel()
            self.future = None
        self.results = {name: None for name in ALGORITHMS}
        self.elapsed_by_algorithm = {name: 0.0 for name in ALGORITHMS}
        self.frame_index = 0
        self.playing = False
        if notice:
            self.notice = notice

    def _toggle_menu(self, menu_name: str):
        self.open_menu = None if self.open_menu == menu_name else menu_name

    def _set_game(self, game: str):
        self.open_menu = None
        if self.game != game:
            self.game = game
            self.puzzle_selected = None
            self._invalidate("Đã chuyển bài toán. Nhấn Chạy để biểu diễn thuật toán.")

    def _set_algorithm(self, algorithm: str):
        self.open_menu = None
        if algorithm != self.selected_algorithm:
            self.selected_algorithm = algorithm
            self._invalidate(f"Đã chọn thuật toán {algorithm}.")

    def _set_dls_limit(self, delta: int):
        new_limit = max(0, min(50, self.dls_limit + delta))
        if new_limit != self.dls_limit:
            self.dls_limit = new_limit
            self._invalidate(f"Đã đặt giới hạn độ sâu DLS = {self.dls_limit}.")

    def _set_beam_k(self, delta: int):
        new_k = max(2, min(8, self.beam_k + delta))
        if new_k != self.beam_k:
            self.beam_k = new_k
            self._invalidate(f"Đã đặt số beam k = {self.beam_k}.")

    def _set_and_or_mode(self, mode: str):
        if mode != self.and_or_mode:
            self.and_or_mode = mode
            self._invalidate(f"Đã chuyển chế độ môi trường sang {mode.title()}.")

    def _set_belief_engine(self, engine: str):
        if engine != self.belief_engine:
            self.belief_engine = engine
            self._invalidate(f"Đã chọn thuật toán nền {engine} cho tìm kiếm niềm tin.")

    def _active_algorithms(self):
        return [self.selected_algorithm]

    def _scroll_algorithms(self, delta: int):
        max_offset = max(0, len(ALGORITHMS) - 2)
        self.algorithm_offset = max(0, min(max_offset, self.algorithm_offset + delta * 2))

    @staticmethod
    def _is_solvable(state: tuple[int, ...]) -> bool:
        values = [value for value in state if value]
        inversions = sum(values[i] > values[j] for i in range(len(values)) for j in range(i + 1, len(values)))
        return inversions % 2 == 0

    def _run_search(self):
        if self.future and not self.future.done():
            return
        self.playing = False
        self.frame_index = 0
        selected = self._active_algorithms()
        algo_name = selected[0]
        algo_cfg = ALGORITHMS[algo_name]
        is_belief = bool(algo_cfg.get("uses_belief"))

        if self.game == "puzzle":
            if not is_belief and not self._is_solvable(self.puzzle_state):
                self._invalidate("Bảng này không giải được. Hãy đổi vị trí hai ô hoặc xáo trộn lại.")
                return
            start = tuple(self.puzzle_state)
            goal = eight_puzzle.GOAL
            next_states = eight_puzzle.successors
            is_goal = lambda state: state == goal
            cost_fn = eight_puzzle.action_cost
            heuristic_fn = eight_puzzle.heuristic
            value_fn = eight_puzzle.value
            random_state_fn = lambda: eight_puzzle.scramble(10)
        else:
            start = vacuum.make_start(self.vacuum_count, tuple(self.vacuum_dirty), self.vacuum_start)
            next_states = vacuum.successors
            is_goal = vacuum.is_goal
            cost_fn = vacuum.action_cost
            heuristic_fn = vacuum.heuristic
            value_fn = vacuum.value
            random_state_fn = lambda: vacuum.make_start(
                self.vacuum_count,
                tuple(bool(time.perf_counter_ns() & (1 << i)) for i in range(self.vacuum_count)),
                0,
            )

        self.job_version += 1
        version = self.job_version
        self.results = {name: None for name in ALGORITHMS}
        self.elapsed_by_algorithm = {name: 0.0 for name in ALGORITHMS}
        self.notice = f"Đang chạy {algo_name}…"

        def run_algorithm():
            results = {}
            durations = {}
            for name in selected:
                started = time.perf_counter()
                cfg = ALGORITHMS[name]
                if cfg.get("uses_belief"):
                    mode = str(cfg.get("belief_mode", "partial"))
                    if self.game == "puzzle":
                        init_belief = eight_puzzle.default_belief_state(mode)
                        res = cfg["search"](
                            init_belief,
                            eight_puzzle.belief_is_goal,
                            eight_puzzle.belief_successors,
                            engine=self.belief_engine,
                            max_depth=6 if self.belief_engine == "DFS" else None,
                        )
                    else:
                        init_belief = vacuum.default_belief_state(self.vacuum_count, mode)
                        res = cfg["search"](
                            init_belief,
                            vacuum.belief_is_goal,
                            vacuum.belief_successors,
                            engine=self.belief_engine,
                            max_depth=24 if self.belief_engine == "DFS" else None,
                        )
                elif cfg.get("uses_and_or"):
                    if self.game == "puzzle":
                        res = cfg["search"](
                            start,
                            is_goal,
                            eight_puzzle.and_or_actions,
                            eight_puzzle.and_or_results,
                            max_depth=14,
                            state_formatter=lambda s: str(s),
                        )
                    else:
                        mode = self.and_or_mode
                        res = cfg["search"](
                            start,
                            is_goal,
                            vacuum.and_or_actions,
                            lambda s, a, m=mode: vacuum.and_or_results(s, a, m),
                            max_depth=20,
                            state_formatter=vacuum.format_belief_state,
                        )
                elif cfg.get("uses_beam"):
                    res = cfg["search"](
                        start,
                        is_goal,
                        next_states,
                        value_fn=value_fn,
                        random_state_fn=random_state_fn,
                        k=self.beam_k,
                        max_steps=400,
                        seed=42,
                        cost_fn=cost_fn,
                    )
                elif cfg.get("uses_annealing"):
                    t0 = 2.0 if self.game == "puzzle" else 5.0
                    res = cfg["search"](
                        start,
                        is_goal,
                        next_states,
                        value_fn=value_fn,
                        cost_fn=cost_fn,
                        t0=t0,
                        alpha=0.99,
                        min_t=1e-4,
                        seed=42,
                    )
                elif cfg.get("uses_value"):
                    res = cfg["search"](
                        start,
                        is_goal,
                        next_states,
                        value_fn=value_fn,
                        cost_fn=cost_fn,
                    )
                elif cfg.get("uses_heuristic"):
                    res = cfg["search"](start, is_goal, next_states, heuristic_fn=heuristic_fn, cost_fn=cost_fn)
                elif cfg.get("uses_cost"):
                    res = cfg["search"](start, is_goal, next_states, cost_fn=cost_fn)
                elif cfg.get("uses_limit"):
                    res = cfg["search"](start, is_goal, next_states, limit=self.dls_limit)
                else:
                    res = cfg["search"](start, is_goal, next_states)
                if res is not None and not res.cutoff and res.total_cost is None:
                    res.total_cost = sum(cost_fn(action) for action in res.actions)
                results[name] = res
                durations[name] = time.perf_counter() - started
            return version, results, durations

        self.future = self.executor.submit(run_algorithm)

    def _poll_search(self):
        if not self.future or not self.future.done():
            return
        future, self.future = self.future, None
        try:
            version, results, durations = future.result()
        except Exception as exc:
            self.notice = f"Không thể chạy tìm kiếm: {exc}"
            return
        if version != self.job_version:
            return
        self.results.update(results)
        self.elapsed_by_algorithm.update(durations)
        if all(result is None for result in results.values()):
            algo_name = next(iter(results))
            if algo_name == "AND-OR Search" and self.game == "vacuum" and self.and_or_mode == "unreliable":
                self.notice = "AND-OR: không tồn tại kế hoạch đảm bảo trong môi trường Unreliable."
            else:
                self.notice = "Không tìm thấy lời giải trong không gian trạng thái này."
        else:
            algo_name = next(iter(results))
            res = results[algo_name]
            if res is not None and res.cutoff:
                lim = self.dls_limit if algo_name == "DLS" else 14
                self.notice = f"{algo_name} chạm giới hạn độ sâu (limit = {lim}). Hãy tăng limit hoặc thử bảng gần đích."
            elif res is not None and not res.reached_goal:
                if algo_name == "Hill Climbing":
                    self.notice = f"Hill Climbing dừng tại cực trị địa phương sau {len(res.actions)} bước."
                else:
                    self.notice = f"{algo_name} dừng sau {len(res.actions)} bước nhưng chưa đạt đích."
            else:
                steps = len(res.actions) if res else 0
                self.notice = f"{algo_name} đã tìm xong lời giải gồm {steps} bước. Nhấn Phát hoặc → để xem."

    def _play(self):
        active = [self.results[name] for name in self._active_algorithms()]
        if not any(active):
            self._run_search()
            return
        if all(result is None or result.cutoff for result in active):
            self.notice = f"Chưa có lời giải ở limit = {self.dls_limit}. Hãy tăng giới hạn độ sâu."
            return
        max_steps = max(len(result.actions) for result in active if result is not None)
        if not self.playing and self.frame_index >= max_steps:
            self.frame_index = 0
        self.playing = not self.playing
        self.elapsed = 0.0
        self.notice = "Đang phát hoạt ảnh lời giải." if self.playing else "Đã tạm dừng."

    def _step(self, delta: int = 1):
        active = [self.results[name] for name in self._active_algorithms()]
        if not any(active):
            if delta > 0:
                self._run_search()
            return
        if all(result is None or result.cutoff for result in active):
            return
        max_steps = max(len(result.actions) for result in active if result is not None)
        self.frame_index = max(0, min(max_steps, self.frame_index + delta))
        if self.frame_index >= max_steps:
            self.playing = False
            self.notice = "Đã đi hết lời giải."

    def _jump_to(self, step_idx: int):
        result = self.results.get(self.selected_algorithm)
        if result is None:
            return
        self.playing = False
        self.frame_index = max(0, min(len(result.actions), step_idx))
        self.notice = f"Đang xem bước {self.frame_index} / {len(result.actions)}."

    def _shuffle(self):
        if self.game == "puzzle":
            self.puzzle_state = eight_puzzle.scramble(10)
            self.puzzle_selected = None
            self._invalidate("Đã tạo bảng 8 Puzzle mới có lời giải.")
        else:
            self.vacuum_dirty = [True] * self.vacuum_count
            self.vacuum_start = 0
            self._invalidate("Đã làm bẩn tất cả phòng và đưa robot về phòng 1.")

    def _toggle_speed(self):
        self.step_delay = 0.20 if self.step_delay > 0.25 else 0.48

    def _set_room_count(self, delta: int):
        count = max(2, min(10, self.vacuum_count + delta))
        if count == self.vacuum_count:
            return
        old_dirty = self.vacuum_dirty
        self.vacuum_count = count
        self.vacuum_dirty = (old_dirty[:count] + [True] * count)[:count]
        self.vacuum_start = min(self.vacuum_start, count - 1)
        self._invalidate(f"Đã đổi số phòng thành {count}.")

    def _cycle_start(self):
        self.vacuum_start = (self.vacuum_start + 1) % self.vacuum_count
        self._invalidate(f"Robot bắt đầu tại phòng {self.vacuum_start + 1}.")

    def _click_puzzle_cell(self, index: int):
        if self.puzzle_selected is None:
            self.puzzle_selected = index
            return
        if self.puzzle_selected != index:
            board = list(self.puzzle_state)
            board[index], board[self.puzzle_selected] = board[self.puzzle_selected], board[index]
            self.puzzle_state = tuple(board)
            self._invalidate("Đã đổi vị trí hai ô.")
        self.puzzle_selected = None

    def _handle_click(self, position):
        if self.open_menu is not None:
            for rect, callback in self.menu_items:
                if rect.collidepoint(position):
                    callback()
                    return
            if self.menu_rect and self.menu_rect.collidepoint(position):
                return
            for rect, _label, callback, style, _icon in self.buttons:
                if style.startswith("dropdown") and rect.collidepoint(position):
                    callback()
                    return
            self.open_menu = None
            return

        for rect, _label, callback, _style, _icon in self.buttons:
            if rect.collidepoint(position):
                callback()
                return
        for rect, step_idx in self.step_chips:
            if rect.collidepoint(position):
                self._jump_to(step_idx)
                return
        if self.game == "puzzle":
            for index, rect in enumerate(self.puzzle_cells):
                if rect.collidepoint(position):
                    self._click_puzzle_cell(index)
                    return
        else:
            for index, rect in enumerate(self.room_cells):
                if rect.collidepoint(position):
                    self.vacuum_dirty[index] = not self.vacuum_dirty[index]
                    state_txt = "Bẩn" if self.vacuum_dirty[index] else "Sạch"
                    self._invalidate(f"Phòng {index + 1} đã chuyển sang {state_txt}.")
                    return

    def _update_cursor(self, mouse_pos):
        if self.open_menu is not None:
            interactive = any(rect.collidepoint(mouse_pos) for rect, _ in self.menu_items) or any(
                rect.collidepoint(mouse_pos) for rect, _l, _cb, style, _i in self.buttons if style.startswith("dropdown")
            )
        else:
            interactive = (
                any(rect.collidepoint(mouse_pos) for rect, *_ in self.buttons)
                or any(rect.collidepoint(mouse_pos) for rect, _ in self.step_chips)
                or (
                    any(rect.collidepoint(mouse_pos) for rect in self.puzzle_cells)
                    if self.game == "puzzle"
                    else any(rect.collidepoint(mouse_pos) for rect in self.room_cells)
                )
            )
        desired = pygame.SYSTEM_CURSOR_HAND if interactive else pygame.SYSTEM_CURSOR_ARROW
        if desired != self._current_cursor:
            self._current_cursor = desired
            pygame.mouse.set_cursor(desired)

    def run(self):
        running = True
        while running:
            dt = self.clock.tick(FPS) / 1000
            self.elapsed += dt
            self.anim_time += dt
            self._poll_search()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.VIDEORESIZE:
                    w = max(900, event.w)
                    h = max(580, event.h)
                    self.window = pygame.display.set_mode((w, h), pygame.RESIZABLE)
                elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                    self._handle_click(self._to_canvas(event.pos))
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        if self.open_menu is not None:
                            self.open_menu = None
                        else:
                            running = False
                    elif event.key == pygame.K_SPACE:
                        self._play()
                    elif event.key == pygame.K_RIGHT:
                        self._step(1)
                    elif event.key == pygame.K_LEFT:
                        self._step(-1)
                    elif event.key == pygame.K_r:
                        self._shuffle()
                    elif event.key == pygame.K_1:
                        self._set_game("puzzle")
                    elif event.key == pygame.K_2:
                        self._set_game("vacuum")

            if self.playing and self.elapsed >= self.step_delay:
                self.elapsed = 0.0
                self._step(1)

            mouse_pos = self._to_canvas(pygame.mouse.get_pos())
            self._draw(mouse_pos)
            self._update_cursor(mouse_pos)

            if self.window.get_size() == (WIDTH, HEIGHT):
                self.window.blit(self.screen, (0, 0))
            else:
                self.window.blit(pygame.transform.smoothscale(self.screen, self.window.get_size()), (0, 0))
            pygame.display.flip()

        self.executor.shutdown(wait=False, cancel_futures=True)
        pygame.quit()

    def _to_canvas(self, point):
        win_w, win_h = self.window.get_size()
        return (int(point[0] * WIDTH / max(1, win_w)), int(point[1] * HEIGHT / max(1, win_h)))

    def _draw(self, mouse_pos):
        self.screen.fill(self.theme.bg)
        self.buttons = []
        self.step_chips = []
        self.menu_rect = None
        self.menu_items = []
        self._draw_topbar(mouse_pos)
        self._draw_left_panel(mouse_pos)
        self._draw_right_panel(mouse_pos)
        self._draw_footer()
        if self.open_menu is not None:
            self._draw_dropdown_popover(mouse_pos)

    def _add_button(self, rect, label, callback, style="neutral", icon=None):
        self.buttons.append((pygame.Rect(rect), label, callback, style, icon))

    @staticmethod
    def _algo_icon(algo: str) -> str:
        mapping = {
            "BFS": "bfs",
            "DFS": "dfs",
            "UCS": "ucs",
            "DLS": "dls",
            "IDS": "ids",
            "Greedy": "greedy",
            "A*": "astar",
            "RBFS": "rbfs",
            "Hill Climbing": "hill",
            "Simulated Annealing": "anneal",
            "Local Beam Search": "beam",
            "AND-OR Search": "andor",
            "Partially Observable": "partial",
            "Sensorless": "sensorless",
        }
        return mapping.get(algo, f"dot_{ALGORITHMS[algo].get('theme', 'blue')}")

    def _draw_icon(self, icon_type: str, cx: int, cy: int, color: tuple[int, int, int]) -> None:
        dispatch = {
            "play": lambda: draw_play_icon(self.screen, cx, cy, color, size=4),
            "pause": lambda: draw_pause_icon(self.screen, cx, cy, color),
            "step": lambda: draw_step_icon(self.screen, cx, cy, color),
            "shuffle": lambda: draw_shuffle_icon(self.screen, cx, cy, color),
            "puzzle": lambda: draw_puzzle_icon(self.screen, cx, cy, color),
            "vacuum": lambda: draw_vacuum_icon(self.screen, cx, cy, color),
            "bfs": lambda: draw_bfs_icon(self.screen, cx, cy, color),
            "dfs": lambda: draw_dfs_icon(self.screen, cx, cy, color),
            "ucs": lambda: draw_ucs_icon(self.screen, cx, cy, color),
            "dls": lambda: draw_dls_icon(self.screen, cx, cy, color),
            "ids": lambda: draw_ids_icon(self.screen, cx, cy, color),
            "greedy": lambda: draw_greedy_icon(self.screen, cx, cy, color),
            "astar": lambda: draw_astar_icon(self.screen, cx, cy, color),
            "rbfs": lambda: draw_rbfs_icon(self.screen, cx, cy, color),
            "hill": lambda: draw_hill_icon(self.screen, cx, cy, color),
            "anneal": lambda: draw_anneal_icon(self.screen, cx, cy, color),
            "beam": lambda: draw_beam_icon(self.screen, cx, cy, color),
            "andor": lambda: draw_andor_icon(self.screen, cx, cy, color),
            "partial": lambda: draw_partial_icon(self.screen, cx, cy, color),
            "sensorless": lambda: draw_sensorless_icon(self.screen, cx, cy, color),
            "theme": lambda: draw_theme_icon(self.screen, cx, cy, color, self.theme.name == "dark"),
        }
        fn = dispatch.get(icon_type)
        if fn is not None:
            fn()
        elif icon_type.startswith("dot_"):
            dot_accent, _, _ = self._accent(icon_type.removeprefix("dot_"))
            pygame.draw.circle(self.screen, dot_accent, (cx, cy), 4)

    def _draw_topbar(self, mouse_pos):
        bar = pygame.Rect(24, 18, 1232, 74)
        draw_card(self.screen, bar, self.theme, radius=18)

        accent, _, _ = self._accent()
        draw_logo(self.screen, pygame.Rect(40, 35, 40, 40), accent, self.theme.white)
        self._text("Search Studio", self.fonts.brand, self.theme.ink, (90, 29))
        self._text("Trực quan hóa thuật toán", self.fonts.small, self.theme.muted, (91, 56))

        algo_icon = self._algo_icon(self.selected_algorithm)
        short_name = ALGORITHMS[self.selected_algorithm].get("short", self.selected_algorithm)
        self._add_button(
            (266, 35, 166, 40),
            short_name,
            lambda: self._toggle_menu("algorithm"),
            "dropdown_open_algo" if self.open_menu == "algorithm" else "dropdown_algo",
            algo_icon,
        )

        game_label = "8 Puzzle" if self.game == "puzzle" else "Máy hút bụi"
        game_icon = "puzzle" if self.game == "puzzle" else "vacuum"
        self._add_button(
            (442, 35, 168, 40),
            game_label,
            lambda: self._toggle_menu("game"),
            "dropdown_open_game" if self.open_menu == "game" else "dropdown_game",
            game_icon,
        )

        self._add_button((658, 35, 150, 40), f"Chạy {short_name}", self._run_search, "primary", "play")
        self._add_button(
            (818, 35, 108, 40),
            "Tạm dừng" if self.playing else "Phát",
            self._play,
            "soft_accent",
            "pause" if self.playing else "play",
        )
        self._add_button((936, 35, 104, 40), "Bước tiếp", lambda: self._step(1), "neutral", "step")
        self._add_button((1050, 35, 98, 40), "Xáo trộn", self._shuffle, "neutral", "shuffle")
        self._add_button((1158, 35, 44, 40), "2×" if self.step_delay < 0.25 else "1×", self._toggle_speed, "neutral")
        self._add_button((1210, 35, 34, 40), "", self._toggle_theme, "ghost", "theme")

        self._render_buttons(mouse_pos)

    def _solid_fill(self, key: str) -> tuple[int, int, int]:
        if self.theme.name == "dark":
            return {
                "blue": (37, 99, 235),
                "purple": (124, 58, 237),
                "green": (5, 150, 105),
                "amber": (217, 119, 6),
                "red": (225, 29, 72),
                "teal": (13, 148, 136),
                "indigo": (79, 70, 229),
                "cyan": (2, 132, 199),
                "orange": (234, 88, 12),
                "pink": (219, 39, 119),
                "lime": (101, 163, 13),
                "violet": (147, 51, 234),
                "sky": (3, 105, 161),
                "slate": (71, 85, 105),
            }.get(key, (37, 99, 235))
        return self._accent(key)[0]

    def _render_buttons(self, mouse_pos):
        accent, pale, border = self._accent()
        primary_fill = self._solid_fill("green")
        for rect, label, _cb, style, icon in self.buttons:
            hovered = rect.collidepoint(mouse_pos)
            outline = None
            radius = 11

            if style == "primary":
                fill = blend(primary_fill, self.theme.white, 0.12) if hovered else primary_fill
                ink = self.theme.white
            elif style == "soft_accent":
                fill = blend(pale, accent, 0.14) if hovered else pale
                ink = accent
                outline = border
            elif style == "ghost":
                fill = self.theme.hover if hovered else self.theme.card
                ink = self.theme.ink_soft
                radius = 9
            elif style.startswith("dropdown"):
                is_open = style.startswith("dropdown_open")
                fill = self.theme.hover if (hovered or is_open) else self.theme.card_alt
                ink = self.theme.ink
                outline = accent if is_open else (self.theme.line_strong if hovered else self.theme.line)
                radius = 14
            elif style == "purple":
                p_accent, p_pale, p_border = self.theme.accents["purple"]
                fill = blend(p_pale, p_accent, 0.12) if hovered else p_pale
                ink = p_accent
                outline = p_border
            else:
                fill = self.theme.hover if hovered else self.theme.card_alt
                ink = self.theme.ink
                outline = self.theme.line_strong if hovered else self.theme.line

            draw_rounded(self.screen, rect, fill, radius, outline=outline)

            if icon:
                icon_x = rect.x + 16 if label else rect.centerx
                icon_y = rect.centery
                icon_color = accent if style.startswith("dropdown") and style.endswith("algo") else (
                    self._accent("blue" if self.game == "puzzle" else "purple")[0]
                    if style.startswith("dropdown") and style.endswith("game")
                    else ink
                )
                self._draw_icon(icon, icon_x + (1 if icon not in ("play", "pause", "step", "shuffle", "theme") else 0), icon_y, icon_color)

                if label:
                    text_surf = self.fonts.small_sb.render(label, True, ink)
                    if style.startswith("dropdown"):
                        self.screen.blit(text_surf, (rect.x + 34, rect.centery - text_surf.get_height() // 2))
                        draw_chevron(self.screen, rect.right - 16, rect.centery, self.theme.muted, open_up=style.startswith("dropdown_open"))
                    else:
                        tx = rect.x + 27 + (rect.width - 31 - text_surf.get_width()) // 2
                        self.screen.blit(text_surf, (tx, rect.centery - text_surf.get_height() // 2))
            elif label:
                self._center(label, self.fonts.small_sb, ink, rect.center)

    def _draw_algo_group_popover(self, mouse_pos):
        left_groups = ["Uninformed Search", "Informed Search"]
        right_groups = ["Local Search", "Complex Environment Search"]
        group_labels = dict(ALGORITHM_GROUPS)
        by_group: dict[str, list[str]] = {g: [] for g, _ in ALGORITHM_GROUPS}
        for algo, cfg in ALGORITHMS.items():
            by_group.setdefault(cfg.get("group", "Uninformed Search"), []).append(algo)

        row_h = 48
        row_gap = 3
        grp_head_h = 24
        grp_gap = 12
        pad = 14
        top_title_h = 28

        def col_height(groups: list[str]) -> int:
            total = 0
            for idx, g in enumerate(groups):
                items = by_group.get(g, [])
                total += grp_head_h + (len(items) * row_h + max(0, len(items) - 1) * row_gap)
                if idx < len(groups) - 1:
                    total += grp_gap
            return total

        menu_w = 876
        menu_x = 196
        col_w = (menu_w - pad * 2 - 20) // 2
        menu_h = pad + top_title_h + max(col_height(left_groups), col_height(right_groups)) + pad
        menu_rect = pygame.Rect(menu_x, 84, menu_w, menu_h)
        self.menu_rect = menu_rect
        draw_popover(self.screen, menu_rect, self.theme, radius=16)

        self._text(f"Phân loại thuật toán tìm kiếm ({len(ALGORITHM_GROUPS)} nhóm)", self.fonts.small_sb, self.theme.muted, (menu_rect.x + 18, menu_rect.y + 12))
        div_x = menu_rect.x + pad + col_w + 10
        pygame.draw.line(self.screen, self.theme.line, (div_x, menu_rect.y + pad + top_title_h), (div_x, menu_rect.bottom - pad), 1)

        def draw_col(groups: list[str], x_start: int):
            y = menu_rect.y + pad + top_title_h
            for g in groups:
                items = by_group.get(g, [])
                if not items:
                    continue
                sub_vn = group_labels.get(g, "")
                self._text(f"{g}", self.fonts.micro, self.theme.ink_soft, (x_start + 8, y + 4))
                count_surf = self.fonts.micro.render(f"{len(items)}", True, self.theme.muted)
                c_rect = pygame.Rect(x_start + col_w - count_surf.get_width() - 18, y + 2, count_surf.get_width() + 12, 18)
                draw_rounded(self.screen, c_rect, self.theme.pill_track, 9)
                self.screen.blit(count_surf, (c_rect.x + 6, c_rect.y + 1))
                if sub_vn:
                    g_w = self.fonts.micro.size(g)[0]
                    self._text(f"· {sub_vn}", self.fonts.micro, self.theme.muted, (x_start + 14 + g_w, y + 4))
                y += grp_head_h
                for algo in items:
                    cfg = ALGORITHMS[algo]
                    row_rect = pygame.Rect(x_start + 2, y, col_w - 4, row_h)
                    self.menu_items.append((row_rect, lambda v=algo: self._set_algorithm(v)))
                    hovered = row_rect.collidepoint(mouse_pos)
                    selected = self.selected_algorithm == algo
                    opt_accent, opt_pale, opt_border = self._accent(cfg.get("theme", "blue"))

                    if hovered or selected:
                        draw_rounded(self.screen, row_rect, self.theme.hover if hovered else self.theme.card_alt, 10)

                    icon_col = opt_accent if (selected or hovered) else self.theme.ink_soft
                    self._draw_icon(self._algo_icon(algo), row_rect.x + 20, row_rect.y + 18, icon_col)

                    tx = row_rect.x + 40
                    title_surf = self.fonts.small_sb.render(algo, True, self.theme.ink)
                    self.screen.blit(title_surf, (tx, row_rect.y + 6))

                    badge = ALGO_BADGES.get(algo)
                    if badge:
                        b_surf = self.fonts.micro.render(badge, True, opt_accent if selected else self.theme.muted)
                        bx = tx + title_surf.get_width() + 8
                        bw = b_surf.get_width() + 12
                        if bx + bw < row_rect.right - 26:
                            b_rect = pygame.Rect(bx, row_rect.y + 6, bw, 18)
                            draw_rounded(self.screen, b_rect, opt_pale if selected else self.theme.pill_track, 9, outline=opt_border if selected else self.theme.line)
                            self.screen.blit(b_surf, (bx + 6, row_rect.y + 7))

                    sub_txt = cfg["subtitle"]
                    max_sub_w = row_rect.width - 70
                    while len(sub_txt) > 10 and self.fonts.micro.size(sub_txt)[0] > max_sub_w:
                        sub_txt = sub_txt[:-2].rstrip() + "…"
                    self._text(sub_txt, self.fonts.micro, self.theme.muted, (tx, row_rect.y + 27))

                    if selected:
                        draw_check_icon(self.screen, row_rect.right - 16, row_rect.centery, opt_accent)

                    y += row_h + row_gap
                y += grp_gap - row_gap

        draw_col(left_groups, menu_rect.x + pad)
        draw_col(right_groups, div_x + 10)

    def _draw_dropdown_popover(self, mouse_pos):
        if self.open_menu == "algorithm":
            self._draw_algo_group_popover(mouse_pos)
            return
        options = [
            (
                title,
                badge,
                desc,
                icon_type,
                theme_key,
                self.game == key,
                lambda g=key: self._set_game(g),
            )
            for key, title, badge, desc, icon_type, theme_key in GAME_OPTIONS
        ]
        menu_x, menu_w, header_text = 442, 360, "Chọn trò chơi"
        row_h, row_gap, header_h, pad = 62, 4, 36, 10
        menu_h = pad + header_h + len(options) * row_h + max(0, len(options) - 1) * row_gap + pad
        menu_rect = pygame.Rect(menu_x, 84, menu_w, menu_h)
        self.menu_rect = menu_rect
        draw_popover(self.screen, menu_rect, self.theme, radius=16)
        self._text(header_text, self.fonts.small_sb, self.theme.muted, (menu_rect.x + 18, menu_rect.y + 12))

        y = menu_rect.y + pad + header_h
        for title, badge, desc, icon_type, theme_key, selected, callback in options:
            row_rect = pygame.Rect(menu_rect.x + 8, y, menu_rect.width - 16, row_h)
            self.menu_items.append((row_rect, callback))
            hovered = row_rect.collidepoint(mouse_pos)
            opt_accent, opt_pale, opt_border = self._accent(theme_key)

            if hovered or selected:
                draw_rounded(self.screen, row_rect, self.theme.hover if hovered else self.theme.card_alt, 12)

            icon_col = opt_accent if (selected or hovered) else self.theme.ink_soft
            self._draw_icon(icon_type, row_rect.x + 22, row_rect.y + 22, icon_col)

            title_surf = self.fonts.body_sb.render(title, True, self.theme.ink)
            tx = row_rect.x + 44
            self.screen.blit(title_surf, (tx, row_rect.y + 10))
            if badge:
                badge_surf = self.fonts.micro.render(badge, True, opt_accent if selected else self.theme.muted)
                bw = badge_surf.get_width() + 16
                bx = tx + title_surf.get_width() + 10
                b_rect = pygame.Rect(bx, row_rect.y + 11, bw, 20)
                draw_rounded(self.screen, b_rect, opt_pale if selected else self.theme.pill_track, 10, outline=opt_border if selected else self.theme.line)
                self.screen.blit(badge_surf, (bx + 8, row_rect.y + 13))
            self._text(desc, self.fonts.small, self.theme.muted, (tx, row_rect.y + 34))
            if selected:
                draw_check_icon(self.screen, row_rect.right - 18, row_rect.centery, opt_accent)
            y += row_h + row_gap

    def _draw_left_panel(self, mouse_pos):
        card = pygame.Rect(24, 108, 416, 660)
        draw_card(self.screen, card, self.theme, radius=18)

        self._text("THIẾT LẬP ĐẦU VÀO", self.fonts.micro, self.theme.muted, (46, 128))
        if self.game == "puzzle":
            self._draw_puzzle_setup(mouse_pos)
        else:
            self._draw_vacuum_setup(mouse_pos)

        self._draw_algo_info_box(mouse_pos)

    def _draw_puzzle_setup(self, mouse_pos):
        self._text("8 Puzzle · Bảng 3×3", self.fonts.h2, self.theme.ink, (46, 146))

        solvable = self._is_solvable(self.puzzle_state)
        status_key = "green" if solvable else "red"
        s_accent, s_pale, s_border = self._accent(status_key)
        badge = pygame.Rect(274, 142, 144, 28)
        draw_rounded(self.screen, badge, s_pale, 14, outline=s_border)
        if solvable:
            draw_check_icon(self.screen, badge.x + 22, badge.centery, s_accent)
            self._text("Có lời giải", self.fonts.micro, s_accent, (badge.x + 34, badge.y + 6))
        else:
            draw_cross_icon(self.screen, badge.x + 16, badge.centery, s_accent)
            self._text("Không giải được", self.fonts.micro, s_accent, (badge.x + 26, badge.y + 6))

        self.puzzle_cells = []
        size, gap = 76, 10
        x0 = 24 + (416 - (3 * size + 2 * gap)) // 2
        y0 = 192
        b_accent, b_pale, _ = self._accent("blue")

        for idx, value in enumerate(self.puzzle_state):
            row, col = divmod(idx, 3)
            tile = pygame.Rect(x0 + col * (size + gap), y0 + row * (size + gap), size, size)
            self.puzzle_cells.append(tile)
            selected = idx == self.puzzle_selected
            hovered = tile.collidepoint(mouse_pos)

            if value == 0:
                if selected:
                    draw_rounded(self.screen, tile, b_pale, 14, outline=b_accent, width=2)
                    self._center("□", self.fonts.h2, b_accent, tile.center)
                else:
                    draw_dashed_rect(self.screen, tile, self.theme.empty_slot, 14)
                    if hovered:
                        self._center("□", self.fonts.small, self.theme.muted, tile.center)
            else:
                if not selected:
                    lip = pygame.Rect(tile.x, tile.y + 3, tile.width, tile.height)
                    draw_rounded(self.screen, lip, self.theme.tile_shadow, 14)
                fill = b_pale if selected else (self.theme.hover if hovered else self.theme.tile)
                outline = b_accent if selected else (self.theme.line_strong if hovered else self.theme.tile_edge)
                draw_rounded(self.screen, tile, fill, 14, outline=outline, width=2 if selected else 1)
                self._center(str(value), self.fonts.tile_sm, b_accent if selected else self.theme.ink, tile.center)

        if self.puzzle_selected is not None:
            sel_val = self.puzzle_state[self.puzzle_selected]
            hint = f"Đang chọn ô {sel_val if sel_val else 'trống'} · nhấn ô thứ hai để đổi chỗ"
            self._center(hint, self.fonts.small_sb, b_accent, (232, 456))
        else:
            self._center("Nhấn hai ô bất kỳ để đổi vị trí", self.fonts.small, self.theme.muted, (232, 456))

        pygame.draw.line(self.screen, self.theme.line, (46, 478), (418, 478), 1)

        self._text("TRẠNG THÁI ĐÍCH", self.fonts.micro, self.theme.muted, (46, 494))
        g_size, g_gap = 30, 4
        gx0, gy0 = 46, 516
        for idx, value in enumerate(eight_puzzle.GOAL):
            r, c = divmod(idx, 3)
            g_rect = pygame.Rect(gx0 + c * (g_size + g_gap), gy0 + r * (g_size + g_gap), g_size, g_size)
            if value:
                draw_rounded(self.screen, g_rect, self.theme.card_alt, 7, outline=self.theme.line)
                self._center(str(value), self.fonts.small_sb, self.theme.ink, g_rect.center)
            else:
                draw_rounded(self.screen, g_rect, self.theme.empty_slot, 7)

        self._text("Mục tiêu chuẩn", self.fonts.body_sb, self.theme.ink, (164, 514))
        self._text("Sắp xếp các số từ 1 đến 8", self.fonts.small, self.theme.muted, (164, 539))
        self._text("theo thứ tự và ô trống ở cuối.", self.fonts.small, self.theme.muted, (164, 558))
        self._text("Hệ thống tự kiểm tra tính giải được.", self.fonts.small, self.theme.muted, (164, 579))

    def _draw_vacuum_setup(self, mouse_pos):
        self._text("Máy hút bụi · Thiết lập nhà", self.fonts.h2, self.theme.ink, (46, 146))

        stepper_box = pygame.Rect(46, 186, 150, 38)
        draw_rounded(self.screen, stepper_box, self.theme.card_alt, 11, outline=self.theme.line)
        self._add_button((50, 190, 32, 30), "−", lambda: self._set_room_count(-1), "neutral")
        self._center(f"{self.vacuum_count} phòng", self.fonts.small_sb, self.theme.ink, stepper_box.center)
        self._add_button((160, 190, 32, 30), "+", lambda: self._set_room_count(1), "neutral")

        self._add_button(
            (206, 186, 212, 38),
            f"Robot bắt đầu · Phòng {self.vacuum_start + 1}",
            self._cycle_start,
            "purple",
        )
        self._render_buttons(mouse_pos)

        self.room_cells = []
        cols = self.vacuum_count if self.vacuum_count <= 4 else (self.vacuum_count + 1) // 2
        rows = 1 if self.vacuum_count <= 4 else 2
        gap = 10
        avail_w = 372
        room_w = min(84, (avail_w - (cols - 1) * gap) // cols)
        room_h = 120 if rows == 1 else 108

        g_accent, g_pale, g_border = self._accent("green")
        a_accent, a_pale, a_border = self._accent("amber")
        p_accent, _, _ = self._accent("purple")

        y_start = 310 if rows == 1 else 258
        for i in range(self.vacuum_count):
            row_idx = 0 if rows == 1 else i // cols
            col_idx = i if rows == 1 else i % cols
            row_count = cols if row_idx == 0 else (self.vacuum_count - cols)
            row_w = row_count * room_w + (row_count - 1) * gap
            x0 = 24 + (416 - row_w) // 2
            x = x0 + col_idx * (room_w + gap)
            y = y_start + row_idx * (room_h + 24)

            tile = pygame.Rect(x, y, room_w, room_h)
            self.room_cells.append(tile)
            hovered = tile.collidepoint(mouse_pos)
            clean = not self.vacuum_dirty[i]

            fill = g_pale if clean else a_pale
            if hovered:
                fill = blend(fill, self.theme.ink, 0.04)
            outline = g_accent if hovered and clean else (a_accent if hovered else (g_border if clean else a_border))
            draw_rounded(self.screen, tile, fill, 13, outline=outline, width=2 if hovered else 1)

            self._center(f"P{i + 1}", self.fonts.h2, self.theme.ink, (tile.centerx, tile.y + 28))

            if clean:
                pygame.draw.circle(self.screen, g_accent, (tile.centerx, tile.y + 56), 5, 2)
            else:
                for dx, dy in ((-7, 54), (0, 58), (7, 53)):
                    pygame.draw.circle(self.screen, a_accent, (tile.centerx + dx, tile.y + dy), 2)

            pill = pygame.Rect(tile.centerx - 24, tile.bottom - 32, 48, 22)
            draw_rounded(self.screen, pill, self._solid_fill("green" if clean else "amber"), 8)
            self._center("Sạch" if clean else "Bẩn", self.fonts.micro, self.theme.white, pill.center)

            if self.vacuum_start == i:
                r_badge = pygame.Rect(tile.centerx - 13, tile.y - 11, 26, 20)
                draw_rounded(self.screen, r_badge, p_accent, 7)
                self._center("R", self.fonts.micro, self.theme.white, r_badge.center)

        self._center("Nhấn vào phòng bất kỳ để đổi Sạch / Bẩn", self.fonts.small, self.theme.muted, (232, 574))

    def _draw_algo_info_box(self, mouse_pos):
        box = pygame.Rect(46, 616, 372, 130)
        draw_rounded(self.screen, box, self.theme.card_alt, 14, outline=self.theme.line)
        accent, pale, border = self._accent()
        cfg = ALGORITHMS[self.selected_algorithm]
        short_label = cfg.get("short", self.selected_algorithm)
        group_name = cfg.get("group", "")
        pygame.draw.rect(self.screen, accent, (box.x + 12, box.y + 16, 4, box.height - 32), border_radius=2)

        pill_surf = self.fonts.micro.render(short_label, True, accent)
        pw = max(54, pill_surf.get_width() + 18)
        pill = pygame.Rect(box.x + 26, box.y + 16, pw, 24)
        draw_rounded(self.screen, pill, pale, 8, outline=border)
        self.screen.blit(pill_surf, (pill.centerx - pill_surf.get_width() // 2, pill.centery - pill_surf.get_height() // 2))
        self._text(group_name, self.fonts.small_sb, self.theme.ink, (pill.right + 10, box.y + 19))

        subtitle = cfg["subtitle"]
        sub_txt = subtitle
        while len(sub_txt) > 10 and self.fonts.small.size(sub_txt)[0] > 332:
            sub_txt = sub_txt[:-2].rstrip() + "…"
        self._text(sub_txt, self.fonts.small, self.theme.ink_soft, (box.x + 26, box.y + 47))

        if self.selected_algorithm == "DLS":
            self._text("Giới hạn độ sâu (limit):", self.fonts.small_sb, self.theme.ink, (box.x + 26, box.y + 84))
            stepper = pygame.Rect(box.x + 206, box.y + 76, 148, 36)
            draw_rounded(self.screen, stepper, self.theme.card, 10, outline=self.theme.line)
            self._add_button((stepper.x + 4, stepper.y + 4, 30, 28), "−", lambda: self._set_dls_limit(-1), "neutral")
            self._center(str(self.dls_limit), self.fonts.body_sb, accent, stepper.center)
            self._add_button((stepper.right - 34, stepper.y + 4, 30, 28), "+", lambda: self._set_dls_limit(1), "neutral")
            self._render_buttons(mouse_pos)
            return

        if cfg.get("uses_beam"):
            self._text("Số trạng thái beam (k):", self.fonts.small_sb, self.theme.ink, (box.x + 26, box.y + 81))
            stepper = pygame.Rect(box.x + 206, box.y + 73, 148, 34)
            draw_rounded(self.screen, stepper, self.theme.card, 10, outline=self.theme.line)
            self._add_button((stepper.x + 4, stepper.y + 3, 30, 28), "−", lambda: self._set_beam_k(-1), "neutral")
            self._center(str(self.beam_k), self.fonts.body_sb, accent, stepper.center)
            self._add_button((stepper.right - 34, stepper.y + 3, 30, 28), "+", lambda: self._set_beam_k(1), "neutral")
            self._render_buttons(mouse_pos)
            self._text("Không lưu frontier / explored · giữ k nhánh.", self.fonts.micro, self.theme.muted, (box.x + 26, box.y + 110))
            return

        if cfg.get("uses_belief"):
            self._text("Thuật toán nền:", self.fonts.small_sb, self.theme.ink, (box.x + 26, box.y + 81))
            self._add_button(
                (box.x + 150, box.y + 74, 96, 32),
                "BFS",
                lambda: self._set_belief_engine("BFS"),
                "soft_accent" if self.belief_engine == "BFS" else "neutral",
            )
            self._add_button(
                (box.x + 254, box.y + 74, 96, 32),
                "DFS",
                lambda: self._set_belief_engine("DFS"),
                "soft_accent" if self.belief_engine == "DFS" else "neutral",
            )
            self._render_buttons(mouse_pos)
            hint_b = (
                "Dùng tập niềm tin mẫu 8 Puzzle (2/4 bảng)."
                if self.game == "puzzle"
                else "Vacuum Sensorless tự giới hạn 3 phòng để chạy nhanh."
            )
            self._text(hint_b, self.fonts.micro, self.theme.muted, (box.x + 26, box.y + 110))
            return

        if cfg.get("uses_and_or"):
            if self.game == "vacuum":
                self._text("Môi trường:", self.fonts.small_sb, self.theme.ink, (box.x + 26, box.y + 81))
                self._add_button(
                    (box.x + 124, box.y + 74, 108, 32),
                    "Erratic",
                    lambda: self._set_and_or_mode("erratic"),
                    "soft_accent" if self.and_or_mode == "erratic" else "neutral",
                )
                self._add_button(
                    (box.x + 240, box.y + 74, 114, 32),
                    "Unreliable",
                    lambda: self._set_and_or_mode("unreliable"),
                    "soft_accent" if self.and_or_mode == "unreliable" else "neutral",
                )
                self._render_buttons(mouse_pos)
                self._text("Không lưu frontier / explored · chỉ giữ path.", self.fonts.micro, self.theme.muted, (box.x + 26, box.y + 110))
                return
            note = "Đơn định (depth ≤ 14). Không lưu frontier / explored; chỉ giữ path nhánh."
            self._wrapped_text(note, self.fonts.small, self.theme.muted, pygame.Rect(box.x + 26, box.y + 74, 330, 48))
            return

        if self.selected_algorithm == "UCS":
            if self.game == "puzzle":
                note = "Trọng số 8 Puzzle: Lên / Xuống = 1 · Trái / Phải = 2. Luôn chọn đường có tổng chi phí nhỏ nhất."
            else:
                note = "Trọng số Máy hút bụi: Trái / Phải = 1 · Hút bụi = 2. Luôn chọn đường có tổng chi phí nhỏ nhất."
        elif self.selected_algorithm == "RBFS":
            if self.game == "puzzle":
                note = "Không lưu frontier/explored. h(n) = Σ(|Δhàng| + 2·|Δcột|)."
            else:
                note = "Không lưu frontier/explored. h(n) = 2 × số phòng bẩn."
        elif self.selected_algorithm in ("Greedy", "A*"):
            if self.game == "puzzle":
                note = "Heuristic h(n) = Σ(|Δhàng| + 2·|Δcột|). Trọng số: Lên/Xuống = 1 · Trái/Phải = 2."
            else:
                note = "Heuristic h(n) = 2 × số phòng bẩn. Trọng số: Trái/Phải = 1 · Hút bụi = 2."
        elif self.selected_algorithm == "Simulated Annealing":
            t0 = "2.0" if self.game == "puzzle" else "5.0"
            note = f"T0 = {t0}, α = 0.99, min_T = 1e-4. Không lưu frontier / explored."
        else:
            note = ALGO_NOTES.get(
                self.selected_algorithm,
                "Thuật toán tìm kiếm từ registry sẽ duyệt không gian trạng thái từ điểm bắt đầu.",
            )
        self._wrapped_text(note, self.fonts.small, self.theme.muted, pygame.Rect(box.x + 26, box.y + 74, 330, 48))

    def _draw_right_panel(self, mouse_pos):
        card = pygame.Rect(458, 108, 798, 660)
        draw_card(self.screen, card, self.theme, radius=18)

        name = self.selected_algorithm
        config = ALGORITHMS[name]
        accent, pale, border = self._accent()
        result = self.results.get(name)
        elapsed = self.elapsed_by_algorithm.get(name, 0.0)

        pill_surf = self.fonts.small_sb.render(name, True, accent)
        pw = max(58, pill_surf.get_width() + 24)
        pill = pygame.Rect(480, 126, pw, 28)
        draw_rounded(self.screen, pill, pale, 10, outline=border)
        self.screen.blit(pill_surf, (pill.centerx - pill_surf.get_width() // 2, pill.centery - pill_surf.get_height() // 2))
        sub_x = pill.right + 12
        max_sub_w = 1094 - sub_x
        sub_txt = config["subtitle"]
        while len(sub_txt) > 10 and self.fonts.body.size(sub_txt)[0] > max_sub_w:
            sub_txt = sub_txt[:-2].rstrip() + "…"
        self._text(sub_txt, self.fonts.body, self.theme.ink_soft, (sub_x, 130))

        if self.future and not self.future.done():
            dots = "." * (int(self.anim_time * 3) % 4)
            status_txt, s_key = f"Đang chạy{dots}", "blue"
        elif result is None:
            status_txt, s_key = "Chờ chạy", "neutral"
        elif result.cutoff:
            status_txt, s_key = "Chạm giới hạn", "amber"
        elif not result.reached_goal:
            status_txt, s_key = ("Cực trị cục bộ" if name == "Hill Climbing" else "Chưa đạt đích"), "amber"
        elif self.frame_index >= len(result.actions):
            status_txt, s_key = "Hoàn tất", "green"
        else:
            status_txt, s_key = f"Bước {self.frame_index} / {len(result.actions)}", config.get("theme", "blue")

        st_rect = pygame.Rect(1108, 126, 126, 28)
        if s_key == "neutral":
            draw_rounded(self.screen, st_rect, self.theme.card_alt, 14, outline=self.theme.line)
            self._center(status_txt, self.fonts.micro, self.theme.muted, st_rect.center)
        else:
            sa, sp, sb = self._accent(s_key)
            draw_rounded(self.screen, st_rect, sp, 14, outline=sb)
            if status_txt == "Hoàn tất":
                draw_check_icon(self.screen, st_rect.x + 28, st_rect.centery, sa)
                self._text(status_txt, self.fonts.micro, sa, (st_rect.x + 40, st_rect.y + 6))
            else:
                self._center(status_txt, self.fonts.micro, sa, st_rect.center)

        is_solved = result is not None and not result.cutoff
        cost_val = "—"
        if is_solved:
            total_cost = result.total_cost
            if total_cost is None:
                cost_fn = eight_puzzle.action_cost if self.game == "puzzle" else vacuum.action_cost
                total_cost = sum(cost_fn(a) for a in result.actions)
            cost_val = f"{total_cost:,}"

        step_label = "BƯỚC MẪU" if config.get("uses_and_or") else "SỐ BƯỚC"
        cost_label = "CHI PHÍ"
        if config.get("uses_belief"):
            cost_hint = f"nền {self.belief_engine}"
        elif config.get("uses_and_or"):
            cost_hint = "trọng số nhánh mẫu"
        else:
            cost_hint = "tổng trọng số"
        no_sets = config.get("no_frontier_explored", False)
        if no_sets:
            exp_hints = {
                "RBFS": "lần xét đệ quy",
                "Hill Climbing": "bước đánh giá",
                "Simulated Annealing": "lần thử bước",
                "Local Beam Search": "lần mở k nhánh",
                "AND-OR Search": "lần gọi OR",
            }
            exp_label = "VÒNG LẶP" if name == "Simulated Annealing" else "MỞ RỘNG"
            exp_hint = exp_hints.get(name, "lần xét trạng thái")
            gen_label = "ĐÃ SINH"
            gen_hint = "đếm (ko explored)"
        else:
            exp_label = "MỞ RỘNG"
            exp_hint = "trạng thái đã xét"
            gen_label = "ĐÃ THẤY"
            gen_hint = "trạng thái đã sinh"

        metrics = [
            (exp_label, f"{result.expanded:,}" if result else "—", exp_hint),
            (gen_label, f"{result.discovered:,}" if result else "—", gen_hint),
            (step_label, str(len(result.actions)) if is_solved else "—", "độ dài lời giải"),
            (cost_label, cost_val, cost_hint),
            ("THỜI GIAN", f"{elapsed * 1000:.1f} ms" if result else "—", "thời gian xử lý"),
        ]
        for idx, (label, val, hint) in enumerate(metrics):
            mx = 480 + idx * 153
            m_rect = pygame.Rect(mx, 168, 142, 86)
            draw_rounded(self.screen, m_rect, self.theme.card_alt, 14, outline=self.theme.line)
            pygame.draw.rect(self.screen, accent, (mx + 14, 168, 36, 3), border_radius=2)
            self._text(label, self.fonts.micro, self.theme.muted, (mx + 14, 178))
            self._text(val, self.fonts.kpi, accent if result else self.theme.muted, (mx + 14, 198))
            self._text(hint, self.fonts.micro, self.theme.muted, (mx + 14, 232))

        stage = pygame.Rect(480, 268, 754, 374)
        draw_stage_grid(self.screen, stage, self.theme, radius=16)

        if config.get("uses_belief"):
            if self.game == "puzzle":
                self._draw_belief_puzzle_stage(stage, result, accent, pale, border)
            else:
                self._draw_belief_vacuum_stage(stage, result, accent, pale, border)
        elif config.get("uses_and_or") and self.game == "vacuum":
            self._draw_and_or_vacuum_stage(stage, result, accent, pale, border)
        elif self.game == "puzzle":
            self._draw_puzzle_stage(stage, result, accent, pale, border)
        else:
            self._draw_vacuum_stage(stage, result, accent, pale, border)

        self._draw_timeline(result, accent, pale, border, mouse_pos)

    def _draw_puzzle_stage(self, stage: pygame.Rect, result: SearchResult | None, accent, pale, border):
        state = self.puzzle_state if result is None else result.states[min(self.frame_index, len(result.states) - 1)]
        prev_state = (
            result.states[self.frame_index - 1]
            if result is not None and self.frame_index > 0
            else None
        )
        moved_value = None
        if prev_state is not None:
            blank_prev = prev_state.index(0)
            moved_value = state[blank_prev]

        size, gap = 96, 10
        board_w = 3 * size + 2 * gap
        x0 = stage.x + 42
        y0 = stage.y + (stage.height - board_w) // 2

        g_accent, _, _ = self.theme.accents["green"]
        for idx, value in enumerate(state):
            r, c = divmod(idx, 3)
            tile = pygame.Rect(x0 + c * (size + gap), y0 + r * (size + gap), size, size)
            if value == 0:
                draw_dashed_rect(self.screen, tile, self.theme.empty_slot, 16)
            else:
                just_moved = value == moved_value
                in_goal = value == eight_puzzle.GOAL[idx]
                lip = pygame.Rect(tile.x, tile.y + 4, tile.width, tile.height)
                draw_rounded(self.screen, lip, blend(accent, self.theme.tile_shadow, 0.5) if just_moved else self.theme.tile_shadow, 16)
                fill = pale if just_moved else self.theme.tile
                outline = accent if just_moved else (border if in_goal else self.theme.tile_edge)
                draw_rounded(self.screen, tile, fill, 16, outline=outline, width=2 if just_moved else 1)
                self._center(str(value), self.fonts.tile_lg, accent if just_moved else self.theme.ink, tile.center)
                if in_goal:
                    pygame.draw.circle(self.screen, g_accent, (tile.right - 13, tile.top + 13), 4)

        panel = pygame.Rect(x0 + board_w + 36, y0, 326, board_w)
        draw_rounded(self.screen, panel, self.theme.card, 16, outline=self.theme.line)

        self._text("HÀNH ĐỘNG HIỆN TẠI", self.fonts.micro, self.theme.muted, (panel.x + 22, panel.y + 20))
        if result is None:
            action_code = "START"
            action_text = "Chưa mô phỏng"
            sub_text = f"Nhấn Chạy {self.selected_algorithm} để tìm lời giải"
        elif result.cutoff:
            action_code = "START"
            action_text = "CHẠM GIỚI HẠN"
            sub_text = f"Chưa thấy đích trong limit = {self.dls_limit}"
        elif self.frame_index == 0:
            action_code = "START"
            action_text = "BẮT ĐẦU"
            sub_text = f"Tìm thấy lời giải gồm {len(result.actions)} bước"
        else:
            action_code = str(result.actions[min(self.frame_index, len(result.actions)) - 1])
            action_text = ACTION_LABELS.get(action_code, action_code)
            step_w = eight_puzzle.action_cost(action_code)
            sub_text = (
                f"Ô số {moved_value} di chuyển (+{step_w})"
                if moved_value
                else f"Bước {self.frame_index} (+{step_w})"
            )

        icon_box = pygame.Rect(panel.x + 22, panel.y + 50, 56, 56)
        draw_rounded(self.screen, icon_box, pale, 14, outline=border)
        draw_direction_arrow(self.screen, icon_box.centerx, icon_box.centery, action_code, accent, radius=13)

        self._text(action_text, self.fonts.action_lg, accent if result else self.theme.ink, (panel.x + 92, panel.y + 53))
        if result is not None and not result.cutoff:
            idx_step = min(self.frame_index, len(result.actions))
            if ALGORITHMS[self.selected_algorithm].get("uses_heuristic"):
                g_val = sum(eight_puzzle.action_cost(a) for a in result.actions[:idx_step])
                h_val = eight_puzzle.heuristic(state)
                if self.selected_algorithm in ("A*", "RBFS"):
                    sub_text = f"g={g_val} · h={h_val} · f={g_val + h_val}"
                else:
                    sub_text = f"h(n) = {h_val} · chi phí g={g_val}"
            elif ALGORITHMS[self.selected_algorithm].get("uses_value") and result.meta:
                vals = result.meta.get("values") or []
                v_now = vals[idx_step] if idx_step < len(vals) else eight_puzzle.value(state)
                temps = result.meta.get("temps") or []
                if self.selected_algorithm == "Simulated Annealing" and idx_step < len(temps) and temps[idx_step] is not None:
                    sub_text = f"VALUE = {v_now} · T = {temps[idx_step]:.4f}"
                else:
                    sub_text = f"VALUE = {v_now}"
        self._text(sub_text, self.fonts.small, self.theme.muted, (panel.x + 92, panel.y + 84))

        pygame.draw.line(self.screen, self.theme.line, (panel.x + 22, panel.y + 128), (panel.right - 22, panel.y + 128), 1)

        correct_count = sum(1 for i, v in enumerate(state) if v != 0 and v == eight_puzzle.GOAL[i])
        self._text("ĐỘ KHỚP MỤC TIÊU", self.fonts.micro, self.theme.muted, (panel.x + 22, panel.y + 146))
        self._text(f"{correct_count} / 8 ô đúng vị trí", self.fonts.body_sb, self.theme.ink, (panel.x + 22, panel.y + 168))

        meter_bg = pygame.Rect(panel.x + 22, panel.y + 198, panel.width - 44, 10)
        draw_rounded(self.screen, meter_bg, self.theme.pill_track, 5)
        if correct_count > 0:
            fill_w = max(10, int(meter_bg.width * (correct_count / 8)))
            draw_rounded(self.screen, pygame.Rect(meter_bg.x, meter_bg.y, fill_w, meter_bg.height), g_accent, 5)

        pygame.draw.circle(self.screen, g_accent, (panel.x + 28, panel.y + 240), 4)
        self._text("Chấm xanh: ô đã đúng vị trí đích", self.fonts.small, self.theme.muted, (panel.x + 40, panel.y + 231))
        pygame.draw.rect(self.screen, pale, (panel.x + 22, panel.y + 260, 12, 12), border_radius=3)
        pygame.draw.rect(self.screen, accent, (panel.x + 22, panel.y + 260, 12, 12), width=1, border_radius=3)
        self._text("Viền màu: ô vừa di chuyển", self.fonts.small, self.theme.muted, (panel.x + 40, panel.y + 258))

    def _draw_vacuum_stage(self, stage: pygame.Rect, result: SearchResult | None, accent, pale, border):
        state = (
            vacuum.make_start(self.vacuum_count, tuple(self.vacuum_dirty), self.vacuum_start)
            if result is None
            else result.states[min(self.frame_index, len(result.states) - 1)]
        )
        position, dirty = state
        count = len(dirty)

        action_code = "START"
        if result is not None and self.frame_index > 0:
            action_code = str(result.actions[min(self.frame_index, len(result.actions)) - 1])

        gap = 10
        room_w = min(88, (stage.width - 64 - gap * (count - 1)) // count)
        total_w = room_w * count + gap * (count - 1)
        x0 = stage.centerx - total_w // 2
        y0 = stage.y + 106
        room_h = 154

        pygame.draw.line(self.screen, self.theme.line_strong, (x0 - 16, y0 + room_h + 12), (x0 + total_w + 16, y0 + room_h + 12), 2)

        g_accent, g_pale, g_border = self._accent("green")
        a_accent, a_pale, a_border = self._accent("amber")

        for i, is_dirty in enumerate(dirty):
            x = x0 + i * (room_w + gap)
            tile = pygame.Rect(x, y0, room_w, room_h)
            clean = not is_dirty
            is_robot = i == position

            fill = g_pale if clean else a_pale
            outline = accent if is_robot else (g_border if clean else a_border)
            draw_rounded(self.screen, tile, fill, 14, outline=outline, width=2 if is_robot else 1)

            self._center(f"Phòng {i + 1}" if room_w >= 72 else f"P{i + 1}", self.fonts.small_sb, self.theme.ink, (tile.centerx, tile.y + 24))

            if clean:
                pygame.draw.circle(self.screen, g_accent, (tile.centerx, tile.y + 72), 11, 2)
                pygame.draw.line(self.screen, g_accent, (tile.centerx - 4, tile.y + 72), (tile.centerx - 1, tile.y + 75), 2)
                pygame.draw.line(self.screen, g_accent, (tile.centerx - 1, tile.y + 75), (tile.centerx + 5, tile.y + 68), 2)
            else:
                for dx, dy, rad in ((-10, 68, 4), (0, 74, 5), (10, 66, 3), (-5, 81, 3), (7, 79, 4)):
                    pygame.draw.circle(self.screen, a_accent, (tile.centerx + dx, tile.y + dy), rad)

            pill_w = min(56, room_w - 12)
            pill = pygame.Rect(tile.centerx - pill_w // 2, tile.bottom - 34, pill_w, 22)
            draw_rounded(self.screen, pill, self._solid_fill("green" if clean else "amber"), 8)
            self._center("Sạch" if clean else "Bẩn", self.fonts.micro, self.theme.white, pill.center)

            if is_robot:
                draw_robot(self.screen, tile.centerx, tile.y - 22, accent, self.theme.white, sucking=(action_code == "SUCK"))

        action_label = ACTION_LABELS.get(action_code, action_code)
        step_w = vacuum.action_cost(action_code) if action_code != "START" else 0
        if result is None:
            cap_text = f"Vị trí hiện tại: Phòng {position + 1} · Sẵn sàng mô phỏng"
        elif result.cutoff:
            cap_text = f"DLS dừng tại limit = {self.dls_limit} · Hãy tăng giới hạn độ sâu"
        elif ALGORITHMS[self.selected_algorithm].get("uses_heuristic"):
            idx_step = min(self.frame_index, len(result.actions))
            g_val = sum(vacuum.action_cost(a) for a in result.actions[:idx_step])
            h_val = vacuum.heuristic(state)
            if self.selected_algorithm in ("A*", "RBFS"):
                cap_text = f"{action_label} · g={g_val}, h={h_val}, f={g_val + h_val}"
            else:
                cap_text = f"{action_label} · h={h_val}, g={g_val}"
        elif ALGORITHMS[self.selected_algorithm].get("uses_value") and result.meta:
            idx_step = min(self.frame_index, len(result.actions))
            vals = result.meta.get("values") or []
            v_now = vals[idx_step] if idx_step < len(vals) else vacuum.value(state)
            temps = result.meta.get("temps") or []
            if self.selected_algorithm == "Simulated Annealing" and idx_step < len(temps) and temps[idx_step] is not None:
                cap_text = f"{action_label} · VALUE={v_now}, T={temps[idx_step]:.4f}"
            else:
                cap_text = f"{action_label} · VALUE={v_now}"
        elif step_w:
            cap_text = f"Hành động: {action_label} (+{step_w}) · Robot ở Phòng {position + 1}"
        else:
            cap_text = f"Hành động: {action_label} · Robot ở Phòng {position + 1}"
        cap_pill = pygame.Rect(stage.centerx - 220, stage.bottom - 52, 440, 34)
        draw_rounded(self.screen, cap_pill, self.theme.card, 12, outline=border if result else self.theme.line)
        draw_direction_arrow(self.screen, cap_pill.x + 22, cap_pill.centery, action_code, accent if result else self.theme.muted, radius=8)
        self._center(cap_text, self.fonts.small_sb, accent if result else self.theme.ink_soft, (cap_pill.centerx + 10, cap_pill.centery))

    def _draw_mini_board(self, state: tuple[int, ...], x: int, y: int, size: int, gap: int, accent, is_goal: bool):
        g_accent, g_pale, g_border = self._accent("green")
        frame_w = 3 * size + 2 * gap + 14
        frame = pygame.Rect(x - 7, y - 7, frame_w, frame_w)
        draw_rounded(self.screen, frame, g_pale if is_goal else self.theme.card, 12, outline=g_accent if is_goal else self.theme.line, width=2 if is_goal else 1)
        for i, val in enumerate(state):
            r, c = divmod(i, 3)
            t = pygame.Rect(x + c * (size + gap), y + r * (size + gap), size, size)
            if val == 0:
                draw_rounded(self.screen, t, self.theme.empty_slot, 6)
            else:
                draw_rounded(self.screen, t, self.theme.card_alt, 6, outline=g_border if is_goal else self.theme.tile_edge)
                self._center(str(val), self.fonts.small_sb, g_accent if is_goal else self.theme.ink, t.center)

    def _draw_belief_puzzle_stage(self, stage: pygame.Rect, result: SearchResult | None, accent, pale, border):
        mode = str(ALGORITHMS[self.selected_algorithm].get("belief_mode", "partial"))
        if result is None:
            belief = eight_puzzle.default_belief_state(mode)
            action_code = "START"
            action_text = "Chưa mô phỏng"
        else:
            belief = result.states[min(self.frame_index, len(result.states) - 1)]
            if self.frame_index == 0:
                action_code = "START"
                action_text = "BẮT ĐẦU"
            else:
                action_code = str(result.actions[min(self.frame_index, len(result.actions)) - 1])
                action_text = ACTION_LABELS.get(action_code, action_code)

        boards = sorted(belief)
        max_show = min(4, len(boards))
        b_size, b_gap = 38, 4
        cell_total = 3 * b_size + 2 * b_gap + 14
        grid_gap = 20
        gx0 = stage.x + 42
        gy0 = stage.y + (stage.height - (2 * cell_total + grid_gap)) // 2

        for idx in range(max_show):
            r, c = divmod(idx, 2)
            bx = gx0 + c * (cell_total + grid_gap) + 7
            by = gy0 + r * (cell_total + grid_gap) + 7
            is_g = boards[idx] == eight_puzzle.GOAL
            self._draw_mini_board(boards[idx], bx, by, b_size, b_gap, accent, is_g)

        panel = pygame.Rect(gx0 + 2 * cell_total + grid_gap + 28, stage.y + 34, 344, stage.height - 68)
        draw_rounded(self.screen, panel, self.theme.card, 16, outline=self.theme.line)
        self._text("TẬP TRẠNG THÁI NIỀM TIN (BELIEF)", self.fonts.micro, self.theme.muted, (panel.x + 22, panel.y + 20))
        icon_box = pygame.Rect(panel.x + 22, panel.y + 48, 52, 52)
        draw_rounded(self.screen, icon_box, pale, 13, outline=border)
        draw_direction_arrow(self.screen, icon_box.centerx, icon_box.centery, action_code, accent, radius=12)
        self._text(action_text, self.fonts.action_lg, accent if result else self.theme.ink, (panel.x + 88, panel.y + 50))
        self._text(f"Nền: {self.belief_engine} · {len(boards)} trạng thái khả dĩ", self.fonts.small, self.theme.muted, (panel.x + 88, panel.y + 80))
        pygame.draw.line(self.screen, self.theme.line, (panel.x + 22, panel.y + 122), (panel.right - 22, panel.y + 122), 1)
        desc = (
            "Partially Observable (2 bảng mẫu) thu hẹp tập khả dĩ sau mỗi hành động."
            if mode == "partial"
            else "Sensorless (4 bảng mẫu) tìm chuỗi hành động đưa mọi bảng cùng về đích."
        )
        self._wrapped_text(desc, self.fonts.small, self.theme.ink_soft, pygame.Rect(panel.x + 22, panel.y + 138, panel.width - 44, 58))
        if result is not None and not result.cutoff:
            sizes = " → ".join(str(len(b)) for b in result.states[:8])
            if len(result.states) > 8:
                sizes += " → …"
            self._text("KÍCH THƯỚC TẬP BELIEF", self.fonts.micro, self.theme.muted, (panel.x + 22, panel.y + 216))
            self._text(sizes, self.fonts.body_sb, accent, (panel.x + 22, panel.y + 238))
        if len(boards) == 1 and boards[0] == eight_puzzle.GOAL:
            g_col = self._accent("green")[0]
            draw_check_icon(self.screen, panel.x + 28, panel.bottom - 29, g_col)
            self._text("Đã hội tụ về đúng trạng thái đích!", self.fonts.small_sb, g_col, (panel.x + 40, panel.bottom - 38))

    def _draw_belief_vacuum_stage(self, stage: pygame.Rect, result: SearchResult | None, accent, pale, border):
        mode = str(ALGORITHMS[self.selected_algorithm].get("belief_mode", "partial"))
        if result is None:
            belief = vacuum.default_belief_state(self.vacuum_count, mode)
            action_code = "START"
        else:
            belief = result.states[min(self.frame_index, len(result.states) - 1)]
            action_code = "START" if self.frame_index == 0 else str(result.actions[min(self.frame_index, len(result.actions)) - 1])

        states_list = sorted(belief)
        cols = 6 if len(states_list) > 12 else (4 if len(states_list) > 4 else max(1, len(states_list)))
        chip_w = min(114, (stage.width - 64 - (cols - 1) * 10) // cols)
        chip_h = 46 if len(states_list) > 12 else 58
        gap = 10
        rows = (len(states_list) + cols - 1) // cols
        grid_h = rows * chip_h + max(0, rows - 1) * gap
        y0 = stage.y + 42 + max(0, (stage.height - 116 - grid_h) // 2)

        g_accent, g_pale, g_border = self._accent("green")
        a_accent, a_pale, a_border = self._accent("amber")

        self._text(
            f"TẬP TRẠNG THÁI NIỀM TIN ({len(states_list)} trạng thái khả dĩ · Nền {self.belief_engine})",
            self.fonts.micro,
            self.theme.muted,
            (stage.x + 24, stage.y + 16),
        )

        for idx, st in enumerate(states_list[:24]):
            r, c = divmod(idx, cols)
            row_count = min(cols, len(states_list) - r * cols)
            row_w = row_count * chip_w + (row_count - 1) * gap
            x0 = stage.centerx - row_w // 2
            rect = pygame.Rect(x0 + c * (chip_w + gap), y0 + r * (chip_h + gap), chip_w, chip_h)
            is_g = vacuum.is_goal(st)
            draw_rounded(self.screen, rect, g_pale if is_g else self.theme.card, 10, outline=g_accent if is_g else self.theme.line, width=2 if is_g else 1)
            label = vacuum.format_belief_state(st)
            self._center(label, self.fonts.mono_sm, g_accent if is_g else self.theme.ink, (rect.centerx, rect.y + 16))
            pos, dirty = st
            dot_gap = 12
            dx0 = rect.centerx - ((len(dirty) - 1) * dot_gap) // 2
            for ri, is_d in enumerate(dirty):
                dx = dx0 + ri * dot_gap
                dy = rect.bottom - 14
                pygame.draw.circle(self.screen, a_accent if is_d else g_accent, (dx, dy), 4)
                if ri == pos:
                    pygame.draw.circle(self.screen, accent, (dx, dy), 6, 1)

        action_label = ACTION_LABELS.get(action_code, action_code)
        cap_text = (
            f"Sẵn sàng · {len(states_list)} trạng thái ban đầu ({mode})"
            if result is None
            else f"{action_label} · Còn {len(states_list)} trạng thái khả dĩ"
        )
        cap_pill = pygame.Rect(stage.centerx - 220, stage.bottom - 50, 440, 34)
        draw_rounded(self.screen, cap_pill, self.theme.card, 12, outline=border if result else self.theme.line)
        draw_direction_arrow(self.screen, cap_pill.x + 22, cap_pill.centery, action_code, accent if result else self.theme.muted, radius=8)
        self._center(cap_text, self.fonts.small_sb, accent if result else self.theme.ink_soft, (cap_pill.centerx + 10, cap_pill.centery))

    def _draw_and_or_vacuum_stage(self, stage: pygame.Rect, result: SearchResult | None, accent, pale, border):
        left_rect = pygame.Rect(stage.x, stage.y, 404, stage.height)
        state = (
            vacuum.make_start(self.vacuum_count, tuple(self.vacuum_dirty), self.vacuum_start)
            if result is None
            else result.states[min(self.frame_index, len(result.states) - 1)]
        )
        position, dirty = state
        count = len(dirty)
        action_code = "START" if (result is None or self.frame_index == 0) else str(result.actions[min(self.frame_index, len(result.actions)) - 1])

        gap = 8
        room_w = min(68, (left_rect.width - 36 - gap * (count - 1)) // count)
        total_w = room_w * count + gap * (count - 1)
        x0 = left_rect.centerx - total_w // 2
        y0 = stage.y + 106
        room_h = 140
        g_accent, g_pale, g_border = self._accent("green")
        a_accent, a_pale, a_border = self._accent("amber")

        self._text(f"NHÁNH MẪU ({self.and_or_mode.upper()})", self.fonts.micro, self.theme.muted, (left_rect.x + 20, stage.y + 18))
        for i, is_dirty in enumerate(dirty):
            x = x0 + i * (room_w + gap)
            tile = pygame.Rect(x, y0, room_w, room_h)
            clean = not is_dirty
            is_robot = i == position
            draw_rounded(self.screen, tile, g_pale if clean else a_pale, 12, outline=accent if is_robot else (g_border if clean else a_border), width=2 if is_robot else 1)
            self._center(f"P{i + 1}", self.fonts.small_sb, self.theme.ink, (tile.centerx, tile.y + 22))
            if clean:
                pygame.draw.circle(self.screen, g_accent, (tile.centerx, tile.y + 66), 9, 2)
            else:
                for dx, dy in ((-8, 64), (0, 69), (8, 63)):
                    pygame.draw.circle(self.screen, a_accent, (tile.centerx + dx, tile.y + dy), 3)
            pill = pygame.Rect(tile.centerx - 22, tile.bottom - 30, 44, 20)
            draw_rounded(self.screen, pill, self._solid_fill("green" if clean else "amber"), 7)
            self._center("Sạch" if clean else "Bẩn", self.fonts.micro, self.theme.white, pill.center)
            if is_robot:
                draw_robot(self.screen, tile.centerx, tile.y - 22, accent, self.theme.white, sucking=(action_code == "SUCK"))

        action_label = ACTION_LABELS.get(action_code, action_code)
        cap_pill = pygame.Rect(left_rect.x + 20, stage.bottom - 52, left_rect.width - 36, 34)
        draw_rounded(self.screen, cap_pill, self.theme.card, 12, outline=border if result else self.theme.line)
        self._center(f"Hành động mẫu: {action_label} · Phòng {position + 1}", self.fonts.small_sb, accent if result else self.theme.ink_soft, cap_pill.center)

        tree_panel = pygame.Rect(stage.x + 412, stage.y + 20, 322, stage.height - 40)
        draw_rounded(self.screen, tree_panel, self.theme.card, 14, outline=self.theme.line)
        self._text("KẾ HOẠCH ĐIỀU KIỆN (IF / ELSE)", self.fonts.micro, self.theme.muted, (tree_panel.x + 16, tree_panel.y + 14))
        if result is None:
            self._wrapped_text("Nhấn Chạy AND-OR để sinh cây kế hoạch điều kiện cho môi trường bất định.", self.fonts.small, self.theme.muted, pygame.Rect(tree_panel.x + 16, tree_panel.y + 48, tree_panel.width - 32, 60))
            return
        lines = (result.meta or {}).get("plan_lines") or []
        ly = tree_panel.y + 40
        for line in lines[:13]:
            if ly + 20 > tree_panel.bottom - 10:
                break
            col = g_accent if "GOAL" in line else (accent if ("if " in line or "else if " in line) else self.theme.ink)
            display = line.replace("✓", "")
            self._text(display[:38], self.fonts.mono_sm, col, (tree_panel.x + 16, ly))
            ly += 21

    def _draw_timeline(self, result: SearchResult | None, accent, pale, border, mouse_pos):
        self._text("LỘ TRÌNH HÀNH ĐỘNG", self.fonts.micro, self.theme.muted, (480, 656))
        solid_accent = self._solid_fill(ALGORITHMS[self.selected_algorithm].get("theme", "blue"))

        if result is None:
            info_surf = self.fonts.small.render(f"Chưa có dữ liệu · nhấn Chạy {self.selected_algorithm}", True, self.theme.muted)
            self.screen.blit(info_surf, (1234 - info_surf.get_width(), 654))
            bar = pygame.Rect(480, 678, 754, 6)
            draw_rounded(self.screen, bar, self.theme.pill_track, 3)
            empty_msg = pygame.Rect(480, 696, 754, 48)
            draw_rounded(self.screen, empty_msg, self.theme.card_alt, 12, outline=self.theme.line)
            self._center("Các bước lời giải sẽ hiển thị tại đây để bạn theo dõi hoặc nhảy đến từng bước.", self.fonts.small, self.theme.muted, empty_msg.center)
            return

        if result.cutoff:
            a_accent, a_pale, a_border = self._accent("amber")
            lim_val = self.dls_limit if self.selected_algorithm == "DLS" else 14
            info_surf = self.fonts.small.render(f"Chạm giới hạn độ sâu (limit = {lim_val})", True, a_accent)
            self.screen.blit(info_surf, (1234 - info_surf.get_width(), 654))
            bar = pygame.Rect(480, 678, 754, 6)
            draw_rounded(self.screen, bar, self.theme.pill_track, 3)
            cut_msg = pygame.Rect(480, 696, 754, 48)
            draw_rounded(self.screen, cut_msg, a_pale, 12, outline=a_border)
            msg_cut = (
                f"DLS đã dừng tại độ sâu limit = {self.dls_limit} mà chưa gặp đích. Hãy tăng giới hạn ở bảng bên trái."
                if self.selected_algorithm == "DLS"
                else f"{self.selected_algorithm} đã chạm giới hạn độ sâu {lim_val}. Hãy thử bảng gần đích hơn."
            )
            self._center(
                msg_cut,
                self.fonts.small_sb,
                a_accent,
                cut_msg.center,
            )
            return

        total = len(result.actions)
        idx = min(self.frame_index, total)
        prog_surf = self.fonts.small.render(f"Tiến trình: {idx} / {total} bước (nhấn vào bước để xem)", True, self.theme.muted)
        self.screen.blit(prog_surf, (1234 - prog_surf.get_width(), 654))

        bar = pygame.Rect(480, 678, 754, 6)
        draw_rounded(self.screen, bar, self.theme.pill_track, 3)
        if total > 0 and idx > 0:
            fill_w = max(8, int(bar.width * (idx / total)))
            draw_rounded(self.screen, pygame.Rect(bar.x, bar.y, fill_w, bar.height), accent, 3)
        elif total == 0:
            draw_rounded(self.screen, bar, accent, 3)

        all_steps = list(range(total + 1))
        max_visible = 9
        if len(all_steps) <= max_visible:
            visible = all_steps
        else:
            start = max(0, min(idx - max_visible // 2, len(all_steps) - max_visible))
            visible = all_steps[start : start + max_visible]

        chip_w, chip_gap = 78, 6
        x = 480
        y = 698
        for step_i in visible:
            c_rect = pygame.Rect(x, y, chip_w, 42)
            self.step_chips.append((c_rect, step_i))
            hovered = c_rect.collidepoint(mouse_pos)
            is_curr = step_i == idx
            is_past = step_i < idx

            if is_curr:
                fill, ink, out = solid_accent, self.theme.white, solid_accent
            elif is_past:
                fill, ink, out = pale, accent, border
            else:
                fill = self.theme.hover if hovered else self.theme.card_alt
                ink = self.theme.ink if hovered else self.theme.muted
                out = self.theme.line_strong if hovered else self.theme.line

            draw_rounded(self.screen, c_rect, fill, 10, outline=out)
            if step_i == 0:
                title = "BĐ"
                sub = "Gốc"
            else:
                act = str(result.actions[step_i - 1])
                title = ACTION_SHORT.get(act, act[:5])
                sub = f"#{step_i}"

            self._center(sub, self.fonts.mono_sm, ink if is_curr else self.theme.muted, (c_rect.centerx, c_rect.y + 12))
            self._center(title, self.fonts.micro, ink, (c_rect.centerx, c_rect.y + 28))
            x += chip_w + chip_gap

    def _draw_footer(self):
        notice_low = self.notice.lower()
        if "không giải được" in notice_low or "không thể" in notice_low or "không tìm thấy" in notice_low or "không tồn tại" in notice_low:
            dot_color, text_color = self._accent("red")[0], self._accent("red")[0]
        elif "chạm giới hạn" in notice_low or "tăng giới hạn" in notice_low or "cực trị" in notice_low or "chưa đạt đích" in notice_low:
            dot_color, text_color = self._accent("amber")[0], self._accent("amber")[0]
        elif "đang chạy" in notice_low:
            dot_color, text_color = self._accent("blue")[0], self._accent("blue")[0]
        elif "tìm xong" in notice_low or "hoàn tất" in notice_low or "hết lời giải" in notice_low:
            dot_color, text_color = self._accent("green")[0], self.theme.ink_soft
        else:
            dot_color, text_color = self.theme.muted, self.theme.ink_soft

        pygame.draw.circle(self.screen, dot_color, (34, 793), 4)
        self._text(self.notice[:92], self.fonts.small_sb, text_color, (46, 783))

        shortcuts = [
            ("Space", "Phát/Dừng"),
            ("←/→", "Bước"),
            ("R", "Xáo trộn"),
            ("1/2", "Đổi game"),
            ("Esc", "Thoát"),
        ]
        rendered_items = []
        total_w = 0
        for key, desc in shortcuts:
            key_surf = self.fonts.mono_sm.render(key, True, self.theme.ink)
            desc_surf = self.fonts.small.render(desc, True, self.theme.muted)
            kw = key_surf.get_width() + 12
            item_w = kw + 5 + desc_surf.get_width()
            rendered_items.append((key_surf, desc_surf, kw, item_w))
            total_w += item_w
        total_w += 14 * (len(rendered_items) - 1)

        x = 1256 - total_w
        y = 782
        for key_surf, desc_surf, kw, item_w in rendered_items:
            k_rect = pygame.Rect(x, y, kw, 22)
            draw_rounded(self.screen, k_rect, self.theme.key_bg, 6, outline=self.theme.key_border)
            self.screen.blit(key_surf, (x + 6, y + 4))
            self.screen.blit(desc_surf, (x + kw + 5, y + 2))
            x += item_w + 14

    def _wrapped_text(self, text: str, font: pygame.font.Font, color, rect: pygame.Rect):
        words = text.split()
        lines: list[str] = []
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if font.size(candidate)[0] <= rect.width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
        y = rect.y
        line_h = font.get_linesize() + 1
        for line in lines:
            if y + line_h > rect.bottom:
                break
            self._text(line, font, color, (rect.x, y))
            y += line_h

    def _text(self, value, font: pygame.font.Font, color, position):
        self.screen.blit(font.render(str(value), True, color), position)

    def _center(self, value, font: pygame.font.Font, color, position):
        surface = font.render(str(value), True, color)
        self.screen.blit(surface, surface.get_rect(center=position))


if __name__ == "__main__":
    SearchStudio().run()
