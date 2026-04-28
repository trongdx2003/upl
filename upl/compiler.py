"""
UPL Compiler — walks the AST and emits bytecode into a Chunk.

Key optimisation: variables are assigned integer slot indices at
compile time.  The VM stores values in a flat list (slots) instead
of a dict-based Environment, making LOAD/STORE O(1) list indexing.

Error reporting: the compiler collects ALL errors in a single pass
and raises MultiCompileError at the end, so the user sees every
problem at once instead of fixing one error at a time.

Recovery strategy (keeps compilation going after an error):
  - Undefined variable  → emit PUSH 0 (dummy int) so the stack stays balanced
  - Redeclared variable → skip the DECLARE, reuse the existing slot
  - Type mismatch       → record error, emit anyway (VM won't run on errors)
  - Unknown operator    → emit ADD as a no-op placeholder
"""
from . import ast_nodes as ast
from .bytecode import Chunk, Op
from .parser import parse_collecting


class CompileError(Exception):
    """A single compile-time error with source location."""
    def __init__(self, message: str, line: int = 0, col: int = 0):
        super().__init__(message)
        self.message = message
        self.line    = line
        self.col     = col

    def __str__(self):
        return f"[Compiler] Line {self.line}, Col {self.col}: {self.message}"


class MultiCompileError(Exception):
    """Raised when compilation finishes with one or more errors."""
    def __init__(self, errors: list[CompileError]):
        self.errors = errors
        lines = "\n".join(str(e) for e in errors)
        super().__init__(f"{len(errors)} compile error(s):\n{lines}")


