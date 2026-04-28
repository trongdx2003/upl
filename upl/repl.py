from .interpreter import Interpreter
from .lexer import LexerError
from .parser import ParseError


BANNER = """
╔══════════════════════════════════════════╗
║   UPL — Universal Programming Language   ║
║   Interactive Interpreter                ║
║   Type 'help' for usage, 'quit' to exit  ║
╚══════════════════════════════════════════╝
"""

HELP = """
Commands:
  run      — execute the program you've typed so far
  clear    — discard the current buffer and start fresh
  quit     — exit the REPL
  exit     — same as quit
  help     — show this message

Write a full UPL program across as many lines as you like, then type 'run'.

Example:
  begin {
      int x = 5;
      int y = x + 3;
      print(y);
  } end
  run
"""


def repl():
    print(BANNER)
    interp = Interpreter()
    lines  = []

    while True:
        prompt = "... " if lines else "upl> "
        try:
            line = input(prompt)
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break

        cmd = line.strip().lower()

        if cmd in ("quit", "exit"):
            print("Bye!")
            break

        if cmd == "help":
            print(HELP)
            continue

        if cmd == "clear":
            lines = []
            print("Buffer cleared.")
            continue

        if cmd == "run":
            if not lines:
                print("(nothing to run)")
                continue
            source = "\n".join(lines)
            try:
                interp.run(source)
            except LexerError as e:
                print(f"Lexer error:  {e}")
            except ParseError as e:
                print(f"Parse error:  {e}")
            except Exception as e:
                print(f"Runtime error: {e}")
            lines = []
            continue

        lines.append(line)


if __name__ == "__main__":
    repl()
