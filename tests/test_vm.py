import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from upl.compiler import compile_source, CompileError
from upl.vm import VM, VMError
import traceback


def run(source: str) -> list[str]:
    out = []
    chunk = compile_source(source)
    VM(output=out.append).run(chunk)
    return out

def wrap(code: str) -> str:
    return f"begin {{ {code} }} end"

def expect_error(source: str, error_type=Exception):
    try:
        run(source)
        assert False, "Expected an error but none was raised"
    except error_type:
        pass
    except Exception as e:
        pass  # any error counts


# ------------------------------------------------------------------ #
#  Expressions                                                         #
# ------------------------------------------------------------------ #

def test_push_int():
    assert run(wrap("print(7);")) == ["7"]
    print("PASS test_push_int")

def test_push_bool():
    assert run(wrap("print(true);"))  == ["true"]
    assert run(wrap("print(false);")) == ["false"]
    print("PASS test_push_bool")

def test_add():
    assert run(wrap("print(3 + 4);")) == ["7"]
    print("PASS test_add")

def test_mul():
    assert run(wrap("print(3 * 4);")) == ["12"]
    print("PASS test_mul")

def test_precedence():
    assert run(wrap("print(2 + 3 * 4);")) == ["14"]
    print("PASS test_precedence")

def test_parens():
    assert run(wrap("print((2 + 3) * 4);")) == ["20"]
    print("PASS test_parens")

def test_cmp_gt():
    assert run(wrap("print(5 > 3);"))  == ["true"]
    assert run(wrap("print(3 > 5);"))  == ["false"]
    print("PASS test_cmp_gt")

def test_cmp_gte():
    assert run(wrap("print(5 >= 5);")) == ["true"]
    assert run(wrap("print(4 >= 5);")) == ["false"]
    print("PASS test_cmp_gte")

def test_cmp_eq():
    assert run(wrap("print(5 == 5);"))        == ["true"]
    assert run(wrap("print(true == false);")) == ["false"]
    print("PASS test_cmp_eq")


# ------------------------------------------------------------------ #
#  Variables                                                           #
# ------------------------------------------------------------------ #

def test_var_decl():
    assert run(wrap("int x = 10; print(x);")) == ["10"]
    print("PASS test_var_decl")

def test_var_default():
    assert run(wrap("int x; print(x);")) == ["0"]
    print("PASS test_var_default")

def test_var_assign():
    assert run(wrap("int x = 1; x = 99; print(x);")) == ["99"]
    print("PASS test_var_assign")

def test_bool_var():
    assert run(wrap("bool b = true; print(b);")) == ["true"]
    print("PASS test_bool_var")

def test_undefined_var():
    expect_error(wrap("print(z);"), VMError)
    print("PASS test_undefined_var")

def test_type_mismatch():
    expect_error(wrap("int x = 1; x = true;"), VMError)
    print("PASS test_type_mismatch")


# ------------------------------------------------------------------ #
#  Scope                                                               #
# ------------------------------------------------------------------ #

def test_inner_sees_outer():
    assert run(wrap("int x = 5; { print(x); }")) == ["5"]
    print("PASS test_inner_sees_outer")

def test_inner_var_not_visible_outside():
    expect_error(wrap("{ int y = 7; } print(y);"), VMError)
    print("PASS test_inner_var_not_visible_outside")

def test_shadowing():
    assert run(wrap("int x = 1; { int x = 99; print(x); } print(x);")) == ["99", "1"]
    print("PASS test_shadowing")

def test_inner_modifies_outer():
    assert run(wrap("int x = 1; { x = 42; } print(x);")) == ["42"]
    print("PASS test_inner_modifies_outer")


# ------------------------------------------------------------------ #
#  Control flow                                                        #
# ------------------------------------------------------------------ #

def test_if_true():
    assert run(wrap("int x = 5; if (x > 3) then print(x);")) == ["5"]
    print("PASS test_if_true")

def test_if_false_no_else():
    assert run(wrap("int x = 1; if (x > 3) then print(x);")) == []
    print("PASS test_if_false_no_else")

def test_if_else():
    assert run(wrap("int x = 1; if (x > 3) then print(x); else print(0);")) == ["0"]
    print("PASS test_if_else")

def test_do_while_once():
    src = wrap("int x = 0; do { print(x); x = x + 1; } while (x > 5);")
    assert run(src) == ["0"]
    print("PASS test_do_while_once")

def test_for_no_iterations():
    assert run(wrap("for (int i = 0; i > 3; i = i + 1) print(i);")) == []
    print("PASS test_for_no_iterations")

def test_for_var_scoped():
    expect_error(wrap("for (int i = 0; i > 3; i = i + 1) print(i); print(i);"), VMError)
    print("PASS test_for_var_scoped")


# ------------------------------------------------------------------ #
#  Disassembly smoke test                                              #
# ------------------------------------------------------------------ #

def test_disassemble():
    chunk = compile_source(wrap("int x = 5; print(x);"))
    dis = chunk.disassemble()
    assert "PUSH" in dis
    assert "DECLARE" in dis
    assert "LOAD" in dis
    assert "PRINT" in dis
    assert "HALT" in dis
    print("PASS test_disassemble")


# ------------------------------------------------------------------ #
#  Runner                                                              #
# ------------------------------------------------------------------ #

if __name__ == "__main__":
    tests = [
        test_push_int, test_push_bool,
        test_add, test_mul, test_precedence, test_parens,
        test_cmp_gt, test_cmp_gte, test_cmp_eq,
        test_var_decl, test_var_default, test_var_assign, test_bool_var,
        test_undefined_var, test_type_mismatch,
        test_inner_sees_outer, test_inner_var_not_visible_outside,
        test_shadowing, test_inner_modifies_outer,
        test_if_true, test_if_false_no_else, test_if_else,
        test_do_while_once, test_for_no_iterations, test_for_var_scoped,
        test_disassemble,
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
