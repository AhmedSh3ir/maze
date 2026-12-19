"""
maze_bfs.py  --  Maze Escape: the game rules and the hunters' pathfinding.

The hunters find the shortest path to the player with Breadth-First Search
(BFS). This file has no GUI code, so it can be imported and tested alone.

Board characters
    '#'  wall
    '.'  floor
    'P'  where the player starts
    'E'  where a hunter starts
    'C'  a coin the player must collect
    'X'  the exit; it stays closed until every coin is collected

Grid coordinates are (row, column) tuples, starting at (0, 0) in the top-left
corner.
"""

from collections import deque

# ---------------------------------------------------------------- constants --

WALL = "#"
FLOOR = "."
PLAYER_START = "P"
ENEMY_START = "E"
COIN = "C"
EXIT = "X"

# Up, down, left, right. The order is fixed so the same maze always gives
# the same path.
DIRECTIONS = ((-1, 0), (1, 0), (0, -1), (0, 1))

PLAYING = "playing"
WON = "won"
LOST = "lost"

# ------------------------------------------------------------------- mazes --

# Every row of a maze must have the same length.
EASY_MAP = [
    "###############",
    "#P............#",
    "#.###..###.##.#",
    "#....#........#",
    "##..##...####.#",
    "#......C.#....#",
    "#..####..##...#",
    "#..C...#......#",
    "####..###..#..#",
    "#E...........X#",
    "###############",
]

MEDIUM_MAP = [
    "###################",
    "#P................#",
    "#.####..##..####..#",
    "#.....#....C......#",
    "###..###..#..###..#",
    "#..........#......#",
    "#..###..#####..##.#",
    "#...C....#........#",
    "##..##..###..####.#",
    "#...#...........E.#",
    "#.###..##..####...#",
    "#E.......C....#..X#",
    "###################",
]

HARD_MAP = [
    "#######################",
    "#P....................#",
    "#.#####..###..#####...#",
    "#.......#.....C.......#",
    "###..####..##...####..#",
    "#.............#.....E.#",
    "#..####..######...###.#",
    "#....#............#.C.#",
    "##..###..##..#####..###",
    "#...C......#..........#",
    "#..#####..####..####..#",
    "#......#.......E......#",
    "##....###..#####..###.#",
    "#E.#......C.........#X#",
    "#######################",
]

# Difficulty changes the map, the number of hunters and the hunters' speed.
DIFFICULTIES = {
    "easy": {
        "name": "Easy",
        "map": EASY_MAP,
        "tick_ms": 600,
        "summary": "small maze  -  1 hunter  -  one step every 0.60 s",
    },
    "medium": {
        "name": "Medium",
        "map": MEDIUM_MAP,
        "tick_ms": 420,
        "summary": "bigger maze  -  2 hunters  -  one step every 0.42 s",
    },
    "hard": {
        "name": "Hard",
        "map": HARD_MAP,
        "tick_ms": 300,
        "summary": "largest maze  -  3 hunters  -  one step every 0.30 s",
    },
}

# --------------------------------------------------------------------- BFS --

def bfs_shortest_path(start, goal, is_blocked):
    """Breadth-first search from `start` to `goal`.

    `is_blocked(cell)` returns True for a cell the search may not enter.
    Returns (path, explored): the path from start to goal (empty if the goal
    cannot be reached) and how many cells were taken out of the queue.

    The queue is FIFO, so cells are visited in order of their distance from
    the start. The first time we reach the goal, it is by the fewest steps.
    """
    if start == goal:
        return [start], 1

    queue = deque([start])
    came_from = {start: None}       # cell -> the cell we came from
    explored = 0

    while queue:
        current = queue.popleft()
        explored += 1

        for d_row, d_col in DIRECTIONS:
            neighbour = (current[0] + d_row, current[1] + d_col)
            if neighbour in came_from:
                continue
            if is_blocked(neighbour):
                continue
            came_from[neighbour] = current
            if neighbour == goal:
                return _rebuild_path(came_from, goal), explored
            queue.append(neighbour)

    return [], explored


def _rebuild_path(came_from, goal):
    """Follow the 'came from' links back to the start, then reverse."""
    path = [goal]
    cell = goal
    while came_from[cell] is not None:
        cell = came_from[cell]
        path.append(cell)
    return path[::-1]


# -------------------------------------------------------------------- game --

