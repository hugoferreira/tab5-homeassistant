"""The Python subset that transpile.py turns into C++ (the firmware) and Java (the Android panel).

A logic module written in it runs as ordinary Python, so pytest checks the behaviour once; transpile.py emits the
same functions for both panels. The subset:

- module constants: `NAME: int = expr`, `float`, `bool`, or `Array[...]` of numbers, evaluated by importing the module;
  module names that start with `_` are Python only (helpers for working the constants out) and are not emitted;
- structs: classes decorated with @struct, fields `name: int = 0`, `float`, `bool`, `Array[T, N]` (numbers or
  structs), or another struct (`= make(Other)`), each with a default;
- functions with annotated parameters and return (`-> None` for none); structs are passed by reference;
- locals annotated where first assigned (`x: float = ...`); then assignment, augmented assignment, if/elif/else,
  `for i in range(...)`, while, return, break, continue;
- arithmetic (`/` is always true division; `//` and `%` floor, as in Python), comparisons, and/or/not, the
  conditional expression, int(), float(), abs(), min(), max(), math.sin/cos/sqrt/floor/hypot;
- calls to the module's functions and to @extern functions, which each host provides (random numbers).

Floats are 32-bit in C++ and Java and 64-bit in Python: compare traces with a tolerance.
"""
import dataclasses
import random


class Array(list):
    """A fixed-length array: Array[float, 7] in an annotation."""

    def __class_getitem__(cls, item):
        return (cls, item)


def array(n, make=float):
    """A struct field's default: `x: Array[float, N] = array(N)`; `array(N, Burst)` for structs."""
    return dataclasses.field(default_factory=lambda: Array(make() for _ in range(n)))


def make(cls):
    """A struct field's default when the field is itself a struct: `flutter: Flutter = make(Flutter)`."""
    return dataclasses.field(default_factory=cls)


def struct(cls):
    return dataclasses.dataclass(cls)


def extern(fn):
    """A function each host provides; this body is what Python runs."""
    fn.__extern__ = True
    return fn


_random = random.Random()


@extern
def rnd(n: int) -> int:
    """A random number from 0 to n - 1 (n > 0)."""
    return _random.randrange(n)
