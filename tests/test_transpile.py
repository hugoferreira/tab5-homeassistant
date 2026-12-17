"""The logic modules in Python, and transpiled to C++ and Java, play the same scenarios to the same numbers."""
import builtins
import dataclasses
import importlib
import math
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import tempfile

import pytest

import logic
from logic import subset, transpile, yoshi_logic

import scenario_logic

SEED = 12345


class Lcg:
    """The random numbers every language draws in the scenarios: the C library's classic LCG."""

    def __init__(self):
        self.state = SEED

    def __call__(self, n):
        assert n >= 1, f'rnd({n}): n is at least 1 (subset.rnd)'
        self.state = (self.state * 1103515245 + 12345) & 0x7FFFFFFF
        return self.state % n


SCENARIOS = ['festive', 'yoshi', 'sky', 'panel', 'strings', 'text', 'controls', 'gauges', 'tube', 'journeys', 'alerts', 'power',
             'forecast', 'comfort', 'celebrations', 'visitors']
MODULES = logic.modules()
EXTERN = [m for m in MODULES if hasattr(m, 'rnd')]  # the modules that draw random numbers from the host


def missing(what):
    """Skip without a backend's compiler; fail instead where it must run: CI, or TAB5_REQUIRE_BACKENDS set."""
    if os.environ.get('CI') or os.environ.get('TAB5_REQUIRE_BACKENDS'):
        pytest.fail(f'{what}: the C++ and Java comparisons are required here (CI or TAB5_REQUIRE_BACKENDS)')
    pytest.skip(what)


def fits(value, where):
    """An int as C++ and Java hold it: 32 bits. Python's would grow where theirs wrap."""
    assert transpile.INT_MIN <= value <= transpile.INT_MAX, f'{where}: {value} overflows a 32-bit int'


_FIELDS = {}  # a struct class's field names, looked up once
_SCALARS = (float, str, bool)


def ints_fit(value, depth=0):
    """check_ints' question, fast: does every int fit 32 bits? No paths are built, a struct's fields come from
    _FIELDS, and an array of floats, text or flags (an Array is of one type) is not walked."""
    t = type(value)
    if t is int:
        return transpile.INT_MIN <= value <= transpile.INT_MAX
    if t in _SCALARS or depth > 4:
        return True
    if isinstance(value, list):
        if not value or type(value[0]) in _SCALARS:
            return True
        for item in value:
            if not ints_fit(item, depth + 1):
                return False
        return True
    names = _FIELDS.get(t)
    if names is None:
        names = _FIELDS[t] = tuple(f.name for f in dataclasses.fields(t)) if dataclasses.is_dataclass(t) else ()
    for name in names:
        if not ints_fit(getattr(value, name), depth + 1):
            return False
    return True


def check_ints(value, where, depth=0):
    """Every int field of a struct, through its arrays and inner structs: the fast check, then, only when an int
    does not fit, the walk that names it."""
    if ints_fit(value, depth):
        return
    name_overflow(value, where, depth)


def name_overflow(value, where, depth=0):
    """The walk that names the int that does not fit."""
    if isinstance(value, bool) or depth > 4:
        return
    if isinstance(value, int):
        fits(value, where)
    elif isinstance(value, list):
        for k, item in enumerate(value):
            name_overflow(item, f'{where}[{k}]', depth + 1)
    elif dataclasses.is_dataclass(value):
        for field in dataclasses.fields(value):
            name_overflow(getattr(value, field.name), f'{where}.{field.name}', depth + 1)


def as_array(value):
    """A constant list as an Array, so that an index outside it raises as in Java."""
    return subset.Array(as_array(v) for v in value) if isinstance(value, list) else value


def checked_int(x):
    """int() as the subset allows it: a finite float whose whole part fits 32 bits (C++ leaves the rest undefined)."""
    assert not isinstance(x, float) or math.isfinite(x), f'int({x})'
    out = builtins.int(x)
    fits(out, f'int({x!r})')
    return out


