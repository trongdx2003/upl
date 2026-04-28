import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from upl.lexer import Lexer, LexerError
from upl.token_types import TokenType
import traceback


def tokenize(src):
    return Lexer(src).tokenize()

def types(src):
    return [t.type for t in tokenize(src)]

def values(src):
    return [t.value for t in tokenize(src)]


# ------------------------------------------------------------------ #
#  1. Basic tokens                                                     #
# ------------------------------------------------------------------ #

def test_integer():
    toks = tokenize("42")
    assert toks[0].type  == TokenType.INTEGER
    assert toks[0].value == 42
    assert toks[1].type  == TokenType.EOF
    print("PASS test_integer")

def test_operators():
    result = types("+ * > >= ==")
    assert result == [
        TokenType.PLUS, TokenType.STAR,
        TokenType.GT, TokenType.GTE, TokenType.EQ,
        TokenType.EOF
    ]
    print("PASS test_operators")

def test_delimiters():
    result = types("( ) { } ;")
    assert result == [
        TokenType.LPAREN, TokenType.RPAREN,
        TokenType.LBRACE, TokenType.RBRACE,
        TokenType.SEMICOLON, TokenType.EOF
    ]
    print("PASS test_delimiters")

def test_assign_vs_eq():
    result = types("= ==")
    assert result == [TokenType.ASSIGN, TokenType.EQ, TokenType.EOF]
    print("PASS test_assign_vs_eq")

# ------------------------------------------------------------------ #
#  2. Keywords                                                         #
# ------------------------------------------------------------------ #

def test_keywords():
    src = "begin end int bool true false if then else do while for print"
    expected = [
        TokenType.BEGIN, TokenType.END,
        TokenType.INT, TokenType.BOOL,
        TokenType.BOOL_TRUE, TokenType.BOOL_FALSE,
        TokenType.IF, TokenType.THEN, TokenType.ELSE,
        TokenType.DO, TokenType.WHILE,
        TokenType.FOR, TokenType.PRINT,
        TokenType.EOF,
    ]
    assert types(src) == expected
    print("PASS test_keywords")

# ------------------------------------------------------------------ #
#  3. Identifiers                                                      #
# ------------------------------------------------------------------ #

def test_valid_identifiers():
    for name in ["x", "var", "temp123", "abc99"]:
        toks = tokenize(name)
        assert toks[0].type  == TokenType.IDENTIFIER, f"Failed for {name}"
        assert toks[0].value == name
    print("PASS test_valid_identifiers")

def test_invalid_identifier_digits_then_letters():
    for bad in ["ab12cd", "x1y"]:
        try:
            tokenize(bad)
            assert False, f"Should have raised LexerError for {bad!r}"
        except LexerError:
            pass
    print("PASS test_invalid_identifier_digits_then_letters")

def test_invalid_identifier_starts_with_digit():
    # "1x" — starts with digit, so '1' is an integer token, then 'x' is fine
    # but the spec says identifiers must start with a letter, so "1x" is
    # actually tokenised as INTEGER(1) + IDENTIFIER(x) — not a single bad token.
    toks = tokenize("1x")
    assert toks[0].type == TokenType.INTEGER
    assert toks[1].type == TokenType.IDENTIFIER
    print("PASS test_invalid_identifier_starts_with_digit")

# ------------------------------------------------------------------ #
#  4. Comments                                                         #
# ------------------------------------------------------------------ #

def test_single_line_comment():
    toks = tokenize("42 // this is ignored\n99")
    assert toks[0].value == 42
    assert toks[1].value == 99
    assert toks[2].type  == TokenType.EOF
    print("PASS test_single_line_comment")

def test_block_comment():
    toks = tokenize("1 /* skip this */ 2")
    assert toks[0].value == 1
    assert toks[1].value == 2
    assert toks[2].type  == TokenType.EOF
    print("PASS test_block_comment")

def test_unterminated_block_comment():
    try:
        tokenize("/* oops")
        assert False, "Should have raised LexerError"
    except LexerError:
        pass
    print("PASS test_unterminated_block_comment")

# ------------------------------------------------------------------ #
#  5. Line / col tracking                                              #
# ------------------------------------------------------------------ #

def test_line_col():
    toks = tokenize("begin\n  x")
    assert toks[0].line == 1 and toks[0].col == 1   # begin
    assert toks[1].line == 2 and toks[1].col == 3   # x
    print("PASS test_line_col")

# ------------------------------------------------------------------ #
#  6. Small program snippet                                            #
# ------------------------------------------------------------------ #

def test_small_program():
    src = """
    begin {
        int x = 5;
        // assign
        x = x + 3;
        print(x);
    } end
    """
    toks = tokenize(src)
    tok_types = [t.type for t in toks]
    # spot-check a few
    assert TokenType.BEGIN  in tok_types
    assert TokenType.INT    in tok_types
    assert TokenType.ASSIGN in tok_types
    assert TokenType.PRINT  in tok_types
    assert TokenType.END    in tok_types
    print("PASS test_small_program")


# ------------------------------------------------------------------ #
#  Runner                                                              #
# ------------------------------------------------------------------ #

if __name__ == "__main__":
    tests = [
        test_integer,
        test_operators,
        test_delimiters,
        test_assign_vs_eq,
        test_keywords,
        test_valid_identifiers,
        test_invalid_identifier_digits_then_letters,
        test_invalid_identifier_starts_with_digit,
        test_single_line_comment,
        test_block_comment,
        test_unterminated_block_comment,
        test_line_col,
        test_small_program,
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
