"""
maze_gui.py  --  the tkinter window for Maze Escape.

Run it with:
    python3 maze_gui.py

The window only shows the game and passes the player's keys to it. All the
rules live in maze_bfs.py, so this file stays short:
    * MenuScreen  - choose a difficulty
    * GameScreen  - draws the maze on a canvas and shows the numbers
    * MazeApp     - the window itself: keyboard input and the enemy timer

The enemy moves on a timer (one step every `tick_ms` milliseconds), the player
moves as fast as the keys are pressed.
"""

import tkinter as tk

from maze_bfs import DIFFICULTIES, LOST, PLAYING, WON, MazeGame

# ------------------------------------------------------------------ colours --

BG = "#101018"
PANEL_BG = "#191927"
CARD_BG = "#22223a"
CARD_HOVER = "#2e2e4d"
FLOOR = "#15151f"
WALL_FILL = "#333a5c"
WALL_EDGE = "#414a75"
PLAYER = "#43c6f0"
PLAYER_DOT = "#eafaff"
ENEMY = "#ef476f"
ENEMY_EYE = "#ffe3ea"
COIN = "#ffd166"
EXIT_OPEN = "#06d6a0"
EXIT_SHUT = "#3b3b52"
PATH_COLOUR = "#ff8fa3"
TEXT = "#ececf5"
MUTED = "#8f8fab"
GREEN = "#06d6a0"
RED = "#ef476f"

CANVAS_W = 780
CANVAS_H = 560

FONT_TITLE = ("Segoe UI", 30, "bold")
FONT_HEAD = ("Segoe UI", 13, "bold")
FONT_BODY = ("Segoe UI", 10)
FONT_SMALL = ("Segoe UI", 9)
FONT_BUTTON = ("Segoe UI", 11, "bold")


class MenuScreen(tk.Frame):
    """The start screen: pick a difficulty."""

    def __init__(self, app):
        super().__init__(app, bg=BG)
        self.app = app

        tk.Label(self, text="MAZE ESCAPE", bg=BG, fg=TEXT, font=FONT_TITLE).pack(
            pady=(34, 2))
        tk.Label(
            self,
            text="Collect every coin, then reach the exit.\n"
                 "Don't let the hunters catch you.",
            bg=BG, fg=MUTED, font=FONT_BODY, justify="center",
        ).pack(pady=(0, 22))

        for key in ("easy", "medium", "hard"):
            info = DIFFICULTIES[key]
            button = tk.Button(
                self,
                text="%s\n%s" % (info["name"].upper(), info["summary"]),
                font=FONT_BUTTON, bg=CARD_BG, fg=TEXT,
                activebackground=CARD_HOVER, activeforeground=TEXT,
                relief="flat", bd=0, highlightthickness=0, width=44,
                pady=9, cursor="hand2",
                command=lambda k=key: app.start_game(k),
            )
            button.pack(pady=5)
            button.bind("<Enter>", lambda e, b=button: b.config(bg=CARD_HOVER))
            button.bind("<Leave>", lambda e, b=button: b.config(bg=CARD_BG))

        tk.Label(
            self,
            text="Move: arrow keys or W A S D      Restart: R\n"
                 "Show hunter path: P      Menu: Esc",
            bg=BG, fg=MUTED, font=FONT_SMALL, justify="center",
        ).pack(pady=(24, 4))