def check_runtime(monkeypatch):
    """What the transpiler cannot see, checked in the Python run: each logic function's int result, the int fields of
    the structs it was handed once a call from the scenarios returns, int() of a float, and indices into constants."""
    depth = [0]

    def wrap(module, name, fn):
        def checked(*args):
            depth[0] += 1
            try:
                out = fn(*args)
            finally:
                depth[0] -= 1
            if isinstance(out, int) and not isinstance(out, bool):
                fits(out, f'{module.__name__}.{name}()')
            if depth[0] == 0:
                for k, arg in enumerate(args):
                    if dataclasses.is_dataclass(arg):
                        check_ints(arg, f'{module.__name__}.{name}() argument {k}')
            return out
        return checked

    for module in [*MODULES, scenario_logic]:
        parsed = transpile.Module(module)
        for name, (t, value) in parsed.constants.items():
            if isinstance(t, transpile.Arr):
                monkeypatch.setattr(module, name, as_array(value))
        monkeypatch.setattr(module, 'int', checked_int, raising=False)
        if module is not scenario_logic:
            for name in parsed.functions:
                monkeypatch.setattr(module, name, wrap(module, name, getattr(module, name)))


_TRACE = []  # the Python trace, once per process: it is deterministic, and three comparisons read it


def python_trace(monkeypatch):
    """The scenarios' trace in Python: (kind, value) per entry."""
    if _TRACE:
        return _TRACE[0]
    _TRACE.append(scenarios_trace(monkeypatch))
    return _TRACE[0]


def scenarios_trace(monkeypatch):
    check_runtime(monkeypatch)
    rnd = Lcg()  # one sequence, drawn by every module in call order
    for module in EXTERN:
        monkeypatch.setattr(module, 'rnd', rnd)
    trace = scenario_logic.Trace()
    for name in SCENARIOS:
        getattr(scenario_logic, name)(trace)
    assert trace.n < scenario_logic.TRACE and trace.texts < scenario_logic.TEXTS, 'the trace is full: make it longer'
    out = []
    for k in range(trace.n):
        kind = trace.kind[k]
        if kind == scenario_logic.INT:
            fits(trace.i[k], f'value {k}')
            out.append((kind, trace.i[k]))
        elif kind == scenario_logic.TEXT:
            out.append((kind, trace.s[trace.i[k]]))
        else:
            out.append((kind, trace.f[k]))
    return out


def read_trace(text):
    """A C++ or Java run's trace: one entry a line, `f <float>`, `i <int>` or `s <text>`."""
    out = []
    for line in text.split('\n')[:-1]:
        tag, value = line[0], line[2:]
        if tag == 'f':
            out.append((scenario_logic.FLOAT, float(value)))
        elif tag == 'i':
            out.append((scenario_logic.INT, int(value)))
        else:
            out.append((scenario_logic.TEXT, value))
    return out


CPP_MAIN = r"""
#include <cstdio>
#include <cstdint>
%(includes)s
static uint32_t state = %(seed)d;
static int next(int n) { state = (state * 1103515245u + 12345u) & 0x7FFFFFFFu; return static_cast<int>(state %% static_cast<uint32_t>(n)); }
%(externs)s
#include "scenario_logic.h"
static scenario_logic::Trace trace;
int main() {
%(scenarios)s
  for (int k = 0; k < trace.n; k++) {
    if (trace.kind[k] == scenario_logic::INT) std::printf("i %%d\n", trace.i[k]);
    else if (trace.kind[k] == scenario_logic::TEXT) std::printf("s %%s\n", trace.s[trace.i[k]].c_str());
    else std::printf("f %%.9g\n", static_cast<double>(trace.f[k]));  // enough digits for any float
  }
}
"""

