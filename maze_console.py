"""
maze_console.py  --  Maze Escape, console (terminal) version.

All the rules live in maze_bfs.py; this file only plays the game in the
terminal:
    * it draws the board as text after every move,
    * it reads the player's moves,
    * it lets the hunters take their step,
    * it announces the result.

Run it with:
    python maze_console.py

This is a turn-based game: one player move = one turn. A hunter takes ONE
step after every N of the player's moves, where N depends on the difficulty
(see HUNTER_PERIOD below).

Input: W A S D (or the arrow keys when the terminal sends them). Several
moves can be typed on one line, e.g. "wwd". R restarts, M returns to the
menu, Q quits.
"""

import os

from maze_bfs import DIFFICULTIES, LOST, PLAYING, WON, MazeGame

# How many of the player's moves pass before the hunters take one step.
# Easy: after every 3rd move. Medium and Hard: after every 2nd move.
HUNTER_PERIOD = {"easy": 3, "medium": 2, "hard": 2}

# Keys the player can type. Every value is (row step, column step).
MOVE_KEYS = {
    "w": (-1, 0), "a": (0, -1), "s": (1, 0), "d": (0, 1),
    "up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1),
}

# Arrow keys arrive as an escape sequence that ends with one of these letters.
ARROW_KEYS = {"A": (-1, 0), "B": (1, 0), "C": (0, 1), "D": (0, -1)}

TITLE = "=" * 52 + "\n  MAZE ESCAPE \n" + "=" * 52
LEGEND = ("  @ you    H hunter    o coin    "
          "E exit (open)    X exit (locked)    # wall")
PROMPT = "move [w a s d, r restart, m menu, q quit]: "
HELP_TEXT = (
    "  w a s d  = up / left / down / right   (arrow keys also work when your\n"
    "             terminal sends them)\n"
    "  wwd      = type several moves on one line, they are played in order\n"
    "  r = restart the level    m = back to the menu    q = quit\n"
    "  The hunters step after every few of your moves, so keep moving."
)

# ------------------------------------------------------------------ screen --

def clear_screen():
    """Clear the terminal."""
    os.system("cls" if os.name == "nt" else "clear")


def render_board(game):
    """The maze as text, one character per cell, separated by a space."""
    lines = []
    for row in range(game.height):
        cells = []
        for col in range(game.width):
            cell = (row, col)
            if game.player == cell:
                cells.append("@")
            elif cell in game.enemies:
                cells.append("H")
            elif game.is_wall(cell):
                cells.append("#")
            elif cell == game.exit_cell:
                cells.append("E" if game.exit_is_open() else "X")
            elif cell in game.coins:
                cells.append("o")
            else:
                cells.append(".")
        lines.append("  " + " ".join(cells))
    return "\n".join(lines)


def status_line(game):
    """One line with the numbers a player wants to see."""
    total_coins = len(game.coin_cells)
    distance = game.nearest_enemy_distance()
    name = DIFFICULTIES[game.difficulty]["name"]
    nearest = "-" if distance is None else f"{distance} steps"
    return (f"  Level {name:<6}  coins {total_coins - len(game.coins)}/{total_coins}"
            f"   steps {game.steps:>3}   hunter turns {game.ticks:>3}"
            f"   nearest hunter {nearest}")


def draw(game, message=""):
    """Draw the whole screen for one turn."""
    clear_screen()
    print(TITLE)
    print()
    print(render_board(game))
    print()
    print(LEGEND)
    print(status_line(game))
    print()
    if message:
        print(message)
        print()


# ------------------------------------------------------------------- input --

def ask(prompt):
    """Read one line. Ctrl-C or end of input means 'quit' instead of a crash."""
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        print()
        return "q"


def parse_command(text):
    """Turn one line of input into an action.

    Returns one of:
        ("move", [(row_step, col_step), ...])   one or more steps, in order
        ("restart",)  ("menu",)  ("quit",)  ("help",)  ("nothing",)
        None                                    the line was not understood
    """
    parts = text.split()
    if not parts:
        return ("nothing",)
    if len(parts) > 1:
        return None
    # an arrow key: ESC [ A / B / C / D  (the last letter says which one)
    if len(parts[0]) > 1 and parts[0][0] == "\x1b" and parts[0][-1] in ARROW_KEYS:
        return ("move", [ARROW_KEYS[parts[0][-1]]])
    line = parts[0].lower()
    if line in ("q", "quit", "exit"):
        return ("quit",)
    if line in ("r", "restart"):
        return ("restart",)
    if line in ("m", "menu"):
        return ("menu",)
    if line in ("h", "help", "?"):
        return ("help",)
    if line in MOVE_KEYS:
        return ("move", [MOVE_KEYS[line]])
    # several moves typed together, for example "wwd"
    if len(line) > 1 and all(char in MOVE_KEYS for char in line):
        return ("move", [MOVE_KEYS[char] for char in line])
    return None


