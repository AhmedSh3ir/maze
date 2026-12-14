"""
maze_bfs.py  --  Maze Escape: the game rules and the BFS enemy AI.

The rules live here, away from any interface, so they can be imported and
tested alone.
"""

from collections import deque

# ---------------------------------------------------------------- constants --

WALL = "#"
FLOOR = "."
PLAYER_START = "P"
ENEMY_START = "E"
COIN = "C"
EXIT = "X"

# The four ways a piece can step. The order is fixed (up, down, left, right)
# so the same maze always produces the same path. That makes the game
# predictable and the tests repeatable.
DIRECTIONS = ((-1, 0), (1, 0), (0, -1), (0, 1))

PLAYING = "playing"
WON = "won"
LOST = "lost"

# ------------------------------------------------------------------- mazes --
# The mazes are written by hand as text, so there is no map-generation
# algorithm in the project: only BFS is used as an algorithm.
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

# Difficulty is honest: it changes the map (bigger maze, more hunters) and the
# number of milliseconds each hunter waits between two steps. It does NOT
# change the algorithm: every hunter on every level uses the same BFS.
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

# The hunter uses BFS to find the shortest path from the hunter to the player.
def bfs_shortest_path(start, goal, is_blocked):
    """Breadth-first search from `start` to `goal`.

    `is_blocked(cell)` must return True for a cell the search may not enter.

    Returns (path, explored):
        path     - list of cells from start to goal, both included.
                   Empty list if the goal cannot be reached.
        explored - how many cells the search took out of the queue. It shows
                   the cost of BFS: in the worst case it visits every cell of
                   the maze once.

    Why this gives the shortest path: the queue is FIFO, so cells leave it in
    the order they were discovered, and cells are discovered in order of their
    distance from the start (distance 0, then 1, then 2, ...). The first time
    we reach the goal we therefore reached it by the fewest possible steps.
    """
    if start == goal:
        return [start], 1

    queue = deque([start])
    came_from = {start: None}       # cell -> the cell we came from
    explored = 0

    while queue:
        current = queue.popleft()   # FIFO: this is what makes it breadth-first
        explored += 1

        for d_row, d_col in DIRECTIONS:
            neighbour = (current[0] + d_row, current[1] + d_col)
            if neighbour in came_from:
                continue            # already visited, skip it
            if is_blocked(neighbour):
                continue            # wall or closed door, skip it

            came_from[neighbour] = current
            if neighbour == goal:
                return _rebuild_path(came_from, goal), explored
            queue.append(neighbour)  # add to the back of the queue

    return [], explored             # the queue is empty: no path exists


def _rebuild_path(came_from, goal):
    """Walk the 'came from' links backwards, then reverse to get start -> goal."""
    path = [goal]
    cell = goal
    while came_from[cell] is not None:
        cell = came_from[cell]
        path.append(cell)
    path.reverse()
    return path


# -------------------------------------------------------------------- game --

class MazeGame:
    """One game of Maze Escape.

    The maze itself never changes while the game runs, so it is stored once
    (as a set of wall cells, a set of coin cells, the exit cell, and the
    starting positions). Only the moving pieces change: `player` and
    `enemies`.
    """

    def __init__(self, difficulty="easy"):
        if difficulty not in DIFFICULTIES:
            raise ValueError("unknown difficulty: %r" % (difficulty,))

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

        for row_index, line in enumerate(rows):
            if len(line) != self.width:
                raise ValueError("maze row %d has the wrong length" % row_index)
            for col_index, char in enumerate(line):
                cell = (row_index, col_index)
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
            raise ValueError("the maze needs one 'P' and one 'X'")
        if not self.enemy_starts:
            raise ValueError("the maze needs at least one 'E'")

        self.reset()

    # -- setup ------------------------------------------------------------

    def reset(self):
        """Put every piece back on its starting cell."""
        self.player = self.player_start
        self.enemies = list(self.enemy_starts)
        self.coins = set(self.coin_cells)
        self.status = PLAYING
        self.steps = 0                 # how many steps the player has taken
        self.ticks = 0                 # how many enemy turns have passed
        self.cells_explored = 0        # cells the last BFS took out of the queue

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
        """A player may walk on any floor cell, and on the exit once it is open."""
        if self.is_wall(cell):
            return False
        if cell == self.exit_cell and not self.exit_is_open():
            return False
        return True

    def can_enemy_enter(self, cell, other_enemies=()):
        """A hunter walks like the player, but it may not stand on another hunter.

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
        """The floor cells the player can step to right now (at most four)."""
        return [cell for cell in self._neighbours(self.player)
                if self.can_player_enter(cell)]

    @staticmethod
    def _neighbours(cell):
        """The four cells around a cell, in the fixed DIRECTIONS order."""
        row, col = cell
        return [(row + d_row, col + d_col) for d_row, d_col in DIRECTIONS]

    def plan_for(self, index):
        """The BFS search of hunter `index` towards the player: (path, explored).

        The search is repeated from scratch every time it is asked for, because
        the player moves between two turns. It is cheap: the maze is a few
        hundred cells.
        """
        start = self.enemies[index]
        others = {cell for other_index, cell in enumerate(self.enemies)
                  if other_index != index}
        return bfs_shortest_path(
            start,
            self.player,
            lambda cell, blocked_cells=others: not self.can_enemy_enter(
                cell, blocked_cells),
        )

    def plan_paths(self):
        """What every hunter would do right now, as one path per hunter."""
        return [self.plan_for(index)[0] for index in range(len(self.enemies))]

    def nearest_enemy_distance(self):
        """How many steps the closest hunter needs to reach the player."""
        lengths = [len(path) - 1 for path in self.plan_paths() if path]
        return min(lengths) if lengths else None

    # -- the player's turn -------------------------------------------------

    def move_player(self, d_row, d_col):
        """Try to move the player one cell. Returns True if the player moved.

        A move is refused (returns False) when the target is a wall or the
        exit is still locked.
        """
        if self.status != PLAYING:
            return False

        target = (self.player[0] + d_row, self.player[1] + d_col)
        if not self.can_player_enter(target):
            return False

        self.player = target
        self.steps += 1
        self.coins.discard(target)     # pick up a coin if there is one here
        self._check_end()
        return True

    # -- the hunters' turn -------------------------------------------------

    def tick(self):
        """One enemy turn: every hunter takes ONE step along its BFS path.

        The path is recomputed from scratch every turn, because the player has
        moved since the last turn. BFS is cheap here: the whole maze is a few
        hundred cells, so one search per hunter per turn is instant.
        """
        if self.status != PLAYING:
            return

        self.ticks += 1
        for index in range(len(self.enemies)):
            path, explored = self.plan_for(index)
            self.cells_explored = explored
            if len(path) >= 2:
                self.enemies[index] = path[1]   # step 1 = the first step of the path
        self._check_end()

    # -- end of the game ---------------------------------------------------

    def _check_end(self):
        """Update `status` after any move."""
        if self.player in self.enemies:
            self.status = LOST
        elif self.player == self.exit_cell and self.exit_is_open():
            self.status = WON