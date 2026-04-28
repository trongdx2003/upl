from .token import Token
from .token_types import TokenType
from .lexer import Lexer
from . import ast_nodes as ast


class ParseError(Exception):
    def __init__(self, message: str, line: int, col: int):
        super().__init__(f"[Parser] Line {line}, Col {col}: {message}")
        self.message = message
        self.line = line
        self.col  = col


_STMT_STARTERS = {
    TokenType.INT,
    TokenType.BOOL,
    TokenType.IF,
    TokenType.DO,
    TokenType.FOR,
    TokenType.PRINT,
    TokenType.LBRACE,
    TokenType.END,
}


class Parser:
    """
    Recursive-descent parser for UPL.

    Grammar (simplified):
        program     → 'begin' block 'end'
        block       → '{' stmt* '}'
        stmt        → var_decl | assign | if_stmt | do_while
                    | for_stmt | print_stmt | block
        var_decl    → ('int'|'bool') IDENT ('=' expr)? ';'
        assign      → IDENT '=' expr ';'
        if_stmt     → 'if' '(' expr ')' 'then' stmt ('else' stmt)?
        do_while    → 'do' stmt 'while' '(' expr ')' ';'
        for_stmt    → 'for' '(' for_init ';' expr ';' for_update ')' stmt
        for_init    → var_decl_no_semi | assign_no_semi
        for_update  → assign_no_semi
        print_stmt  → 'print' '(' expr ')' ';'

        expr        → comparison
        comparison  → addition (('>'|'>='|'==') addition)?
        addition    → multiply ('+' multiply)*
        multiply    → primary ('*' primary)*
        primary     → INT_LIT | 'true' | 'false' | IDENT | '(' expr ')'

    Error recovery (panic mode):
        On a ParseError the parser records the error, then calls
        _synchronize() which discards tokens until it finds a ';' or a
        token that can start a new statement.  This lets the parser
        continue and collect multiple errors in one pass — the same
        strategy used by GCC/Clang.
        All collected errors are available in Parser.errors after parse().
    """

    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos    = 0
        self.errors: list[ParseError] = []
        # Names of variables whose declarations failed to parse.
        # The compiler uses this to suppress spurious "undefined variable"
        # cascade errors that are caused by the dropped declaration.
        self.poisoned_names: set[str] = set()

    def _peek(self) -> Token:
        return self.tokens[self.pos]

    def _advance(self) -> Token:
        tok = self.tokens[self.pos]
        if tok.type != TokenType.EOF:
            self.pos += 1
        return tok

    def _check(self, *types: TokenType) -> bool:
        return self._peek().type in types

    def _match(self, *types: TokenType) -> bool:
        if self._check(*types):
            self._advance()
            return True
        return False

    def _expect(self, type_: TokenType, msg: str = "") -> Token:
        tok = self._peek()
        if tok.type != type_:
            hint = msg or f"expected {type_.name}"
            raise ParseError(hint, tok.line, tok.col)
        return self._advance()

    def _pos_of(self) -> tuple[int, int]:
        t = self._peek()
        return t.line, t.col

    def _record(self, err: ParseError):
        """Store an error without stopping the parse."""
        self.errors.append(err)

    def _synchronize(self):
        """
        Panic-mode recovery: discard tokens until we find a safe place to
        resume.  We stop at:
          - a ';'  (end of a statement — consume it and resume after)
          - a token that starts a new statement (don't consume it)
          - EOF / '}'  (end of block or file)
        """
        while not self._check(TokenType.EOF):
            if self._check(TokenType.SEMICOLON):
                self._advance()   # consume the ';' then resume
                return
            if self._peek().type in _STMT_STARTERS:
                return
            if self._check(TokenType.RBRACE):
                return
            self._advance()

    def parse(self) -> ast.Program:
        line, col = self._pos_of()
        self._expect(TokenType.BEGIN, "program must start with 'begin'")
        body = self._parse_block()
        self._expect(TokenType.END, "program must end with 'end'")
        self._expect(TokenType.EOF, "unexpected tokens after 'end'")
        return ast.Program(body=body, line=line, col=col)

    def _parse_block(self) -> ast.Block:
        line, col = self._pos_of()
        self._expect(TokenType.LBRACE, "expected '{'")
        stmts = []
        while not self._check(TokenType.RBRACE, TokenType.EOF):
            stmt = self._parse_stmt_safe()
            if stmt is not None:
                stmts.append(stmt)
        self._expect(TokenType.RBRACE, "expected '}'")
        return ast.Block(stmts=stmts, line=line, col=col)

    def _parse_stmt_safe(self) -> ast.Node | None:
        """Parse one statement, recovering on error instead of propagating."""
        # If this looks like a var decl, remember the name before we try —
        # if parsing fails we'll add it to poisoned_names so the compiler
        # doesn't emit a spurious "undefined variable" cascade error.
        candidate_name: str | None = None
        if self._check(TokenType.INT, TokenType.BOOL):
            next_pos = self.pos + 1
            if next_pos < len(self.tokens) and \
               self.tokens[next_pos].type == TokenType.IDENTIFIER:
                candidate_name = self.tokens[next_pos].value

        try:
            return self._parse_stmt()
        except ParseError as e:
            self._record(e)
            if candidate_name is not None:
                self.poisoned_names.add(candidate_name)
            self._synchronize()
            return None

    def _parse_stmt(self) -> ast.Node:
        tok = self._peek()

        if tok.type in (TokenType.INT, TokenType.BOOL):
            return self._parse_var_decl()

        if tok.type == TokenType.IDENTIFIER:
            return self._parse_assign()

        if tok.type == TokenType.IF:
            return self._parse_if()

        if tok.type == TokenType.DO:
            return self._parse_do_while()

        if tok.type == TokenType.FOR:
            return self._parse_for()

        if tok.type == TokenType.PRINT:
            return self._parse_print()

        if tok.type == TokenType.LBRACE:
            return self._parse_block()

        raise ParseError(f"unexpected token '{tok.value}'", tok.line, tok.col)

    def _parse_var_decl(self, require_semi: bool = True) -> ast.VarDecl:
        line, col = self._pos_of()
        type_tok  = self._advance()          # 'int' or 'bool'
        var_type  = type_tok.value

        name_tok  = self._expect(TokenType.IDENTIFIER, "expected variable name")
        name      = name_tok.value

        init = None
        if self._match(TokenType.ASSIGN):
            init = self._parse_expr()

        if require_semi:
            self._expect(TokenType.SEMICOLON, "expected ';' after declaration")

        return ast.VarDecl(var_type=var_type, name=name, init=init, line=line, col=col)

    def _parse_assign(self, require_semi: bool = True) -> ast.Assign:
        line, col = self._pos_of()
        name_tok  = self._expect(TokenType.IDENTIFIER)
        name      = name_tok.value

        self._expect(TokenType.ASSIGN, f"expected '=' after '{name}'")
        value = self._parse_expr()

        if require_semi:
            self._expect(TokenType.SEMICOLON, "expected ';' after assignment")

        return ast.Assign(name=name, value=value, line=line, col=col)

    def _parse_if(self) -> ast.IfStmt:
        line, col = self._pos_of()
        self._advance()  # 'if'
        self._expect(TokenType.LPAREN, "expected '(' after 'if'")
        condition = self._parse_expr()
        self._expect(TokenType.RPAREN, "expected ')' after condition")
        self._expect(TokenType.THEN,   "expected 'then' after condition")
        then_branch = self._parse_stmt()

        else_branch = None
        if self._match(TokenType.ELSE):
            else_branch = self._parse_stmt()

        return ast.IfStmt(condition=condition, then_branch=then_branch,
                          else_branch=else_branch, line=line, col=col)

    def _parse_do_while(self) -> ast.DoWhileStmt:
        line, col = self._pos_of()
        self._advance()  # 'do'
        body = self._parse_stmt()
        self._expect(TokenType.WHILE,  "expected 'while' after do-body")
        self._expect(TokenType.LPAREN, "expected '(' after 'while'")
        condition = self._parse_expr()
        self._expect(TokenType.RPAREN, "expected ')' after condition")
        self._expect(TokenType.SEMICOLON, "expected ';' after do-while")
        return ast.DoWhileStmt(body=body, condition=condition, line=line, col=col)

    def _parse_for(self) -> ast.ForStmt:
        line, col = self._pos_of()
        self._advance()  # 'for'
        self._expect(TokenType.LPAREN, "expected '(' after 'for'")

        if self._check(TokenType.INT, TokenType.BOOL):
            init = self._parse_var_decl(require_semi=True)
        else:
            init = self._parse_assign(require_semi=True)

        condition = self._parse_expr()
        self._expect(TokenType.SEMICOLON, "expected ';' after for-condition")

        update = self._parse_assign(require_semi=False)
        self._expect(TokenType.RPAREN, "expected ')' after for-update")

        body = self._parse_stmt()
        return ast.ForStmt(init=init, condition=condition,
                           update=update, body=body, line=line, col=col)

    def _parse_print(self) -> ast.PrintStmt:
        line, col = self._pos_of()
        self._advance()  # 'print'
        self._expect(TokenType.LPAREN,    "expected '(' after 'print'")
        expr = self._parse_expr()
        self._expect(TokenType.RPAREN,    "expected ')' after expression")
        self._expect(TokenType.SEMICOLON, "expected ';' after print")
        return ast.PrintStmt(expr=expr, line=line, col=col)

    def _parse_expr(self) -> ast.Node:
        return self._parse_comparison()

    def _parse_comparison(self) -> ast.Node:
        line, col = self._pos_of()
        left = self._parse_addition()

        if self._check(TokenType.GT, TokenType.GTE,
                       TokenType.LT, TokenType.LTE,
                       TokenType.EQ, TokenType.NEQ):
            op_tok = self._advance()
            right  = self._parse_addition()
            return ast.BinOp(op=op_tok.value, left=left, right=right,
                             line=line, col=col)
        return left

    def _parse_addition(self) -> ast.Node:
        line, col = self._pos_of()
        left = self._parse_multiply()

        while self._check(TokenType.PLUS):
            op_tok = self._advance()
            right  = self._parse_multiply()
            left   = ast.BinOp(op=op_tok.value, left=left, right=right,
                               line=line, col=col)
            line, col = self._pos_of()
        return left

    def _parse_multiply(self) -> ast.Node:
        line, col = self._pos_of()
        left = self._parse_primary()

        while self._check(TokenType.STAR):
            op_tok = self._advance()
            right  = self._parse_primary()
            left   = ast.BinOp(op=op_tok.value, left=left, right=right,
                               line=line, col=col)
            line, col = self._pos_of()
        return left

    def _parse_primary(self) -> ast.Node:
        tok = self._peek()

        if tok.type == TokenType.INTEGER:
            self._advance()
            return ast.IntLiteral(value=tok.value, line=tok.line, col=tok.col)

        if tok.type == TokenType.BOOL_TRUE:
            self._advance()
            return ast.BoolLiteral(value=True, line=tok.line, col=tok.col)

        if tok.type == TokenType.BOOL_FALSE:
            self._advance()
            return ast.BoolLiteral(value=False, line=tok.line, col=tok.col)

        if tok.type == TokenType.IDENTIFIER:
            self._advance()
            return ast.Identifier(name=tok.value, line=tok.line, col=tok.col)

        if tok.type == TokenType.LPAREN:
            self._advance()
            expr = self._parse_expr()
            self._expect(TokenType.RPAREN, "expected ')' to close expression")
            return expr

        raise ParseError(
            f"unexpected token '{tok.value}' in expression",
            tok.line, tok.col
        )


def parse(source: str) -> ast.Program:
    tokens = Lexer(source).tokenize()
    parser = Parser(tokens)
    program = parser.parse()
    if parser.errors:
        raise parser.errors[0]
    return program


def parse_collecting(source: str):
    """
    Like parse(), but returns (program, errors) instead of raising.
    Used by the compiler so parse errors are folded into MultiCompileError
    alongside semantic errors.
    """
    tokens = Lexer(source).tokenize()
    parser = Parser(tokens)
    program = parser.parse()
    # Attach poisoned_names directly onto the program object so the
    # compiler can access it without changing the ast_nodes signature.
    program.poisoned_names = parser.poisoned_names
    return program, parser.errors
