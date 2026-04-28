from __future__ import annotations

class EnvironmentError(Exception):
    pass


class Environment:
    """
    A single scope frame.

    Scopes are chained: each Environment holds a reference to its
    enclosing (parent) scope.  Variable lookup walks the chain outward;
    assignment only touches the frame where the name was declared.
    """

    def __init__(self, parent: Environment | None = None):
        self._vars:   dict[str, object] = {}
        self._types:  dict[str, str]    = {}
        self.parent = parent

    # ------------------------------------------------------------------ #
    #  Declaration                                                       #
    # ------------------------------------------------------------------ #

    def declare(self, name: str, var_type: str, value=None):
        """Declare a new variable in THIS scope."""
        if name in self._vars:
            raise EnvironmentError(f"Variable '{name}' already declared in this scope")
        default = 0 if var_type == "int" else False
        self._vars[name]  = value if value is not None else default
        self._types[name] = var_type

    # ------------------------------------------------------------------ #
    #  Lookup                                                            #
    # ------------------------------------------------------------------ #

    def get(self, name: str):
        """Walk the scope chain to find the value."""
        if name in self._vars:
            return self._vars[name]
        if self.parent:
            return self.parent.get(name)
        raise EnvironmentError(f"Undefined variable '{name}'")

    def get_type(self, name: str) -> str:
        if name in self._types:
            return self._types[name]
        if self.parent:
            return self.parent.get_type(name)
        raise EnvironmentError(f"Undefined variable '{name}'")

    # ------------------------------------------------------------------ #
    #  Assignment                                                        #
    # ------------------------------------------------------------------ #

    def assign(self, name: str, value):
        """Update an existing variable — searches the scope chain."""
        if name in self._vars:
            self._vars[name] = value
            return
        if self.parent:
            self.parent.assign(name, value)
            return
        raise EnvironmentError(f"Undefined variable '{name}'")

    def is_declared(self, name: str) -> bool:
        if name in self._vars:
            return True
        return self.parent.is_declared(name) if self.parent else False

    # ------------------------------------------------------------------ #
    #  Child scope factory                                               #
    # ------------------------------------------------------------------ #

    def new_child(self) -> Environment:
        return Environment(parent=self)

    def __repr__(self):
        return f"Environment({self._vars}, parent={'...' if self.parent else None})"
