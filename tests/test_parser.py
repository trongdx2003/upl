import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from upl.parser import parse, ParseError
from upl.ast_nodes import (
    Program, Block, VarDecl, Assign, PrintStmt,
    IfStmt, DoWhileStmt, ForStmt,
    BinOp, IntLiteral, BoolLiteral, Identifier
)
import traceback


# ------------------------------------------------------------------ #
#  Helpers                                                             #
# ------------------------------------------------------------------ #

def wrap(code: str) -> str:
    return f"begin {{ {code} }} end"

def first_stmt(code: str):
    return parse(wrap(code)).body.stmts[0]


# ------------------------------------------------------------------ #
#  1. Expressions                                                      #
# ------------------------------------------------------------------ #

def test_int_literal():
    node = first_stmt("print(42);")
    assert isinstance(node, PrintStmt)
    assert isinstance(node.expr, IntLiteral)
    assert node.expr.value == 42
    print("PASS test_int_literal")

def test_bool_literals():
    t = first_stmt("print(true);")
    f = first_stmt("print(false);")
    assert isinstance(t.expr, BoolLiteral) and t.expr.value is True
    assert isinstance(f.expr, BoolLiteral) and f.expr.value is False
    print("PASS test_bool_literals")

def test_identifier_expr():
    node = first_stmt("print(x);")
    assert isinstance(node.expr, Identifier)
    assert node.expr.name == "x"
    print("PASS test_identifier_expr")

def test_addition():
    node = first_stmt("print(1 + 2);")
    expr = node.expr
    assert isinstance(expr, BinOp) and expr.op == "+"
    assert isinstance(expr.left,  IntLiteral) and expr.left.value  == 1
    assert isinstance(expr.right, IntLiteral) and expr.right.value == 2
    print("PASS test_addition")

def test_multiply():
    node = first_stmt("print(3 * 4);")
    expr = node.expr
    assert isinstance(expr, BinOp) and expr.op == "*"
    print("PASS test_multiply")

def test_precedence_mul_over_add():
    # 1 + 2 * 3  →  BinOp(+, 1, BinOp(*, 2, 3))
    node = first_stmt("print(1 + 2 * 3);")
    expr = node.expr
    assert expr.op == "+"
    assert isinstance(expr.right, BinOp) and expr.right.op == "*"
    print("PASS test_precedence_mul_over_add")

def test_parentheses_override_precedence():
    # (1 + 2) * 3  →  BinOp(*, BinOp(+, 1, 2), 3)
    node = first_stmt("print((1 + 2) * 3);")
    expr = node.expr
    assert expr.op == "*"
    assert isinstance(expr.left, BinOp) and expr.left.op == "+"
    print("PASS test_parentheses_override_precedence")

def test_comparison_gt():
    node = first_stmt("print(x > 0);")
    expr = node.expr
    assert isinstance(expr, BinOp) and expr.op == ">"
    print("PASS test_comparison_gt")

def test_comparison_gte():
    node = first_stmt("print(x >= 10);")
    assert node.expr.op == ">="
    print("PASS test_comparison_gte")

def test_comparison_eq():
    node = first_stmt("print(x == 5);")
    assert node.expr.op == "=="
    print("PASS test_comparison_eq")


# ------------------------------------------------------------------ #
#  2. Statements                                                       #
# ------------------------------------------------------------------ #

def test_var_decl_no_init():
    node = first_stmt("int x;")
    assert isinstance(node, VarDecl)
    assert node.var_type == "int" and node.name == "x"
    assert node.init is None
    print("PASS test_var_decl_no_init")

def test_var_decl_with_init():
    node = first_stmt("int x = 5;")
    assert isinstance(node, VarDecl)
    assert isinstance(node.init, IntLiteral) and node.init.value == 5
    print("PASS test_var_decl_with_init")

def test_assign():
    node = first_stmt("x = 3 + 4;")
    assert isinstance(node, Assign)
    assert node.name == "x"
    assert isinstance(node.value, BinOp)
    print("PASS test_assign")

def test_print():
    node = first_stmt("print(99);")
    assert isinstance(node, PrintStmt)
    assert node.expr.value == 99
    print("PASS test_print")

def test_if_no_else():
    node = first_stmt("if (x > 0) then print(x);")
    assert isinstance(node, IfStmt)
    assert node.else_branch is None
    print("PASS test_if_no_else")

def test_if_with_else():
    node = first_stmt("if (x > 0) then print(x); else print(0);")
    assert isinstance(node, IfStmt)
    assert node.else_branch is not None
    print("PASS test_if_with_else")

def test_do_while():
    node = first_stmt("do print(x); while (x > 0);")
    assert isinstance(node, DoWhileStmt)
    assert isinstance(node.body, PrintStmt)
    assert isinstance(node.condition, BinOp)
    print("PASS test_do_while")

def test_for_loop():
    node = first_stmt("for (int i = 0; i > 5; i = i + 1) print(i);")
    assert isinstance(node, ForStmt)
    assert isinstance(node.init,      VarDecl)
    assert isinstance(node.condition, BinOp)
    assert isinstance(node.update,    Assign)
    assert isinstance(node.body,      PrintStmt)
    print("PASS test_for_loop")

def test_nested_block():
    node = first_stmt("{ int y = 1; print(y); }")
    assert isinstance(node, Block)
    assert len(node.stmts) == 2
    print("PASS test_nested_block")


# ------------------------------------------------------------------ #
#  3. Full program                                                     #
# ------------------------------------------------------------------ #

def test_full_program():
    src = """
    begin {
        int x = 10;
        int y = 0;
        do {
            y = y + x;
            x = x + 1;
        } while (x > 5);
        print(y);
    } end
    """
    prog = parse(src)
    assert isinstance(prog, Program)
    assert isinstance(prog.body, Block)
    assert len(prog.body.stmts) == 4
    print("PASS test_full_program")


# ------------------------------------------------------------------ #
#  4. Error cases                                                      #
# ------------------------------------------------------------------ #

def test_missing_begin():
    try:
        parse("{ } end")
        assert False
    except Exception:
        pass
    print("PASS test_missing_begin")

def test_missing_end():
    try:
        parse("begin { }")
        assert False
    except Exception:
        pass
    print("PASS test_missing_end")

def test_missing_semicolon():
    try:
        parse(wrap("int x = 5"))
        assert False
    except Exception:
        pass
    print("PASS test_missing_semicolon")

def test_bad_expression():
    try:
        parse(wrap("print();"))
        assert False
    except Exception:
        pass
    print("PASS test_bad_expression")


# ------------------------------------------------------------------ #
#  Runner                                                              #
# ------------------------------------------------------------------ #

if __name__ == "__main__":
    tests = [
        test_int_literal, test_bool_literals, test_identifier_expr,
        test_addition, test_multiply,
        test_precedence_mul_over_add, test_parentheses_override_precedence,
        test_comparison_gt, test_comparison_gte, test_comparison_eq,
        test_var_decl_no_init, test_var_decl_with_init,
        test_assign, test_print,
        test_if_no_else, test_if_with_else,
        test_do_while, test_for_loop, test_nested_block,
        test_full_program,
        test_missing_begin, test_missing_end,
        test_missing_semicolon, test_bad_expression,
    ]
    failed = 0
    for t in tests:
        try:
            t()
        except Exception as e:
            print(f"FAIL {t.__name__}: {e}")
            traceback.print_exc()
            failed += 1

    print(f"\n{'All tests passed!' if not failed else f'{failed} test(s) failed.'}")