JAVA_MAIN = r"""
final class Main {
    static long state = %(seed)d;
    public static void main(String[] args) throws Exception {
        java.util.function.IntUnaryOperator next = n -> { state = (state * 1103515245L + 12345L) & 0x7FFFFFFFL; return (int) (state %% n); };
%(externs)s
        ScenarioLogic.Trace trace = new ScenarioLogic.Trace();
%(scenarios)s
        StringBuilder out = new StringBuilder();
        for (int k = 0; k < trace.n; k++) {
            if (trace.kind[k] == ScenarioLogic.INT) out.append("i ").append(trace.i[k]);
            else if (trace.kind[k] == ScenarioLogic.TEXT) out.append("s ").append(trace.s[trace.i[k]]);
            else out.append("f ").append(trace.f[k]);  // the shortest text that reads back as the same float
            out.append('\n');
        }
        java.io.PrintStream utf8 = new java.io.PrintStream(new java.io.FileOutputStream(java.io.FileDescriptor.out), false, "UTF-8");
        utf8.print(out);
        utf8.flush();
    }
}
"""


def test_the_scenarios_exercise_the_machine(monkeypatch):
    """Every activity starts, every state is reached, the visitors come, and nothing runs off the scene."""
    rnd = Lcg()
    monkeypatch.setattr(yoshi_logic, 'rnd', rnd)
    seen_states, seen_acts, phases = set(), set(), set()
    original = yoshi_logic.step

    def watch(yy):
        original(yy)
        seen_states.add(yy.state)
        seen_acts.add(yy.activity)
        phases.add((yy.squirrel.phase, yy.bird.phase))
        assert -200 < yy.x < 1000 and 0 < yy.y < 520, (yy.x, yy.y)
    monkeypatch.setattr(yoshi_logic, 'step', watch)
    trace = scenario_logic.Trace()
    monkeypatch.setattr(scenario_logic.Y, 'step', watch)
    scenario_logic.yoshi(trace)
    states = set(range(yoshi_logic.STATES)) - {list(yoshi_logic._states).index('anniversary')}
    assert states <= seen_states, states - seen_states
    assert set(range(yoshi_logic.ACTIVITIES)) <= seen_acts | {-1}, set(range(yoshi_logic.ACTIVITIES)) - seen_acts
    assert any(s == yoshi_logic.C_GONE for s, _ in phases) and any(b == yoshi_logic.C_FLEEING for _, b in phases)


def float32_steps(a, b):
    """How many 32-bit floats lie between a and b."""
    ia, ib = (struct.unpack('<i', struct.pack('<f', x))[0] for x in (a, b))
    ia, ib = (x if x >= 0 else -2 ** 31 - x for x in (ia, ib))
    return abs(ia - ib)


def compare(expected, got, where):
    """Python's trace against a backend's. Python's floats are 64-bit, which drift from 32-bit sums over a long run:
    the trace's worst is 0.0032 at 1.0 and 0.0039 at 256 (Python against both backends)."""
    assert len(got) == len(expected), f'{where}: {len(got)} values, Python has {len(expected)}'
    for k, ((kind, a), (got_kind, b)) in enumerate(zip(expected, got)):
        assert kind == got_kind, f'{where}: value {k} is a {got_kind}, Python has a {kind}'
        if kind == scenario_logic.FLOAT:
            assert abs(a - b) <= 4e-3 + 2e-5 * abs(a), f'{where}: value {k} is {b}, Python has {a}'
        else:
            assert a == b, f'{where}: value {k} is {b!r}, Python has {a!r}'


def agree(cpp, java, where):
    """The two panels' traces, both 32-bit: the same floats but for the last bits of a math function (C++'s sinf and
    the others in float, Java's in double rounded to float; 12 steps at most in the trace)."""
    for k, ((kind, a), (_, b)) in enumerate(zip(cpp, java)):
        if kind == scenario_logic.FLOAT:
            assert float32_steps(a, b) <= 16 or abs(a - b) <= 1e-6, f'{where}: value {k} is {a} in C++, {b} in Java'
        else:
            assert a == b, f'{where}: value {k} is {a!r} in C++, {b!r} in Java'