class Compiler:
    def __init__(self):
        self.chunk       = Chunk()
        self._scopes     = [{}]   # stack of {name: slot} dicts
        self._slot_count = 0      # total slots allocated so far
        self._types      = {}     # slot → declared type
        self._errors: list[CompileError] = []
        self._poisoned: set[str] = set()  # names whose decls failed to parse

    def _error(self, message: str, line: int, col: int):
        """Record an error without stopping compilation."""
        self._errors.append(CompileError(message, line, col))

    # ------------------------------------------------------------------ #
    #  Slot management                                                     #
    # ------------------------------------------------------------------ #

    def _alloc_slot(self, name: str, var_type: str, line: int, col: int) -> int:
        """
        Allocate a new slot for a variable declaration.
        On redeclaration: record an error and return the existing slot so
        compilation can continue without corrupting the slot table.
        """
        scope = self._scopes[-1]
        if name in scope:
            self._error(
                f"Variable '{name}' already declared in this scope",
                line, col
            )
            return scope[name]   # reuse existing slot — keeps stack balanced

        slot = self._slot_count
        self._slot_count += 1
        scope[name] = slot
        self._types[slot] = var_type
        self.chunk.slot_names.append(name)
        return slot

    def _resolve(self, name: str, line: int, col: int) -> int | None:
        """
        Resolve a variable name to its slot index.
        On failure: record an error and return None so the caller can
        emit a dummy PUSH to keep the stack balanced.
        Poisoned names (whose declarations were dropped by parse recovery)
        are silently ignored — the parse error already covers them.
        """
        for scope in reversed(self._scopes):
            if name in scope:
                return scope[name]
        if name not in self._poisoned:
            self._error(f"Undefined variable '{name}'", line, col)
        return None

    def _get_slot_type(self, slot: int) -> str:
        return self._types.get(slot, "unknown")

    # ------------------------------------------------------------------ #
    #  Type checking (non-fatal)                                           #
    # ------------------------------------------------------------------ #

    def _check_assign_type(self, slot: int, expr: ast.Node, line: int, col: int):
        """
        Statically verify that `expr` is compatible with the declared type
        of `slot`.  Only catches the cases that are obvious at compile time
        (literal mismatches); dynamic checks remain in the VM.
        """
        if slot is None:
            return
        declared = self._get_slot_type(slot)
        inferred = self._infer_type(expr)
        if inferred is not None and declared != inferred:
            self._error(
                f"Type mismatch: variable '{self.chunk.slot_names[slot]}' "
                f"is '{declared}' but assigned a '{inferred}' value",
                line, col
            )

    def _infer_type(self, node: ast.Node) -> str | None:
        """
        Best-effort static type inference — returns 'int', 'bool', or None
        (unknown).  Used only for compile-time type-mismatch reporting.
        """
        if isinstance(node, ast.IntLiteral):
            return "int"
        if isinstance(node, ast.BoolLiteral):
            return "bool"
        if isinstance(node, ast.Identifier):
            slot = self._resolve_silent(node.name)
            return self._get_slot_type(slot) if slot is not None else None
        if isinstance(node, ast.BinOp):
            if node.op in ("+", "*"):
                return "int"
            if node.op in (">", ">=", "<", "<=", "==", "!="):
                return "bool"
        return None

    def _resolve_silent(self, name: str) -> int | None:
        """Like _resolve but without recording an error (used by type inference)."""
        for scope in reversed(self._scopes):
            if name in scope:
                return scope[name]
        return None

    def compile(self, source: str) -> Chunk:
        program, parse_errors = parse_collecting(source)
        # Convert parse errors into CompileErrors so they join the same list
        for pe in parse_errors:
            self._errors.append(CompileError(pe.message, pe.line, pe.col))
        self._poisoned = program.poisoned_names
        # Walk the AST even when there were parse errors — the parser's
        # recovery produces a partial AST of the statements it could salvage,
        # so we can still catch semantic errors (type mismatches, undefined
        # variables, etc.) in the parts that parsed cleanly.
        self._compile(program.body)
        self.chunk.emit(Op.HALT)
        if self._errors:
            raise MultiCompileError(self._errors)
        return self.chunk

    # ------------------------------------------------------------------ #
    #  Statement compilation                                             #
    # ------------------------------------------------------------------ #

    def _compile(self, node: ast.Node):
        method = "_compile_" + type(node).__name__
        handler = getattr(self, method, None)
        if handler is None:
            self._error(f"Cannot compile node: {type(node).__name__}",
                        node.line, node.col)
            return
        handler(node)

    def _compile_Block(self, node: ast.Block):
        self._scopes.append({})
        has_decls = any(isinstance(s, ast.VarDecl) for s in node.stmts)
        if has_decls:
            self.chunk.emit(Op.SCOPE_PUSH, line=node.line, col=node.col)
        for stmt in node.stmts:
            self._compile(stmt)
        if has_decls:
            self.chunk.emit(Op.SCOPE_POP, line=node.line, col=node.col)
        self._scopes.pop()

    def _compile_VarDecl(self, node: ast.VarDecl):
        if node.init is not None:
            # Type-check the initialiser before emitting it
            # slot_preview = self._resolve_silent(node.name)  # None — not declared yet
            inferred = self._infer_type(node.init)
            if inferred is not None and inferred != node.var_type:
                self._error(
                    f"Type mismatch: '{node.name}' declared as '{node.var_type}' "
                    f"but initialised with a '{inferred}' value",
                    node.line, node.col
                )
            self._compile_expr(node.init)
        else:
            default = 0 if node.var_type == "int" else False
            self.chunk.emit(Op.PUSH, default, line=node.line, col=node.col)

        slot = self._alloc_slot(node.name, node.var_type, node.line, node.col)
        self.chunk.emit(Op.DECLARE, slot, node.var_type,
                        line=node.line, col=node.col)

    def _compile_Assign(self, node: ast.Assign):
        self._compile_expr(node.value)
        slot = self._resolve(node.name, node.line, node.col)
        if slot is None:
            # Variable unknown — pop the value we just pushed to keep stack clean
            self.chunk.emit(Op.POP, line=node.line, col=node.col)
            return
        # Compile-time type check for assignments
        self._check_assign_type(slot, node.value, node.line, node.col)
        self.chunk.emit(Op.STORE, slot, line=node.line, col=node.col)

    def _compile_PrintStmt(self, node: ast.PrintStmt):
        self._compile_expr(node.expr)
        self.chunk.emit(Op.PRINT, line=node.line, col=node.col)

    def _compile_IfStmt(self, node: ast.IfStmt):
        # Warn if condition is statically known to be non-bool
        cond_type = self._infer_type(node.condition)
        if cond_type is not None and cond_type != "bool":
            self._error(
                f"'if' condition must be 'bool', got '{cond_type}'",
                node.line, node.col
            )
        self._compile_expr(node.condition)
        jump_false = self.chunk.emit(Op.JUMP_IF_FALSE, 0,
                                     line=node.line, col=node.col)
        self._compile(node.then_branch)
        if node.else_branch is not None:
            jump_over = self.chunk.emit(Op.JUMP, 0,
                                        line=node.line, col=node.col)
            self.chunk.patch(jump_false, len(self.chunk))
            self._compile(node.else_branch)
            self.chunk.patch(jump_over, len(self.chunk))
        else:
            self.chunk.patch(jump_false, len(self.chunk))

    def _compile_DoWhileStmt(self, node: ast.DoWhileStmt):
        cond_type = self._infer_type(node.condition)
        if cond_type is not None and cond_type != "bool":
            self._error(
                f"'do-while' condition must be 'bool', got '{cond_type}'",
                node.line, node.col
            )
        loop_start = len(self.chunk)
        self._compile(node.body)
        self._compile_expr(node.condition)
        jump_if_false = self.chunk.emit(Op.JUMP_IF_FALSE, 0,
                                        line=node.line, col=node.col)
        self.chunk.emit(Op.JUMP, loop_start, line=node.line, col=node.col)
        self.chunk.patch(jump_if_false, len(self.chunk))

    def _compile_ForStmt(self, node: ast.ForStmt):
        cond_type = self._infer_type(node.condition)
        if cond_type is not None and cond_type != "bool":
            self._error(
                f"'for' condition must be 'bool', got '{cond_type}'",
                node.line, node.col
            )
        self._scopes.append({})
        self.chunk.emit(Op.SCOPE_PUSH, line=node.line, col=node.col)
        self._compile(node.init)

        cond_addr = len(self.chunk)
        self._compile_expr(node.condition)
        jump_out = self.chunk.emit(Op.JUMP_IF_FALSE, 0,
                                   line=node.line, col=node.col)
        self._compile(node.body)
        self._compile(node.update)
        self.chunk.emit(Op.JUMP, cond_addr, line=node.line, col=node.col)
        self.chunk.patch(jump_out, len(self.chunk))

        self.chunk.emit(Op.SCOPE_POP, line=node.line, col=node.col)
        self._scopes.pop()

    # ------------------------------------------------------------------ #
    #  Expression compilation                                            #
    # ------------------------------------------------------------------ #

    def _compile_expr(self, node: ast.Node):
        method = "_compile_expr_" + type(node).__name__
        handler = getattr(self, method, None)
        if handler is None:
            self._error(f"Cannot compile expression: {type(node).__name__}",
                        node.line, node.col)
            # Push a dummy value so the stack stays balanced
            self.chunk.emit(Op.PUSH, 0, line=node.line, col=node.col)
            return
        handler(node)

    def _compile_expr_IntLiteral(self, node: ast.IntLiteral):
        self.chunk.emit(Op.PUSH, node.value, line=node.line, col=node.col)

    def _compile_expr_BoolLiteral(self, node: ast.BoolLiteral):
        self.chunk.emit(Op.PUSH, node.value, line=node.line, col=node.col)

    def _compile_expr_Identifier(self, node: ast.Identifier):
        slot = self._resolve(node.name, node.line, node.col)
        if slot is None:
            # Push a dummy so the stack stays balanced for subsequent ops
            self.chunk.emit(Op.PUSH, 0, line=node.line, col=node.col)
            return
        self.chunk.emit(Op.LOAD, slot, line=node.line, col=node.col)

    def _compile_expr_BinOp(self, node: ast.BinOp):
        self._compile_expr(node.left)
        self._compile_expr(node.right)
        op_map = {
            "+":  Op.ADD,
            "*":  Op.MUL,
            ">":  Op.CMP_GT,
            ">=": Op.CMP_GTE,
            "<":  Op.CMP_LT,
            "<=": Op.CMP_LTE,
            "==": Op.CMP_EQ,
            "!=": Op.CMP_NEQ,
        }
        op = op_map.get(node.op)
        if op is None:
            self._error(f"Unknown operator '{node.op}'", node.line, node.col)
            # Emit ADD as a placeholder to consume the two stack values
            self.chunk.emit(Op.ADD, line=node.line, col=node.col)
            return
        self.chunk.emit(op, line=node.line, col=node.col)


def compile_source(source: str) -> Chunk:
    return Compiler().compile(source)
