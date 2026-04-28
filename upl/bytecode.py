
from enum import IntEnum, auto
from dataclasses import dataclass, field


class Op(IntEnum):
    # Stack / literals
    PUSH          = auto()
    POP           = auto()

    # Arithmetic
    ADD           = auto()
    MUL           = auto()

    # Comparison  (result is bool)
    CMP_GT        = auto()
    CMP_GTE       = auto()
    CMP_LT        = auto()
    CMP_LTE       = auto()
    CMP_EQ        = auto()
    CMP_NEQ       = auto()

    # Variables  (arg = slot index, not name)
    LOAD          = auto() 
    STORE         = auto()
    DECLARE       = auto()

    # Scope
    SCOPE_PUSH    = auto()
    SCOPE_POP     = auto()

    # Control flow
    JUMP          = auto()
    JUMP_IF_FALSE = auto()

    # I/O
    PRINT         = auto()

    # Program end
    HALT          = auto()


_NONE = None

@dataclass
class Chunk:
    """Flat list of instruction tuples produced by the compiler."""
    instructions: list = field(default_factory=list)

    # slot_names: maps slot_index → variable name (for disassembly / errors)
    slot_names: list = field(default_factory=list)

    def emit(self, op: Op, arg0=None, arg1=None,
             line: int = 0, col: int = 0) -> int:
        self.instructions.append((op, arg0, arg1, line, col))
        return len(self.instructions) - 1

    def patch(self, idx: int, arg0=None, arg1=None):
        old = self.instructions[idx]
        self.instructions[idx] = (old[0], arg0, arg1, old[3], old[4])

    def __len__(self):
        return len(self.instructions)

    def disassemble(self) -> str:
        lines = []
        for i, (op, a0, a1, ln, col) in enumerate(self.instructions):
            # resolve slot indices back to names for readability
            if op in (Op.LOAD, Op.STORE, Op.DECLARE) and isinstance(a0, int):
                name = self.slot_names[a0] if a0 < len(self.slot_names) else a0
                a0_str = f"{a0}({name})"
            else:
                a0_str = repr(a0) if a0 is not None else ""
            a1_str = repr(a1) if a1 is not None else ""
            args_str = "  " + ", ".join(filter(None, [a0_str, a1_str]))
            lines.append(f"  {i:04d}  {Op(op).name:<16}{args_str}")
        return "\n".join(lines)
