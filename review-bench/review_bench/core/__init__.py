"""Core: the shared contracts. Standard library only; imports no other review_bench module.

Everything else (runner, mine, learn, product) depends on core and talks to the
other modules only through files whose formats are defined here: packs, tasks,
run cards and lesson files.
"""

__version__ = "0.7.0"
