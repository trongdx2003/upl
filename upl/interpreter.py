from . import ast_nodes as ast
from .environment import Environment, EnvironmentError
from .parser import parse


class RuntimeError_(Exception):
    def __init__(self, message: str, line: int = 0, col: int = 0):
        super().__init__(f"[Runtime] Line {line}, Col {col}: {message}")
        self.line = line
        self.col  = col


class Interpreter:
    def __init__(self, output=None):
        self._output = output or print

    def run(self, source: str):
        program = parse(source)
        env = Environment()
        self._exec(program.body, env)

    # ------------------------------------------------------------------ #
    #  Statement dispatch                                                #
    # ------------------------------------------------------------------ #

    def _exec(self, node: ast.Node, env: Environment):
        method = "_exec_" + type(node).__name__
        handler = getattr(self, method, None)
        if handler is None:
            raise RuntimeError_(f"Unknown node type: {type(node).__name__}",
                                 node.line, node.col)
        handler(node, env)

    def _exec_Block(self, node: ast.Block, env: Environment):
        child_env = env.new_child()
        for stmt in node.stmts:
            self._exec(stmt, child_env)

    def _exec_VarDecl(self, node: ast.VarDecl, env: Environment):
        value = None
        if node.init is not None:
            value = self._eval(node.init, env)
            self._check_type(node.var_type, value, node.line, node.col)
        try:
            env.declare(node.name, node.var_type, value)
        except EnvironmentError as e:
            raise RuntimeError_(str(e), node.line, node.col)

    def _exec_Assign(self, node: ast.Assign, env: Environment):
        value = self._eval(node.value, env)
        # type-check against declared type
        try:
            declared = env.get_type(node.name)
        except EnvironmentError as e:
            raise RuntimeError_(str(e), node.line, node.col)
        self._check_type(declared, value, node.line, node.col)
        try:
            env.assign(node.name, value)
        except EnvironmentError as e:
            raise RuntimeError_(str(e), node.line, node.col)

    def _exec_PrintStmt(self, node: ast.PrintStmt, env: Environment):
        value = self._eval(node.expr, env)
        # Display booleans as lowercase true/false (UPL style)
        if isinstance(value, bool):
            self._output("true" if value else "false")
        else:
            self._output(str(value))

    def _exec_IfStmt(self, node: ast.IfStmt, env: Environment):
        cond = self._eval(node.condition, env)
        if not isinstance(cond, bool):
            raise RuntimeError_(
                "if-condition must be a boolean expression",
                node.line, node.col
            )
        if cond:
            self._exec(node.then_branch, env)
        elif node.else_branch is not None:
            self._exec(node.else_branch, env)

    def _exec_DoWhileStmt(self, node: ast.DoWhileStmt, env: Environment):
        while True:
            self._exec(node.body, env)
            cond = self._eval(node.condition, env)
            if not isinstance(cond, bool):
                raise RuntimeError_(
                    "do-while condition must be a boolean expression",
                    node.line, node.col
                )
            if not cond:
                break

    def _exec_ForStmt(self, node: ast.ForStmt, env: Environment):
        loop_env = env.new_child()
        self._exec(node.init, loop_env)
        while True:
            cond = self._eval(node.condition, loop_env)
            if not isinstance(cond, bool):
                raise RuntimeError_(
                    "for-condition must be a boolean expression",
                    node.line, node.col
                )
            if not cond:
                break
            self._exec(node.body, loop_env)
            self._exec(node.update, loop_env)

    # ------------------------------------------------------------------ #
    #  Expression evaluation                                             #
    # ------------------------------------------------------------------ #

    def _eval(self, node: ast.Node, env: Environment):
        method = "_eval_" + type(node).__name__
        handler = getattr(self, method, None)
        if handler is None:
            raise RuntimeError_(f"Cannot evaluate node: {type(node).__name__}",
                                 node.line, node.col)
        return handler(node, env)

    def _eval_IntLiteral(self, node: ast.IntLiteral, env: Environment) -> int:
        return node.value

    def _eval_BoolLiteral(self, node: ast.BoolLiteral, env: Environment) -> bool:
        return node.value

    def _eval_Identifier(self, node: ast.Identifier, env: Environment):
        try:
            return env.get(node.name)
        except EnvironmentError as e:
            raise RuntimeError_(str(e), node.line, node.col)

    def _eval_BinOp(self, node: ast.BinOp, env: Environment):
        left  = self._eval(node.left,  env)
        right = self._eval(node.right, env)
        op    = node.op

        # Arithmetic
        if op == "+":
            self._expect_int(left,  "+", node.line, node.col)
            self._expect_int(right, "+", node.line, node.col)
            return left + right

        if op == "*":
            self._expect_int(left,  "*", node.line, node.col)
            self._expect_int(right, "*", node.line, node.col)
            return left * right

        # Comparison — operands must be int
        if op == ">":
            self._expect_int(left,  ">", node.line, node.col)
            self._expect_int(right, ">", node.line, node.col)
            return left > right

        if op == ">=":
            self._expect_int(left,  ">=", node.line, node.col)
            self._expect_int(right, ">=", node.line, node.col)
            return left >= right

        if op == "<":
            self._expect_int(left,  "<", node.line, node.col)
            self._expect_int(right, "<", node.line, node.col)
            return left < right

        if op == "<=":
            self._expect_int(left,  "<=", node.line, node.col)
            self._expect_int(right, "<=", node.line, node.col)
            return left <= right

        if op == "==":
            if type(left) is not type(right):
                raise RuntimeError_(
                    f"'==' requires same types, got {_type_name(left)} and {_type_name(right)}",
                    node.line, node.col
                )
            return left == right

        if op == "!=":
            if type(left) is not type(right):
                raise RuntimeError_(
                    f"'!=' requires same types, got {_type_name(left)} and {_type_name(right)}",
                    node.line, node.col
                )
            return left != right

        raise RuntimeError_(f"Unknown operator '{op}'", node.line, node.col)

    # ------------------------------------------------------------------ #
    #  Type helpers                                                      #
    # ------------------------------------------------------------------ #

    def _check_type(self, declared: str, value, line: int, col: int):
        # bool is a subclass of int in Python, so check bool first
        if declared == "int" and (not isinstance(value, int) or isinstance(value, bool)):
            raise RuntimeError_(
                f"Type error: expected int, got {_type_name(value)}", line, col
            )
        if declared == "bool" and not isinstance(value, bool):
            raise RuntimeError_(
                f"Type error: expected bool, got {_type_name(value)}", line, col
            )

    def _expect_int(self, value, op: str, line: int, col: int):
        if not isinstance(value, int) or isinstance(value, bool):
            raise RuntimeError_(
                f"Operator '{op}' requires int operands, got {_type_name(value)}",
                line, col
            )


def _type_name(value) -> str:
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    return type(value).__name__