class MazeGame:
    """One game of Maze Escape.

    The maze never changes while the game runs, so it is stored once (walls,
    coins, exit, starting positions). Only `player` and `enemies` move.
    """

    def __init__(self, difficulty="easy"):
        if difficulty not in DIFFICULTIES:
            print(f"Unknown difficulty {difficulty}. Using easy.")
            difficulty = "easy"

        config = DIFFICULTIES[difficulty]
        rows = config["map"]
        self.difficulty = difficulty
        self.tick_ms = config["tick_ms"]
        self.height = len(rows)
        self.width = len(rows[0])
        self.walls = set()
        self.coin_cells = set()
        self.enemy_starts = []
        self.player_start = None
        self.exit_cell = None

        for row_index in range(len(rows)):
            line = rows[row_index]
            if len(line) != self.width:
                print(f"maze row {row_index} has the wrong length")
                return
            for col_index in range(len(line)):
                cell = (row_index, col_index)
                char = line[col_index]
                if char == WALL:
                    self.walls.add(cell)
                elif char == PLAYER_START:
                    self.player_start = cell
                elif char == ENEMY_START:
                    self.enemy_starts.append(cell)
                elif char == COIN:
                    self.coin_cells.add(cell)
                elif char == EXIT:
                    self.exit_cell = cell

        if self.player_start is None or self.exit_cell is None:
            print("the maze needs one 'P' and one 'X'")
            return
        if not self.enemy_starts:
            print("the maze needs at least one 'E'")
            return

        self.reset()

    # -- setup ------------------------------------------------------------

    def reset(self):
        """Put every piece back on its starting cell."""
        self.player = self.player_start
        self.enemies = list(self.enemy_starts)
        self.coins = set(self.coin_cells)
        self.status = PLAYING
        self.steps = 0                 # steps the player has taken
        self.ticks = 0                 # hunter turns that have passed
        self.cells_explored = 0        # cells the last search took out of the queue

    # -- questions about the maze -----------------------------------------

    def inside(self, cell):
        """True if the cell is inside the board."""
        row, col = cell
        return 0 <= row < self.height and 0 <= col < self.width

    def is_wall(self, cell):
        """True if the cell is a wall or outside the board."""
        return (not self.inside(cell)) or cell in self.walls

    def exit_is_open(self):
        """The exit opens only after every coin is collected."""
        return not self.coins

    def can_player_enter(self, cell):
        """The player may walk on any floor cell, and on the exit once open."""
        if self.is_wall(cell):
            return False
        if cell == self.exit_cell and not self.exit_is_open():
            return False
        return True

    def can_enemy_enter(self, cell, other_enemies=()):
        """A hunter walks like the player, but not on another hunter.

        The player's cell is allowed: that is how a hunter catches the player.
        """
        if self.is_wall(cell):
            return False
        if cell == self.exit_cell and not self.exit_is_open():
            return False
        if cell in other_enemies:
            return False
        return True

    def legal_player_moves(self):
        """The cells the player can step to right now (at most four)."""
        return [cell for cell in self._neighbours(self.player)
                if self.can_player_enter(cell)]

    def _neighbours(self, cell):
        """The four cells around a cell, in the fixed DIRECTIONS order."""
        row, col = cell
        return [(row + d_row, col + d_col) for d_row, d_col in DIRECTIONS]

    def plan_for(self, index):
        """The path of hunter `index` towards the player: (path, explored).

        It is searched again every time, because the player moves between
        two turns. The maze is small, so this is instant.
        """
        start = self.enemies[index]
        others = set()
        for other_index in range(len(self.enemies)):
            if other_index != index:
                others.add(self.enemies[other_index])
        return bfs_shortest_path(
            start,
            self.player,
            lambda cell: not self.can_enemy_enter(cell, others),
        )

    def plan_paths(self):
        """The path every hunter would take right now."""
        return [self.plan_for(index)[0] for index in range(len(self.enemies))]

    def nearest_enemy_distance(self):
        """How many steps the closest hunter needs to reach the player."""
        lengths = [len(path) - 1 for path in self.plan_paths() if path]
        return min(lengths) if lengths else None

    # -- the player's turn -------------------------------------------------

    def move_player(self, d_row, d_col):
        """Try to move the player one cell. Returns True if the player moved.

        A move is refused when the target is a wall or the exit is locked.
        """
        if self.status != PLAYING:
            return False
        target = (self.player[0] + d_row, self.player[1] + d_col)
        if not self.can_player_enter(target):
            return False
        self.player = target
        self.steps += 1
        self.coins = set(cell for cell in self.coins if cell != target)
        self._check_end()
        return True

    # -- the hunters' turn -------------------------------------------------

    def tick(self):
        """One hunter turn: every hunter takes ONE step along its path."""
        if self.status != PLAYING:
            return
        self.ticks += 1
        for index in range(len(self.enemies)):
            path, explored = self.plan_for(index)
            self.cells_explored = explored
            if len(path) >= 2:
                self.enemies[index] = path[1]   # path[0] is where it stands now
        self._check_end()

    # -- end of the game ---------------------------------------------------

    def _check_end(self):
        """Update `status` after any move."""
        if self.player in self.enemies:
            self.status = LOST
        elif self.player == self.exit_cell and self.exit_is_open():
            self.status = WON
