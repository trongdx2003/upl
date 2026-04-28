from enum import Enum, auto

class TokenType(Enum):
    # Literals
    INTEGER     = auto()
    BOOL_TRUE   = auto()
    BOOL_FALSE  = auto()

    # Identifiers & Keywords
    IDENTIFIER  = auto()
    INT         = auto()
    BOOL        = auto()
    BEGIN       = auto()
    END         = auto()
    IF          = auto()
    THEN        = auto()
    ELSE        = auto()
    DO          = auto()
    WHILE       = auto()
    FOR         = auto()
    PRINT       = auto()

    # Operators
    PLUS        = auto()
    STAR        = auto()
    GT          = auto()
    GTE         = auto()
    LT          = auto()
    LTE         = auto()
    EQ          = auto()
    NEQ         = auto()
    ASSIGN      = auto()

    # Delimiters
    LPAREN      = auto()
    RPAREN      = auto()
    LBRACE      = auto()
    RBRACE      = auto()
    SEMICOLON   = auto()

    # Special
    EOF         = auto()


KEYWORDS = {
    "begin": TokenType.BEGIN,
    "end":   TokenType.END,
    "int":   TokenType.INT,
    "bool":  TokenType.BOOL,
    "true":  TokenType.BOOL_TRUE,
    "false": TokenType.BOOL_FALSE,
    "if":    TokenType.IF,
    "then":  TokenType.THEN,
    "else":  TokenType.ELSE,
    "do":    TokenType.DO,
    "while": TokenType.WHILE,
    "for":   TokenType.FOR,
    "print": TokenType.PRINT,
}