# -------------------------------------------------------------------- play --

def take_turn(game, step, moves_since_hunt, period):
    """Play one player step, then let the hunters move if it is their turn.

    Returns (message, moves_since_hunt, moved). A refused move is not a turn:
    the hunters do not move and the counter does not change.
    """
    target = (game.player[0] + step[0], game.player[1] + step[1])
    if not game.move_player(step[0], step[1]):
        if game.is_wall(target):
            return ("Blocked: that is a wall (#). You did not move.",
                    moves_since_hunt, False)
        return ("Blocked: the exit (X) is locked until you collect every coin.",
                moves_since_hunt, False)
    moves_since_hunt += 1
    message = "You moved."
    if game.status == PLAYING and moves_since_hunt >= period:
        game.tick()
        moves_since_hunt = 0
        message = "You moved, and the hunters moved."
    return (message, moves_since_hunt, True)


def play(difficulty):
    """Play one game to the end. Returns "again", "menu" or "quit"."""
    game = MazeGame(difficulty)
    period = HUNTER_PERIOD[difficulty]
    moves_since_hunt = 0
    message = "Collect every coin (o), then reach the exit (E)."
    while game.status == PLAYING:
        draw(game, message)
        command = parse_command(ask(PROMPT))
        if command is None:
            message = ("Unknown command. Use W A S D to move, R to restart, "
                       "M for the menu, Q to quit.")
            continue
        action = command[0]
        if action == "nothing":
            message = ""
            continue
        if action == "quit":
            return "quit"
        if action == "menu":
            return "menu"
        if action == "restart":
            return "again"
        if action == "help":
            message = HELP_TEXT
            continue
        # action == "move": play every step of the line, one turn each
        message = ""
        for step in command[1]:
            message, moves_since_hunt, moved = take_turn(game, step, moves_since_hunt, period)
            if game.status != PLAYING or not moved:
                break
    # ---- the game is over ----
    draw(game, "")
    if game.status == WON:
        print("  *** YOU ESCAPED! ***  Every coin collected, exit reached.")
    else:
        print("  *** CAUGHT! ***  A hunter reached you.")
    print(f"  Steps: {game.steps}    hunter turns: {game.ticks}")
    print()
    while True:
        answer = parse_command(ask("[r] play again   [m] menu   [q] quit: "))
        if answer is None or answer[0] == "nothing":
            continue
        if answer[0] == "restart":
            return "again"
        if answer[0] == "menu":
            return "menu"
        if answer[0] == "quit":
            return "quit"
        # any other command at this point is ignored, the question is repeated


def level_summary(key):
    """One line describing a level the way the console plays it."""
    rows = DIFFICULTIES[key]["map"]
    hunters = sum(row.count("E") for row in rows)
    plural = "" if hunters == 1 else "s"
    return (f"{len(rows[0])} x {len(rows)} maze, {hunters} hunter{plural}, "
            f"a hunter steps after every {HUNTER_PERIOD[key]} of your moves")


def choose_difficulty():
    """Show the difficulty menu. Returns a difficulty key, or None to quit."""
    keys = ("easy", "medium", "hard")
    while True:
        clear_screen()
        print(TITLE)
        print()
        print("  Choose a difficulty:")
        print()
        for number in range(len(keys)):
            key = keys[number]
            print(f"   {number + 1}) {DIFFICULTIES[key]['name']:<7} {level_summary(key)}")
        print()
        parts = ask("  1, 2 or 3  (q to quit): ").split()
        text = ""
        if len(parts) == 1:
            text = parts[0].lower()
        if text in ("q", "quit", "exit"):
            return None
        if text in ("1", "easy"):
            return "easy"
        if text in ("2", "medium"):
            return "medium"
        if text in ("3", "hard"):
            return "hard"
        # anything else: show the menu again


def main():
    """Start the game: menu, then play until the player quits."""
    difficulty = None
    try:
        while True:
            if difficulty is None:
                difficulty = choose_difficulty()
                if difficulty is None:
                    break
            result = play(difficulty)
            if result == "quit":
                break
            if result == "menu":
                difficulty = None
    except (EOFError, KeyboardInterrupt):
        print()
    print("Bye.")


if __name__ == "__main__":
    main()
