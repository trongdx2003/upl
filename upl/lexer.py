from .token import Token
from .token_types import TokenType, KEYWORDS


class LexerError(Exception):
    def __init__(self, message: str, line: int, col: int):
        super().__init__(f"[Lexer] Line {line}, Col {col}: {message}")
        self.line = line
        self.col  = col


class Lexer:
    """
    Converts UPL source text into a flat list of Tokens.

    Identifier rules (per spec):
      - Must start with a letter
      - May contain letters
      - Digits allowed only at the END
      - Examples: x, var1, temp123
      - Invalid:  1x, ab12cd
    """

    def __init__(self, source: str):
        self.source = source
        self.pos    = 0
        self.line   = 1
        self.col    = 1

    def tokenize(self) -> list[Token]:
        source = self.source
        n      = len(source)
        pos    = 0
        line   = 1
        col    = 1
        tokens = []
        tok_append = tokens.append

        SINGLE = {
            "+": TokenType.PLUS,
            "*": TokenType.STAR,
            ">": TokenType.GT,
            "<": TokenType.LT,
            "=": TokenType.ASSIGN,
            "(": TokenType.LPAREN,
            ")": TokenType.RPAREN,
            "{": TokenType.LBRACE,
            "}": TokenType.RBRACE,
            ";": TokenType.SEMICOLON,
        }

        while True:
            # Skip whitespace and comments inline
            while pos < n:
                ch = source[pos]
                if ch == " " or ch == "\t" or ch == "\r":
                    pos += 1
                    col += 1
                elif ch == "\n":
                    pos += 1
                    line += 1
                    col = 1
                elif ch == "/" and pos + 1 < n and source[pos + 1] == "/":
                    end = source.find("\n", pos + 2)
                    if end == -1:
                        pos = n
                    else:
                        pos = end          # leave \n to be consumed next iter
                elif ch == "/" and pos + 1 < n and source[pos + 1] == "*":
                    start_line, start_col = line, col
                    pos += 2
                    col += 2
                    end = source.find("*/", pos)
                    if end == -1:
                        raise LexerError("Unterminated block comment",
                                         start_line, start_col)

                    segment = source[pos:end]
                    nl = segment.count("\n")
                    if nl:
                        line += nl
                        col = len(segment) - segment.rfind("\n")
                    else:
                        col += len(segment) + 2   # +2 for */
                    pos = end + 2
                else:
                    break

            if pos >= n:
                tok_append(Token(TokenType.EOF, None, line, col))
                break

            tok_line, tok_col = line, col
            ch = source[pos]

            # Integer literal
            if ch.isdigit():
                start = pos
                pos += 1
                while pos < n and source[pos].isdigit():
                    pos += 1
                value = int(source[start:pos])
                col += pos - start
                tok_append(Token(TokenType.INTEGER, value, tok_line, tok_col))
                continue

            # Identifier / keyword
            if ch.isalpha():
                start = pos
                pos += 1
                while pos < n and source[pos].isalpha():
                    pos += 1

                while pos < n and source[pos].isdigit():
                    pos += 1

                if pos < n and source[pos].isalpha():
                    while pos < n and source[pos].isalnum():
                        pos += 1
                    bad = source[start:pos]
                    raise LexerError(
                        f"Invalid identifier {bad!r}: letters may not follow digits",
                        tok_line, tok_col
                    )
                name = source[start:pos]
                col += pos - start
                tok_type = KEYWORDS.get(name, TokenType.IDENTIFIER)
                tok_append(Token(tok_type, name, tok_line, tok_col))
                continue

            # Binary operators
            if ch == ">" and pos + 1 < n and source[pos + 1] == "=":
                tok_append(Token(TokenType.GTE, ">=", tok_line, tok_col))
                pos += 2
                col += 2
                continue
            if ch == "<" and pos + 1 < n and source[pos + 1] == "=":
                tok_append(Token(TokenType.LTE, "<=", tok_line, tok_col))
                pos += 2
                col += 2
                continue
            if ch == "=" and pos + 1 < n and source[pos + 1] == "=":
                tok_append(Token(TokenType.EQ, "==", tok_line, tok_col))
                pos += 2
                col += 2
                continue
            if ch == "!" and pos + 1 < n and source[pos + 1] == "=":
                tok_append(Token(TokenType.NEQ, "!=", tok_line, tok_col))
                pos += 2
                col += 2
                continue

            # Single-character tokens
            tt = SINGLE.get(ch)
            if tt is not None:
                tok_append(Token(tt, ch, tok_line, tok_col))
                pos += 1
                col += 1
                continue

            raise LexerError(f"Unexpected character {ch!r}", tok_line, tok_col)

        return tokens