RUNS = {}  # each backend's trace, once its test has run: the Java test compares the C++ ones with its own


_SOURCES = {}  # language -> its transpiled sources, written once per process (they do not change within a run)


def sources(language, write):
    """`write`'s files, written once into a folder of this process's, and then each test's copy of them."""
    if language not in _SOURCES:
        folder = Path(tempfile.mkdtemp(prefix=f'tab5-{language}-'))
        write(folder)
        _SOURCES[language] = folder
    return _SOURCES[language]


def copy_sources(language, write, where):
    for path in sources(language, write).iterdir():
        shutil.copy(path, where / path.name)


def write_cpp(where):
    """The logic's headers, the scenarios' and a main that prints the trace, as the firmware gets them."""
    (where / f'{transpile.RUNTIME_CPP}.h').write_text(transpile.runtime_cpp('test'))
    for module in MODULES:
        (where / f'{logic.short_name(module)}.h').write_text(transpile.cpp(module, 'test'))
    (where / 'scenario_logic.h').write_text(transpile.cpp(scenario_logic, 'test'))
    (where / 'main.cpp').write_text(CPP_MAIN % {
        'seed': SEED,
        'includes': '\n'.join(f'#include "{logic.short_name(m)}.h"' for m in MODULES),
        'externs': '\n'.join(f'inline int {logic.short_name(m)}::rnd(int n) {{ return next(n); }}' for m in EXTERN),
        'scenarios': '\n'.join(f'  scenario_logic::{s}(trace);' for s in SCENARIOS)})


# The host's compiler (clang on macOS), with its own contraction default: the headers' pragma turns it off. GCC, the
# firmware's compiler, where installed, told to fuse wherever it can: the pragma must win there too.
GCC = next((shutil.which(f'g++-{v}') for v in range(20, 10, -1) if shutil.which(f'g++-{v}')), None)
COMPILERS = [('c++', []), ('g++', ['-ffp-contract=fast'])]
# The other homes' runs (test_scenario_houses.py) are for the logic's branches that hang on a house: GCC, the
# firmware's compiler, and Java show those, and this home's run has already compared the compilers.
if os.environ.get('TAB5_FIRMWARE_COMPILER_ONLY') and GCC:
    COMPILERS = [('g++', ['-ffp-contract=fast'])]


@pytest.mark.parametrize('kind, flags', COMPILERS, ids=[c for c, _ in COMPILERS])
def test_cpp_matches_python(tmp_path, monkeypatch, kind, flags):
    if kind == 'g++':
        compiler = GCC
        if compiler is None:
            pytest.skip('no GCC installed (g++-NN): the firmware builds with one')
    else:
        compiler = shutil.which('c++') or shutil.which('clang++') or shutil.which('g++')
        if compiler is None:
            missing('no C++ compiler')
    copy_sources('cpp', write_cpp, tmp_path)
    # One compile gives both checks: the trace's binary, and its assembly (-save-temps) for the multiply-add check
    probe = write_probe(tmp_path)
    subprocess.run([compiler, '-std=c++17', '-O2', '-Wall', '-Werror', *FMA, *flags, '-save-temps=obj',
                    '-o', tmp_path / 'trace', probe], check=True, cwd=tmp_path)
    assert_unfused(next(tmp_path.glob('*.s')).read_text(), kind, flags)  # clang: probe.s; GCC: trace-probe.s
    got = read_trace(subprocess.check_output([tmp_path / 'trace'], text=True, encoding='utf-8'))
    compare(python_trace(monkeypatch), got, f'C++ ({kind})')
    RUNS[kind] = got


FUSED = re.compile(r'\b(v?f[n]?m(add|sub)[a-z0-9.]*|fmla|fmls|vfmadd\w*|vfnmadd\w*|vfmsub\w*|vfnmsub\w*)\b')


