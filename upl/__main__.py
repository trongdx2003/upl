"""
Entry points:
  python -m upl                        → interactive REPL
  python -m upl <file>                 → compile + run via VM  (default)
  python -m upl <file> --interpret     → run via tree-walk interpreter
  python -m upl <file> --dis           → compile and print disassembly only

Timing note: imports are done BEFORE the timer starts so that Python's
module-loading cost is excluded from the reported execution time.
"""
import sys
import time
import argparse

from .lexer import LexerError
from .parser import ParseError
from .interpreter import Interpreter
from .compiler import compile_source, MultiCompileError
from .vm import VM


def run_file(path: str, mode: str = "vm"):
    try:
        source = open(path).read()
    except FileNotFoundError:
        print(f"Error: file '{path}' not found")
        sys.exit(1)

    try:
        if mode == "interpret":
            try:
                Interpreter(output=lambda _: None).run(source)
            except Exception:
                pass

            start = time.perf_counter()
            Interpreter().run(source)
            elapsed = time.perf_counter() - start
            engine = "interpreter"

        elif mode == "dis":
            chunk = compile_source(source)
            print(chunk.disassemble())
            return

        elif mode == "vm":  # vm (default)
            try:
                _wc = compile_source(source)
                VM(output=lambda _: None).run(_wc)
            except Exception:
                pass
     
            start        = time.perf_counter()
            chunk        = compile_source(source)
            compile_time = time.perf_counter() - start

            run_start = time.perf_counter()
            VM().run(chunk)
            run_time = time.perf_counter() - run_start

            elapsed = compile_time + run_time
            engine  = "vm"
        
        else:
            raise ValueError(f"Mode {mode} is not supported")

    except LexerError as e:
        print(e)
        sys.exit(1)
    except ParseError as e:
        print(e)
        sys.exit(1)
    except MultiCompileError as e:
        print(e)
        sys.exit(1)
    except Exception as e:
        print(e)
        sys.exit(1)

    print(f"\nExecution time ({engine}): {elapsed * 1000:.3f} ms")
    

def parse_args():
    parser = argparse.ArgumentParser(
        prog="upl",
        description="UPL language runner"
    )

    parser.add_argument(
        "file",
        nargs="?",
        help="UPL source file"
    )

    group = parser.add_mutually_exclusive_group()

    group.add_argument(
        "-i", "--interpret",
        action="store_true",
        help="Run using tree-walk interpreter"
    )

    group.add_argument(
        "-c", "--compile",
        action="store_true",
        help="Compile and run using VM (default)"
    )

    group.add_argument(
        "--dis",
        action="store_true",
        help="Compile and print disassembly only"
    )

    args = parser.parse_args()

    if args.file:
        if not (args.interpret or args.compile or args.dis):
            parser.error("You must specify one of -i/--interpret, -c/--compile, or --dis when providing a file.")

    return args


def main():
    args = parse_args()

    if not args.file:
        from .repl import repl
        repl()
        return

    if args.dis:
        run_file(args.file, mode="dis")
    elif args.interpret:
        run_file(args.file, mode="interpret")
    elif args.compile:
        run_file(args.file, mode="vm")


if __name__ == "__main__":
    main()
