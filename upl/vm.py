"""
UPL Virtual Machine — executes a compiled Chunk.

Optimisations:
  1. Instructions are plain tuples → fast unpacking, no attribute access.
  2. Variables live in a flat list (slots) → O(1) index access, no dict lookup.
  3. Scope tracked with a scope-stack of saved slot-list lengths;
     SCOPE_POP truncates the slots list — no dict allocation per scope.
  4. Hot opcodes (LOAD, STORE, ADD, JUMP*) are first in the if/elif chain.
  5. Op is IntEnum → integer comparisons (faster than Enum identity checks).
  6. Type checks only at DECLARE/STORE; arithmetic ops skip isinstance.
  7. Blocks without variable declarations skip SCOPE_PUSH/POP entirely
     (the compiler omits those instructions for declaration-free blocks).
  8. Local aliases for stack.append / stack.pop avoid attribute lookup.
"""
from .bytecode import Chunk, Op


class VMError(Exception):
    def __init__(self, message: str, line: int = 0, col: int = 0):
        super().__init__(f"[VM] Line {line}, Col {col}: {message}")
        self.line = line
        self.col  = col


def _type_name(value) -> str:
    if isinstance(value, bool): 
        return "bool"
    if isinstance(value, int):  
        return "int"
    return type(value).__name__


class VM:
    def __init__(self, output=None):
        self._output = output or print

    # ------------------------------------------------------------------ #
    #  Public entry point                                                  #
    # ------------------------------------------------------------------ #

    def run(self, chunk: Chunk):
        instructions = chunk.instructions   # list of (op, a0, a1, line, col)
        slot_names   = chunk.slot_names     # index → variable name (for errors)

        stack       = []
        slots       = []                    # variable storage: slots[index] = value
        slot_types  = []                    # slot_types[index] = 'int'|'bool'
        scope_stack = []                    # saved slot-list lengths for SCOPE_POP

        ip = 0
        n  = len(instructions)

        # Local aliases — avoids attribute lookup on every call
        stack_append = stack.append
        stack_pop    = stack.pop
        output       = self._output

        # Pre-bind integer values of the most-used opcodes for fast comparison
        _LOAD          = Op.LOAD
        _STORE         = Op.STORE
        _JUMP_IF_FALSE = Op.JUMP_IF_FALSE
        _JUMP          = Op.JUMP
        _ADD           = Op.ADD
        _PUSH          = Op.PUSH
        _CMP_LT        = Op.CMP_LT
        _CMP_GT        = Op.CMP_GT
        _CMP_LTE       = Op.CMP_LTE
        _CMP_GTE       = Op.CMP_GTE
        _CMP_EQ        = Op.CMP_EQ
        _CMP_NEQ       = Op.CMP_NEQ
        _MUL           = Op.MUL
        _PRINT         = Op.PRINT
        _DECLARE       = Op.DECLARE
        _SCOPE_PUSH    = Op.SCOPE_PUSH
        _SCOPE_POP     = Op.SCOPE_POP
        _HALT          = Op.HALT
        _POP           = Op.POP

        while ip < n:
            op, a0, a1, line, col = instructions[ip]
            ip += 1

            # Hot path first — ordered by frequency in typical programs
            if op == _LOAD:
                stack_append(slots[a0])

            elif op == _STORE:
                value = stack_pop()
                declared = slot_types[a0]
                if declared == "int" and (not isinstance(value, int) or isinstance(value, bool)):
                    name = slot_names[a0] if a0 < len(slot_names) else str(a0)
                    raise VMError(f"Type error: '{name}' expected int, got {_type_name(value)}", line, col)
                if declared == "bool" and not isinstance(value, bool):
                    name = slot_names[a0] if a0 < len(slot_names) else str(a0)
                    raise VMError(f"Type error: '{name}' expected bool, got {_type_name(value)}", line, col)
                slots[a0] = value

            elif op == _JUMP_IF_FALSE:
                if not stack_pop():
                    ip = a0

            elif op == _JUMP:
                ip = a0

            elif op == _ADD:
                b = stack_pop()
                a = stack_pop()
                stack_append(a + b)

            elif op == _PUSH:
                stack_append(a0)

            elif op == _CMP_LT:
                b = stack_pop()
                a = stack_pop()
                stack_append(a < b)

            elif op == _CMP_GT:
                b = stack_pop()
                a = stack_pop()
                stack_append(a > b)

            elif op == _CMP_LTE:
                b = stack_pop()
                a = stack_pop()
                stack_append(a <= b)

            elif op == _CMP_GTE:
                b = stack_pop()
                a = stack_pop()
                stack_append(a >= b)

            elif op == _CMP_EQ:
                b = stack_pop()
                a = stack_pop()
                stack_append(a == b)

            elif op == _CMP_NEQ:
                b = stack_pop()
                a = stack_pop()
                stack_append(a != b)

            elif op == _MUL:
                b = stack_pop()
                a = stack_pop()
                stack_append(a * b)

            elif op == _PRINT:
                value = stack_pop()
                output("true" if value is True else "false" if value is False else str(value))

            elif op == _DECLARE:
                value = stack_pop()
                slot  = a0
                while len(slots) <= slot:
                    slots.append(None)
                    slot_types.append(None)
                if a1 == "int" and (not isinstance(value, int) or isinstance(value, bool)):
                    name = slot_names[slot] if slot < len(slot_names) else str(slot)
                    raise VMError(f"Type error: '{name}' expected int, got {_type_name(value)}", line, col)
                if a1 == "bool" and not isinstance(value, bool):
                    name = slot_names[slot] if slot < len(slot_names) else str(slot)
                    raise VMError(f"Type error: '{name}' expected bool, got {_type_name(value)}", line, col)
                slots[slot]      = value
                slot_types[slot] = a1

            elif op == _SCOPE_PUSH:
                scope_stack.append(len(slots))

            elif op == _SCOPE_POP:
                saved = scope_stack.pop()
                del slots[saved:]
                del slot_types[saved:]

            elif op == _HALT:
                break

            elif op == _POP:
                stack_pop()

            else:
                raise VMError(f"Unknown opcode: {op}", line, col)