FMA = ['-mfma'] if platform.machine().lower() in ('x86_64', 'amd64') else []  # baseline x86-64 has no FMA


def write_probe(where):
    """The logic and one expression outside it that a compiler fuses: what the multiply-add check reads."""
    probe = where / 'probe.cpp'
    probe.write_text('#include "main.cpp"\nfloat fused(float a, float b, float c) { return a * b + c; }\n')
    return probe


def assert_unfused(asm, kind, flags):
    """The headers' pragma, not a command-line flag, keeps a * b + c in two roundings: no fused instruction in the
    logic's code, where the same expression outside the logic (the probe's `fused`) is fused."""
    functions, name = {}, None
    for line in asm.splitlines():
        label = re.match(r'^([A-Za-z_.$][\w.$]*):', line)
        if label and not label.group(1).startswith(('L', '.L', 'l_', 'ltmp')):
            name = label.group(1)
        elif name and FUSED.search(line.split(';')[0].split('#')[0]):
            functions.setdefault(name, []).append(line.strip())
    assert any('fused' in f for f in functions), f'{kind} {flags}: the probe was not fused, so this test sees nothing'
    assert [f for f in functions if 'fused' not in f] == [], functions


def test_the_logic_never_fuses_multiply_add_where_pragmas_are_honoured(tmp_path):
    """Clang told to fuse wherever it can except where a pragma says not to (fast-honor-pragmas, Clang's alone, so
    asked for by name: on Linux c++ is GCC, which refuses it). The other compilers' check runs with their trace
    (test_cpp_matches_python), from the same compile."""
    compiler = shutil.which('clang++')
    if compiler is None:
        pytest.skip('no clang++')
    copy_sources('cpp', write_cpp, tmp_path)
    flags = ['-ffp-contract=fast-honor-pragmas']
    asm = subprocess.run([compiler, '-std=c++17', '-O2', *FMA, *flags, '-S', '-o', '-', write_probe(tmp_path)],
                         check=True, capture_output=True, text=True).stdout
    assert_unfused(asm, 'clang++', flags)


def test_java_matches_python(tmp_path, monkeypatch):
    if shutil.which('javac') is None:
        missing('no JDK')
    copy_sources('java', lambda folder: (transpile.main([str(folder)]), (folder / 'ScenarioLogic.java').write_text(
        transpile.java(scenario_logic, 'test', None))), tmp_path)
    (tmp_path / 'Main.java').write_text(JAVA_MAIN % {
        'seed': SEED,
        'externs': '\n'.join(f'        {logic.class_name(m)}.rnd = next;' for m in EXTERN),
        'scenarios': '\n'.join(f'        ScenarioLogic.{s}(trace);' for s in SCENARIOS)})
    # As the M8 builds it: Java 11
    subprocess.run(['javac', '--release', '11', '-encoding', 'UTF-8', '-d', tmp_path, *tmp_path.glob('*.java')],
                   check=True)
    got = read_trace(subprocess.check_output(['java', '-cp', tmp_path, 'Main'], text=True, encoding='utf-8'))
    compare(python_trace(monkeypatch), got, 'Java')
    for kind, cpp in RUNS.items():
        agree(cpp, got, f'C++ ({kind}) and Java')


