"""
maze_console.py  --  Maze Escape, console (terminal) version.

Artificial Intelligence course project.
All the rules and the search itself live in maze_bfs.py; this file only plays
the game in the terminal:

    * it draws the board as text after every move,
    * it reads the player's moves,
    * it lets the hunters take their BFS step,
    * it announces the result.

Run it with:
    python3 maze_console.py

Options (all optional):
    --difficulty easy|medium|hard   skip the menu
    --no-clear                      never clear the screen (useful in a log)

How the turns work: this is a turn-based game, one player move = one turn.
A hunter takes ONE BFS step after every N of the player's moves, where N
depends on the difficulty (see HUNTER_PERIOD below). That is the console
version of "hunter speed": in the GUI the hunters move on a timer, here they
move every N turns.

Input: W A S D (or the arrow keys when the terminal sends them), several
moves can be typed on one line, e.g. "wwd". R restarts, M returns to the
menu, Q quits.
"""

import os
import sys

from maze_bfs import DIFFICULTIES, LOST, PLAYING, WON, MazeGame

# How many of the player's moves pass before the hunters take one step.
# Easy: a hunter moves after every 3rd move, so the player can walk away.
# Medium and Hard: a hunter moves after every 2nd move, so the player has to
# keep out of their way. Together with the maze size and the number of
# hunters this is the whole difficulty setting - the algorithm never changes.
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

NO_CLEAR = False


# ------------------------------------------------------------------ screen --

def clear_screen():
    """Clear the terminal. Skipped when the output is not a terminal (a log or
    a pipe) or when --no-clear was given, so scripted runs stay readable."""
    if NO_CLEAR or not sys.stdout.isatty():
        print()          # keep piped logs and --no-clear runs readable
        return
    if os.name == "nt":              # Windows console
        os.system("cls")
    else:                            # Linux / macOS
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()


def render_board(game):
    """The maze as text, one character per cell, separated by a space.

    The board is rebuilt from the game state every turn, so what is on the
    screen is always exactly the state the rules are using.
    """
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
    return ("  Level %-6s  coins %d/%d   steps %3d   hunter turns %3d   "
            "nearest hunter %s"
            % (DIFFICULTIES[game.difficulty]["name"], total_coins - len(game.coins),
               total_coins, game.steps, game.ticks,
               "-" if distance is None else "%d steps" % distance))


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
    line = text.strip().lower()

    if not line:
        return ("nothing",)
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

    # an arrow key: ESC [ A / B / C / D  (the last letter says which one)
    if line.startswith("\x1b") and line[-1].upper() in ARROW_KEYS:
        return ("move", [ARROW_KEYS[line[-1].upper()]])

    # several moves typed together, for example "wwd"
    if len(line) > 1 and all(char in MOVE_KEYS for char in line):
        return ("move", [MOVE_KEYS[char] for char in line])

    return None


# -------------------------------------------------------------------- play --

def take_turn(game, step, moves_since_hunt, period):
    """Play one player step, then let the hunters move if it is their turn.

    Returns (message, moves_since_hunt). A refused move is not a turn: the
    hunters do not move and the counter does not change.
    """
    target = (game.player[0] + step[0], game.player[1] + step[1])

    if not game.move_player(step[0], step[1]):
        if game.is_wall(target):
            return ("Blocked: that is a wall (#). You did not move.", moves_since_hunt)
        return ("Blocked: the exit (X) is locked until you collect every coin.",
                moves_since_hunt)

    moves_since_hunt += 1
    message = "You moved."

    if game.status == PLAYING and moves_since_hunt >= period:
        game.tick()
        moves_since_hunt = 0
        message = "You moved, and the hunters moved."

    return (message, moves_since_hunt)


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
            message, moves_since_hunt = take_turn(game, step, moves_since_hunt, period)
            if game.status != PLAYING or message.startswith("Blocked"):
                break

    # ---- the game is over ----
    draw(game, "")
    if game.status == WON:
        print("  *** YOU ESCAPED! ***  Every coin collected, exit reached.")
    else:
        print("  *** CAUGHT! ***  A hunter reached you.")
    print("  Steps: %d    hunter turns: %d" % (game.steps, game.ticks))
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
    return ("%d x %d maze, %d hunter%s, a hunter steps after every %d of your moves"
            % (len(rows[0]), len(rows), hunters, "" if hunters == 1 else "s",
               HUNTER_PERIOD[key]))


def choose_difficulty():
    """Show the difficulty menu. Returns a difficulty key, or None to quit."""
    keys = ("easy", "medium", "hard")
    while True:
        clear_screen()
        print(TITLE)
        print()
        print("  Choose a difficulty:")
        print()
        for number, key in enumerate(keys, start=1):
            print("   %d) %-7s %s" % (number, DIFFICULTIES[key]["name"],
                                      level_summary(key)))
        print()

        text = ask("  1, 2 or 3  (q to quit): ").strip().lower()

        if text in ("q", "quit", "exit"):
            return None
        if text in ("1", "easy"):
            return "easy"
        if text in ("2", "medium"):
            return "medium"
        if text in ("3", "hard"):
            return "hard"
        # anything else: show the menu again


def main(argv):
    """Command line entry point."""
    global NO_CLEAR

    difficulty = None
    index = 0
    while index < len(argv):
        argument = argv[index]
        if argument == "--no-clear":
            NO_CLEAR = True
        elif argument == "--difficulty" and index + 1 < len(argv):
            index += 1
            choice = argv[index].strip().lower()
            if choice in DIFFICULTIES:
                difficulty = choice
            else:
                print("Unknown difficulty %r. Use easy, medium or hard." % choice)
                return 2
        elif argument in ("-h", "--help"):
            print("Usage: python maze_console.py [--difficulty easy|medium|hard] "
                  "[--no-clear]")
            return 0
        else:
            print("Unknown option %r. Try --help." % argument)
            return 2
        index += 1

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
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))