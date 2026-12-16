"""The Python subset that transpile.py turns into C++ (the firmware) and Java (the Android panel).

A logic module written in it runs as ordinary Python, so pytest checks the behaviour once; transpile.py emits the
same functions for both panels. The subset:

- module constants: `NAME: int = expr`, `float`, `bool`, `str`, or `Array[...]` of them, evaluated by importing the
  module; module names that start with `_` are Python only (helpers for working the constants out) and are not
  emitted, nor is a module-level `assert` (a check of the tables on import). size() and pad() below size and fill an Array of the house's items;
- structs: classes decorated with @struct, fields `name: int = 0`, `float`, `bool`, `str`, `Array[T, N]` (numbers,
  str or structs), or another struct (`= make(Other)`), each with a default;
- functions with annotated parameters and return (`-> None` for none); structs are passed by reference, and a
  function returns no struct or array (C++ would copy it where Python and Java share it: fill one passed in);
- locals annotated where first assigned (`x: float = ...`), once: a name already in scope is not annotated again;
  then assignment, augmented assignment, if/elif/else, `for i in range(...)` (the bound is read once, as in Python), `for c in text` (each code
  point as a str of one; the body may not assign the text), `ascii_lower(text)`,
  while, return, break, continue. Every path of a function that returns a value ends in a return;
- arithmetic (`/` is always true division; `//` and `%` floor, as in Python), comparisons, and/or/not, the
  conditional expression, int(), float(), abs(), min(), max(), math.sin/cos/sqrt/floor/hypot/atan2;
- str: constants, fields and `Array[str, N]` of printable text; `+` joins two, str() of an int, len(),
  `s.startswith(p)`, `s.find(p)` and `s.find(p, start)`, == and !=. len() and find() count code points in all three
  languages (C++ holds UTF-8, Java UTF-16; each has a helper), and find() follows Python: a negative start counts
  from the end, and a start past the end finds nothing, not even ''; `s[start:end]` (either bound may be left out,
  no step) slices by code points as Python does;
- calls to the module's functions, to other logic modules' (`from . import text_logic as text`; no local may take
  the alias's name), and to @extern functions, which each host provides (random numbers). An extern is int -> int;
  in Java it throws IllegalStateException until the host sets it. rnd(n) takes n >= 1: Python raises, Java's
  nextInt throws and the Tab5 asserts otherwise.

What the three languages would do differently is refused with its line:

- an int is 32 bits in C++ and Java: a literal or constant past that range;
- C++ leaves the order of a call's arguments and of an operator's operands open: two calls in one expression that
  change an argument or draw from an extern, unless `and`, `or` or a conditional expression separates them; such
  calls on both sides of an assignment; and a read of what such a call changes beside it (`bump(s) + s.n`), or in
  the target it assigns (`s.n += bump(s)`, `s.v[s.n] = bump(s)`), where C++17, Java and Python order them apart;
- `==` and `!=` between a float and an int (the float is 32 bits in C++ and Java, 64 in Python);
- a name C++ or Java reserves, or one the generated code uses (`Math`, `String`, `std`, the logic_runtime helpers,
  a loop's `<i>_end`); assigning a module constant or a str parameter (a view in C++);
- an Array field whose `array(N, make)` default makes another type than it holds.

What is not refused, and only the Python run of the tests checks (tests/test_transpile.py):

- an int past 32 bits at run time: the tests check every logic function's int result, every int field of the structs
  handed to one, and every int() of a float (past the range C++ leaves it undefined and Java saturates);
- an index outside an Array: Array raises, as Java does; a module constant's array is checked the same way there.

Floats are 32-bit in C++ and Java and 64-bit in Python: traces are compared with a tolerance. The generated C++ turns
fused multiply-add off (logic_runtime.h: GCC's default fuses outside ISO mode and clang's within an expression; Java
never does), so the two panels round alike.
"""
import dataclasses
import random


class Array(list):
    """A fixed-length array: Array[float, 7] in an annotation. An index outside 0..len-1 raises, as Java's does (C++
    would read past it): Python's negative indices are not in the subset."""

    def __class_getitem__(cls, item):
        return (cls, item)

    def _check(self, i):
        if not isinstance(i, slice) and not 0 <= i < len(self):
            raise IndexError(f'index {i} outside an Array of {len(self)}')

    def __getitem__(self, i):
        self._check(i)
        return super().__getitem__(i)

    def __setitem__(self, i, value):
        self._check(i)
        super().__setitem__(i, value)


def array(n, make=float):
    """A struct field's default: `x: Array[float, N] = array(N)`; `array(N, int)`, `array(N, str)`, `array(N, Burst)`
    for the others: make is the annotation's element type (transpile.py checks)."""
    return dataclasses.field(default_factory=lambda: Array(make() for _ in range(n)))


def make(cls):
    """A struct field's default when the field is itself a struct: `flutter: Flutter = make(Flutter)`."""
    return dataclasses.field(default_factory=cls)


def size(n):
    """An Array's length for n items of the house: at least one, so a home without any still transpiles."""
    return max(1, n)


def pad(values, n, fill):
    """`values` filled out to n with `fill`: a constant Array of size() items."""
    return list(values) + [fill] * (n - len(values))


def struct(cls):
    return dataclasses.dataclass(cls)


_ASCII_LOWER = str.maketrans('ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz')


def ascii_lower(s: str) -> str:
    """The text with ASCII letters in lower case and anything else as it is: one pass in every language (the
    runtime's ascii_lower in C++ and Java), the same on every panel."""
    return s.translate(_ASCII_LOWER)


def extern(fn):
    """A function each host provides; this body is what Python runs."""
    fn.__extern__ = True
    return fn


_random = random.Random()


@extern
def rnd(n: int) -> int:
    """A random number from 0 to n - 1. n is at least 1: a host may assert it (the Tab5's does, Java's nextInt throws)."""
    if n < 1:
        raise ValueError(f'rnd({n}): n is at least 1')
    return _random.randrange(n)