STRUCT = '@struct\nclass S:\n    n: int = 0\n    v: Array[int, 2] = array(2, int)\n\n\n'
BUMP = 'def bump(s: S) -> int:\n    s.n += 1\n    return s.n\n\n\n'
DRAWS = '@extern\ndef rnd(n: int) -> int:\n    return 0\n\n\n'
REFUSED = [
    ('def f(s: str) -> str:\n    for c in s:\n        s = s + c\n    return s\n', 'assigns it'),
    ('def f(x: int) -> int:\n    for c in x:\n        pass\n    return x\n', 'a str'),
    ('def f(s: str) -> str:\n    return ascii_lower(s, s)\n', 'ascii_lower\\(\\) takes one str'),
    ('def f(x: int) -> int:\n    return [x][0]\n', 'List'),
    ('def f(x: int) -> int:\n    return max(x, 1, 2)\n', 'max\\(\\) takes 2 arguments'),
    ('def f(x: bool) -> float:\n    return float(x)\n', 'float\\(\\) of a bool'),
    ('def f(x: bool) -> bool:\n    return -x\n', 'negating a bool'),
    ('def f(x: int) -> int:\n    x <<= 1\n    return x\n', 'augmented operator'),
    ('def f(x: int) -> int:\n    return x << 1\n', 'operator LShift'),
    ('def f(n: int) -> int:\n    for i in range(n):\n        i = 0\n    return n\n', 'loop variable i'),
    ('A: Array[int, 3] = [1, 2]\n', 'constant A: 2 values for an array of 3'),
    ('B: bool = 1\n', 'constant B: .* is not a bool'),
    ('def f(x: int) -> int:\n    return x.find(1)\n', 'find on a int'),
    ("def f(x: str) -> int:\n    return x.find('a', 1.5)\n", 'find on a str'),
    ('def f(new: int) -> int:\n    return new\n', 'new is a C\\+\\+ or Java keyword'),
    ('@struct\nclass S:\n    catch: bool = False\n', 'catch is a C\\+\\+ or Java keyword'),
    ('def f(n: int) -> int:\n    for double in range(n):\n        n += 1\n    return n\n', 'double is a C\\+\\+ or Java keyword'),
    ('def f(x: float) -> float:\n    return math.atan2(x)\n', 'math.atan2\\(\\) takes 2'),
    ('def f(x: int) -> bool:\n    return 0 < x < 3\n', 'chained comparisons'),
    ('def g(x: int) -> int:\n    return x\n\n\ndef f(x: int) -> int:\n    return g(x=x)\n', 'keyword arguments'),
    (STRUCT + 'def f(s: S, t: S) -> None:\n    s = t\n', 'assigning a whole struct'),
    (STRUCT + 'def f(s: S) -> int:\n    a: Array[int, 2] = s.v\n    return a[0]\n', 'local arrays'),
    ('def f(a: str, b: str) -> bool:\n    return a < b\n', 'strings compare for equality only'),
    ("def f() -> str:\n    return 'a\\tb'\n", ':4: strings are printable text'),
    ('def f(x: int) -> int:\n    while x > 0:\n        x -= 1\n    else:\n        x = 1\n    return x\n', 'while ... else'),
    ('def f(x: float) -> float:\n    return x // 2\n', '// and % on ints only'),
    # C++ leaves the order of operands and arguments open: two calls that draw or change state are refused
    (DRAWS + 'def f() -> int:\n    return rnd(10) * 100 + rnd(10)\n', 'two calls that change state or draw'),
    (STRUCT + 'def bump(s: S) -> int:\n    s.n += 1\n    return s.n\n\n\ndef f(s: S) -> int:\n    return max(bump(s), bump(s))\n',
     'two calls that change state or draw'),
    (STRUCT + 'def bump(s: S) -> int:\n    s.n += 1\n    return s.n\n\n\ndef f(s: S) -> None:\n    s.v[bump(s)] = bump(s)\n',
     'on both sides'),
    # A call's change read beside it, or by the target it assigns: C++17, Java and Python order them apart
    (STRUCT + BUMP + 'def f(s: S) -> None:\n    s.n += bump(s)\n', 'changes what the target reads'),
    (STRUCT + BUMP + 'def f(s: S) -> None:\n    s.v[s.n] = bump(s)\n', 'changes what the target reads'),
    (STRUCT + BUMP + 'def f(s: S) -> int:\n    return bump(s) + s.n\n', 'reads what a call beside it changes'),
    (STRUCT + BUMP + 'def f(s: S) -> bool:\n    return s.v[0] == bump(s)\n', 'reads what a call beside it changes'),
    (STRUCT + '@struct\nclass T:\n    s: S = make(S)\n\n\n' + BUMP +
     'def f(t: T) -> int:\n    inner: S = t.s\n    return bump(t.s) + inner.n\n', 'reads what a call beside it changes'),
    # A float equal to an int depends on the float's precision
    ('def f(x: float) -> bool:\n    return x == 1\n', 'a float equal to an int'),
    ('def f(x: float, n: int) -> bool:\n    return n != x\n', 'a float equal to an int'),
    # An Array field's default makes what it holds, at its length
    ('@struct\nclass S:\n    v: Array[int, 2] = array(2)\n', ':5: field v: array\\(2\\) makes float, the annotation holds int'),
    ('@struct\nclass S:\n    v: Array[str, 2] = array(2, int)\n', 'makes int, the annotation holds str'),
    ('@struct\nclass S:\n    v: Array[int, 2] = array(3, int)\n', 'array\\(3\\) is not the length of v'),
    # Names C++ or Java reserve, or the generated code uses
    ('def f(xor: int) -> int:\n    return xor\n', 'xor is a C\\+\\+ or Java keyword'),
    ('def f(x: int) -> int:\n    nullptr: int = x\n    return nullptr\n', 'nullptr is a C\\+\\+ or Java keyword'),
    ('def static_cast(x: int) -> int:\n    return x\n', 'static_cast is a C\\+\\+ or Java keyword'),
    ('strictfp: int = 1\n', 'strictfp is a C\\+\\+ or Java keyword'),
    ('@struct\nclass typeid:\n    n: int = 0\n', ':4: typeid is a C\\+\\+ or Java keyword'),
    ('@struct\nclass S:\n    null: int = 0\n', 'null is a C\\+\\+ or Java keyword'),
    ('def f(Math: int) -> int:\n    return Math\n', 'Math is a name the generated'),
    ('def f(x: int) -> int:\n    String: int = x\n    return String\n', 'String is a name the generated'),
    ('def str_len(x: int) -> int:\n    return x\n', 'str_len is a name the generated'),
    ('def f(x: int) -> int:\n    floordiv: int = x\n    return floordiv\n', 'floordiv is a name the generated'),
    ('@struct\nclass LogicRuntime:\n    n: int = 0\n', 'LogicRuntime is a name the generated'),
    ('def f(n: int) -> int:\n    i_end: int = 0\n    for i in range(n + 1):\n        i_end += i\n    return i_end\n',
     ':5: i_end is the name the generated loop'),
    # Constants do not change, and a str parameter is a view in C++
    ('K: int = 4\n\n\ndef f() -> None:\n    K = 5\n', ':7: K = 5: assigning K, which is not a local'),
    ('K: Array[int, 2] = [1, 2]\n\n\ndef f() -> None:\n    K[0] = 4\n', 'assigning K, which is not a local'),
    ('K: int = 4\n\n\ndef f() -> None:\n    K += 1\n', 'assigning K, which is not a local'),
    ("def f(x: str) -> str:\n    x = x + 'a'\n    return x\n", 'assigning the str parameter x'),
    # A local declared again would be a second variable in C++
    ('def f(x: int) -> int:\n    y: int = x\n    if x > 0:\n        y: int = 2\n    return y\n', 'y is declared already'),
    ('def f(x: int) -> int:\n    for x in range(3):\n        pass\n    return x\n', 'x is declared already'),
    # 32-bit ints
    ('def f() -> int:\n    return 3000000000\n', '3000000000 does not fit a 32-bit int'),
    ('BIG: int = 2 ** 31\n', ':3: constant BIG: 2147483648 does not fit a 32-bit int'),
    # C++ copies a struct it returns, where Python and Java share it
    (STRUCT + 'def f() -> S:\n    return S()\n', 'f returns a struct'),
    # Errors name the line
    ('X = 1\n', ':3: X = 1: annotate a constant'),
    ('def f(x: int) -> int:\n    if x > 0:\n        return 1\n', ':3: f can end without returning a int'),
    ('def f() -> int:\n    a: Array[int, NOPE] = [1]\n    return a[0]\n', ':4: dimension NOPE: NameError'),
    ("@struct\nclass S:\n    n: int = 'x'\n", ":5: default 'x': constant 'x' is not an int"),
    (STRUCT + 'def f(s: S) -> None:\n    s.n: int = 1\n', 'annotating s.n: annotate a plain name'),
    ('@extern\ndef pick(n: int) -> float:\n    return 0.0\n', 'extern pick: an extern is int -> int'),
    ('from logic import text_logic as text\n\n\ndef f(text: str) -> int:\n    return len(text)\n',
     'text hides the module imported as text'),
]


