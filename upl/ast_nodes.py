from dataclasses import dataclass, field, KW_ONLY
from typing import Optional, List


@dataclass
class Node:
    _: KW_ONLY
    line: int = 0
    col:  int = 0


@dataclass
class IntLiteral(Node):
    value: int

@dataclass
class BoolLiteral(Node):
    value: bool

@dataclass
class Identifier(Node):
    name: str

@dataclass
class BinOp(Node):
    op:    str
    left:  Node
    right: Node

@dataclass
class VarDecl(Node):
    var_type: str
    name:     str
    init:     Optional[Node] = None

@dataclass
class Assign(Node):
    name:  str
    value: Node

@dataclass
class PrintStmt(Node):
    expr: Node

@dataclass
class IfStmt(Node):
    condition:   Node
    then_branch: Node
    else_branch: Optional[Node] = None

@dataclass
class DoWhileStmt(Node):
    body:      Node
    condition: Node

@dataclass
class ForStmt(Node):
    init:      Node
    condition: Node
    update:    Node
    body:      Node

@dataclass
class Block(Node):
    stmts: List[Node] = field(default_factory=list)

@dataclass
class Program(Node):
    body: Block
