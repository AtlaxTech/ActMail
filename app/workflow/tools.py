"""Compatibility import for the Module 4 path.

The authoritative implementation moved to :mod:`app.tools.registry` when
permissioned execution was added.  Keeping this module avoids breaking old
learning links while ensuring there is only one live registry.
"""

from app.tools.registry import MockToolStore, ToolRegistry, stable_action_id

__all__ = ["MockToolStore", "ToolRegistry", "stable_action_id"]