@pytest.mark.parametrize('body, message', REFUSED)
def test_the_subset_refuses_what_it_cannot_translate(tmp_path, monkeypatch, body, message):
    source = 'from logic.subset import Array, array, extern, make, struct\n\n' + body
    name = f'bad_{abs(hash(body))}_logic'
    (tmp_path / f'{name}.py').write_text(source)
    monkeypatch.syspath_prepend(str(tmp_path))
    with pytest.raises(transpile.SubsetError, match=message) as error:
        m = importlib.import_module(name)
        transpile.cpp(m, 'test')
        transpile.java(m, 'test', None)
    assert f'{name}.py' in str(error.value), 'the error names the file'


def test_and_or_and_conditionals_fix_the_order(tmp_path, monkeypatch):
    """Calls that draw, apart in `and`, `or` and a conditional expression: C++ evaluates those parts in order."""
    body = DRAWS + 'def f() -> int:\n    return rnd(2) if rnd(3) == 0 and rnd(4) == 1 else rnd(5)\n'
    (tmp_path / 'ordered_logic.py').write_text('from logic.subset import extern\n\n' + body)
    monkeypatch.syspath_prepend(str(tmp_path))
    m = importlib.import_module('ordered_logic')
    assert 'rnd(5)' in transpile.cpp(m, 'test') and 'rnd.applyAsInt(5)' in transpile.java(m, 'test', None)