class GameScreen(tk.Frame):
    """The maze, drawn on a canvas, plus a panel with the numbers."""

    def __init__(self, app):
        super().__init__(app, bg=BG)
        self.app = app

        self.canvas = tk.Canvas(self, width=CANVAS_W, height=CANVAS_H,
                                bg=FLOOR, highlightthickness=0, bd=0)
        self.canvas.grid(row=0, column=0, padx=(18, 10), pady=18)

        panel = tk.Frame(self, bg=PANEL_BG, width=252)
        panel.grid(row=0, column=1, padx=(0, 18), pady=18, sticky="ns")
        panel.pack_propagate(False)
        self.panel = panel

        tk.Label(panel, text="MAZE ESCAPE", bg=PANEL_BG, fg=TEXT,
                 font=FONT_HEAD).pack(anchor="w", padx=16, pady=(16, 2))

        self.values = {}
        for title in ("Difficulty", "Coins", "Your steps", "Hunters",
                      "Nearest hunter"):
            row = tk.Frame(panel, bg=PANEL_BG)
            row.pack(fill="x", padx=16, pady=3)
            tk.Label(row, text=title, bg=PANEL_BG, fg=MUTED,
                     font=FONT_SMALL).pack(side="left")
            value = tk.Label(row, text="-", bg=PANEL_BG, fg=TEXT, font=FONT_BODY)
            value.pack(side="right")
            self.values[title] = value

        tk.Frame(panel, bg=CARD_BG, height=1).pack(fill="x", padx=16, pady=14)

        self.status_label = tk.Label(panel, text="Collect the coins, then run to the exit.",
                                     bg=PANEL_BG, fg=TEXT, font=FONT_SMALL,
                                     wraplength=210, justify="left")
        self.status_label.pack(anchor="w", padx=16, pady=(0, 14))

        self.path_button = self._panel_button(panel, "Show hunter path  (P)",
                                              app.toggle_path)
        self._panel_button(panel, "Restart  (R)", app.restart)
        self._panel_button(panel, "Menu  (Esc)", app.show_menu)

        # small colour legend
        legend = tk.Frame(panel, bg=PANEL_BG)
        legend.pack(anchor="w", padx=16, pady=(16, 0))
        for text, colour in (("you", PLAYER), ("hunter", ENEMY),
                             ("coin", COIN), ("exit", EXIT_OPEN)):
            line = tk.Frame(legend, bg=PANEL_BG)
            line.pack(anchor="w", pady=1)
            tk.Label(line, text="\u25cf", bg=PANEL_BG, fg=colour,
                     font=FONT_SMALL).pack(side="left")
            tk.Label(line, text=text, bg=PANEL_BG, fg=MUTED,
                     font=FONT_SMALL).pack(side="left", padx=(5, 0))

        self.cell = 40
        self.offset_x = 0
        self.offset_y = 0

    @staticmethod
    def _panel_button(parent, text, command):
        button = tk.Button(parent, text=text, command=command, font=FONT_SMALL,
                           bg=CARD_BG, fg=TEXT, activebackground=CARD_HOVER,
                           activeforeground=TEXT, relief="flat", bd=0,
                           highlightthickness=0, cursor="hand2", pady=6)
        button.pack(fill="x", padx=16, pady=3)
        button.bind("<Enter>", lambda e, b=button: b.config(bg=CARD_HOVER))
        button.bind("<Leave>", lambda e, b=button: b.config(bg=CARD_BG))
        return button

    # -- sizing ------------------------------------------------------------

    def prepare(self, game):
        """Pick a cell size that fits the current maze inside the canvas."""
        self.cell = min(CANVAS_W // game.width, CANVAS_H // game.height)
        self.offset_x = (CANVAS_W - self.cell * game.width) // 2
        self.offset_y = (CANVAS_H - self.cell * game.height) // 2

    def set_path_button(self, shown):
        self.path_button.config(text="Hide hunter path  (P)" if shown
                                else "Show hunter path  (P)")

    # -- drawing -----------------------------------------------------------

    def draw(self, game, show_path):
        """Draw the whole scene from scratch: the state of the game is the
        only input, so a redraw can never get out of sync with the rules."""
        canvas = self.canvas
        canvas.delete("all")

        cell = self.cell
        ox, oy = self.offset_x, self.offset_y

        # floor of the whole board
        canvas.create_rectangle(ox, oy, ox + cell * game.width,
                                oy + cell * game.height, fill=FLOOR, width=0)

        # walls
        for row, col in game.walls:
            x0, y0 = ox + col * cell, oy + row * cell
            canvas.create_rectangle(x0, y0, x0 + cell, y0 + cell,
                                    fill=WALL_FILL, outline=WALL_EDGE, width=1)

        # exit
        exit_row, exit_col = game.exit_cell
        x0, y0 = ox + exit_col * cell, oy + exit_row * cell
        is_open = game.exit_is_open()
        canvas.create_rectangle(x0 + 2, y0 + 2, x0 + cell - 2, y0 + cell - 2,
                                fill=EXIT_OPEN if is_open else EXIT_SHUT, width=0)
        canvas.create_text(x0 + cell / 2, y0 + cell / 2, text="EXIT",
                           fill="#06120e" if is_open else MUTED,
                           font=("Segoe UI", max(7, cell // 5), "bold"))

        # coins
        radius = cell * 0.22
        for row, col in game.coins:
            cx, cy = ox + col * cell + cell / 2, oy + row * cell + cell / 2
            canvas.create_oval(cx - radius, cy - radius, cx + radius, cy + radius,
                               fill=COIN, width=0)

        # the path of every hunter (optional, toggled with P)
        if show_path:
            for path in game.plan_paths():
                if len(path) > 1:
                    points = []
                    for row, col in path:
                        points.append(ox + col * cell + cell / 2)
                        points.append(oy + row * cell + cell / 2)
                    canvas.create_line(*points, fill=PATH_COLOUR, width=2,
                                       dash=(3, 4), arrow="last")

        # hunters
        for row, col in game.enemies:
            cx, cy = ox + col * cell + cell / 2, oy + row * cell + cell / 2
            r = cell * 0.38
            canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill=ENEMY, width=0)
            eye = cell * 0.09
            for dx in (-cell * 0.13, cell * 0.13):
                canvas.create_oval(cx + dx - eye, cy - eye * 1.4,
                                   cx + dx + eye, cy + eye * 0.6,
                                   fill=ENEMY_EYE, width=0)

        # player
        row, col = game.player
        cx, cy = ox + col * cell + cell / 2, oy + row * cell + cell / 2
        r = cell * 0.38
        canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill=PLAYER, width=0)
        inner = cell * 0.14
        canvas.create_oval(cx - inner, cy - inner, cx + inner, cy + inner,
                           fill=PLAYER_DOT, width=0)

        if game.status != PLAYING:
            self._draw_end_banner(game)

    def _draw_end_banner(self, game):
        """A dark layer with the result, drawn on top of everything."""
        canvas = self.canvas
        canvas.create_rectangle(0, 0, CANVAS_W, CANVAS_H, fill="#000000",
                                stipple="gray50", width=0)
        won = game.status == WON
        canvas.create_text(CANVAS_W / 2, CANVAS_H / 2 - 22,
                           text="YOU ESCAPED!" if won else "CAUGHT!",
                           fill=GREEN if won else RED,
                           font=("Segoe UI", 34, "bold"))
        canvas.create_text(CANVAS_W / 2, CANVAS_H / 2 + 26,
                           text="R  play again        Esc  menu",
                           fill=TEXT, font=FONT_BODY)

    # -- the numbers on the panel -----------------------------------------

    def update_info(self, game):
        self.values["Difficulty"].config(text=DIFFICULTIES[game.difficulty]["name"])
        total_coins = len(game.coin_cells)
        self.values["Coins"].config(
            text="%d / %d" % (total_coins - len(game.coins), total_coins))
        self.values["Your steps"].config(text=str(game.steps))
        self.values["Hunters"].config(text=str(len(game.enemies)))

        distance = game.nearest_enemy_distance()
        self.values["Nearest hunter"].config(
            text="-" if distance is None else "%d steps" % distance)

        if game.status == WON:
            self.status_label.config(text="You reached the exit. Well played.",
                                     fg=GREEN)
        elif game.status == LOST:
            self.status_label.config(text="A hunter caught you. Press R to retry.",
                                     fg=RED)
        elif game.coins:
            self.status_label.config(
                text="Coins left: %d. The exit is locked until you take them all."
                     % len(game.coins), fg=TEXT)
        else:
            self.status_label.config(
                text="All coins collected. The exit is open, run!", fg=GREEN)


class MazeApp(tk.Tk):
    """The window: it owns the game object, the timer and the keyboard."""

    def __init__(self):
        super().__init__()
        self.title("Maze Escape")
        self.configure(bg=BG)
        self.resizable(False, False)

        self.game = None
        self.tick_job = None
        self.show_path = False

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.menu_screen = MenuScreen(self)
        self.game_screen = GameScreen(self)
        self.menu_screen.grid(row=0, column=0, sticky="nsew")
        self.game_screen.grid(row=0, column=0, sticky="nsew")
        self.game_screen.grid_remove()

        self._bind_keys()
        self.geometry("")

    # -- screens -----------------------------------------------------------

    def show_menu(self):
        self._stop_tick()
        self.game = None
        self.game_screen.grid_remove()
        self.menu_screen.grid()
        self.geometry("")

    def start_game(self, difficulty):
        self.game = MazeGame(difficulty)
        self.show_path = False
        self.game_screen.set_path_button(False)
        self.menu_screen.grid_remove()
        self.game_screen.grid()
        self.game_screen.prepare(self.game)
        self.geometry("")
        self.refresh()
        self._stop_tick()
        self._schedule_tick()
        self.focus_force()

    def restart(self):
        if self.game is None:
            return
        self._stop_tick()
        self.game.reset()
        self.refresh()
        self._schedule_tick()

    def toggle_path(self):
        if self.game is None:
            return
        self.show_path = not self.show_path
        self.game_screen.set_path_button(self.show_path)
        self.refresh()

    # -- input -------------------------------------------------------------

    def _bind_keys(self):
        moves = {
            "<Up>": (-1, 0), "<w>": (-1, 0), "<W>": (-1, 0),
            "<Down>": (1, 0), "<s>": (1, 0), "<S>": (1, 0),
            "<Left>": (0, -1), "<a>": (0, -1), "<A>": (0, -1),
            "<Right>": (0, 1), "<d>": (0, 1), "<D>": (0, 1),
        }
        for sequence, (d_row, d_col) in moves.items():
            self.bind(sequence, lambda event, r=d_row, c=d_col: self.on_move(r, c))

        self.bind("<r>", lambda event: self.restart())
        self.bind("<R>", lambda event: self.restart())
        self.bind("<p>", lambda event: self.toggle_path())
        self.bind("<P>", lambda event: self.toggle_path())
        self.bind("<Escape>", lambda event: self.show_menu())

    def on_move(self, d_row, d_col):
        if self.game is None or self.game.status != PLAYING:
            return
        if self.game.move_player(d_row, d_col):
            self.refresh()
            if self.game.status != PLAYING:
                self._stop_tick()

    # -- the enemy timer ---------------------------------------------------

    def _schedule_tick(self):
        self.tick_job = self.after(self.game.tick_ms, self._on_tick)

    def _stop_tick(self):
        if self.tick_job is not None:
            self.after_cancel(self.tick_job)
            self.tick_job = None

    def _on_tick(self):
        self.tick_job = None
        if self.game is None or self.game.status != PLAYING:
            return
        self.game.tick()          # every hunter takes one step
        self.refresh()
        if self.game.status == PLAYING:
            self._schedule_tick()

    # -- redraw ------------------------------------------------------------

    def refresh(self):
        if self.game is None:
            return
        self.game_screen.draw(self.game, self.show_path)
        self.game_screen.update_info(self.game)


if __name__ == "__main__":
    MazeApp().mainloop()
