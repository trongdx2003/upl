# UPL - Universal Programming Language

A small, statically-typed imperative language implemented in Python. UPL compiles to bytecode and runs on a custom stack-based VM, or can be executed directly via a tree-walk interpreter.

## Features

- Two types: `int` and `bool`
- Arithmetic operators: `+`, `*`
- Comparison operators: `<`, `<=`, `>`, `>=`, `==`, `!=`
- Control flow: `if/then/else`, `do/while`, `for`
- `print()` for output
- Line comments (`//`) and block comments (`/* */`)
- Static type checking (compiler) or runtime type checking (interpreter)
- Precise error messages with line and column numbers
- Multi-error reporting — collects all errors in a single pass

## Installation

```bash
pip install -e .
```

## Usage

```bash
# Run a file in VM mode
upl <file> --compile
upl <file> -c

# Run via tree-walk interpreter
upl <file> --interpret
upl <file> -i

# Print bytecode disassembly
upl <file> --dis

# Start interactive REPL
upl
```

Or with `python -m upl` instead of `upl`.

## Language Syntax

Every program is wrapped in `begin { ... } end`.

```
begin {
    // Variable declarations
    int x = 10;
    bool flag = true;

    // If / else
    if (x > 5) then {
        print(x);
    } else {
        print(0);
    }

    // For loop
    int sum = 0;
    for (int i = 1; i < 6; i = i + 1) {
        sum = sum + i;
    }
    print(sum);   // 15

    // Do-while
    int n = 1;
    do {
        print(n);
        n = n + 1;
    } while (n != 4);
} end
```

### Identifier Rules

- Must start with a letter
- May contain letters; digits are only allowed at the end
- Valid: `x`, `var1`, `temp123` — Invalid: `1x`, `ab12cd`

## Execution Modes

| Mode | How it works | Type checking |
|------|-------------|---------------|
| VM | Compiles to bytecode, runs on stack VM | Static (before execution) |
| Interpreter | Walks the AST directly | Dynamic (at runtime) |
| Disassemble | Prints bytecode, does not run | Static |

The difference matters for errors. Given `int x = true;` (type mismatch):
- **VM**: catches it before running anything — no output, error reported immediately
- **Interpreter**: executes line by line — prints any output before the bad line, then crashes

## Architecture

```
Source
  └─► Lexer → Tokens
        └─► Parser → AST
              ├─► Compiler → Bytecode (Chunk) → VM
              └─► Interpreter (tree-walk)
```

- `upl/lexer.py`: tokenizer
- `upl/parser.py`: recursive-descent parser with panic-mode error recovery
- `upl/ast_nodes.py`: AST node dataclasses
- `upl/compiler.py`: AST → bytecode, collects all errors before raising
- `upl/bytecode.py`: opcode definitions and `Chunk` (compiled program)
- `upl/vm.py`: stack-based bytecode executor with flat variable slots
- `upl/interpreter.py`: tree-walk interpreter
- `upl/environment.py`: scoped variable storage for the interpreter
- `upl/repl.py`: interactive REPL

## Running Tests

```bash
python -m pytest tests/
```

Test files:

- `tests/test_lexer.py`: tokenization
- `tests/test_parser.py`: AST construction
- `tests/test_interpreter.py`: tree-walk execution
- `tests/test_vm.py`: bytecode execution

## Examples

The `examples/` directory contains:

| File | Demonstrates |
|------|-------------|
| `demo.upl` | For loops, do-while, all comparison operators |
| `error_same.upl` | Syntax error caught identically by both modes |
| `error_different.upl` | Type mismatch: static vs. runtime detection |
| `multi_error.upl` | Multiple errors collected in one pass |