def test_structs_of_the_same_name_are_each_modules_own(tmp_path, monkeypatch):
    """Two modules' Card are two types: a field is looked up in the module that declares the struct."""
    head = 'from logic.subset import Array, array, make, struct\n\n\n'
    (tmp_path / 'first_logic.py').write_text(head + '@struct\nclass Card:\n    a: int = 0\n')
    (tmp_path / 'second_logic.py').write_text(head + '@struct\nclass Card:\n    b: str = \'\'\n\n\n'
                                              '@struct\nclass Deck:\n    cards: Array[Card, 2] = array(2, Card)\n')
    (tmp_path / 'both_logic.py').write_text(
        'import first_logic as first\nimport second_logic as second\n\n\n'
        'def f(one: first.Card, deck: second.Deck) -> str:\n    return deck.cards[one.a].b\n\n\n'
        'def g(one: first.Card, two: second.Card) -> int:\n    return one.b\n')
    monkeypatch.syspath_prepend(str(tmp_path))
    both = importlib.import_module('both_logic')
    with pytest.raises(transpile.SubsetError, match=':10: no field b on Card'):
        transpile.cpp(both, 'test')
    (tmp_path / 'both_logic.py').write_text((tmp_path / 'both_logic.py').read_text().split('\n\n\ndef g')[0] + '\n')
    both = importlib.reload(both)
    assert 'second_logic::Deck' in transpile.cpp(both, 'test')
    assert 'SecondLogic.Deck' in transpile.java(both, 'test', None)
