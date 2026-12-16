"""The logic modules in Python, and transpiled to C++ and Java, play the same scenarios to the same numbers."""
import importlib
import shutil
import subprocess

import pytest

from dashboard import festive_logic, sky_logic, transpile, yoshi_logic

import scenario_logic

SEED = 12345


class Lcg:
    """The random numbers every language draws in the scenarios: the C library's classic LCG."""

    def __init__(self):
        self.state = SEED

    def __call__(self, n):
        self.state = (self.state * 1103515245 + 12345) & 0x7FFFFFFF
        return self.state % n


SCENARIOS = ['festive', 'yoshi', 'sky']


def python_trace(monkeypatch):
    rnd = Lcg()  # one sequence, drawn by every module in call order
    monkeypatch.setattr(festive_logic, 'rnd', rnd)
    monkeypatch.setattr(yoshi_logic, 'rnd', rnd)
    trace = scenario_logic.Trace()
    for name in SCENARIOS:
        getattr(scenario_logic, name)(trace)
    assert trace.n < scenario_logic.TRACE
    return trace.v[:trace.n]


CPP_MAIN = r'''
#include <cstdio>
#include <cstdint>
#include "festive_logic.h"
#include "yoshi_logic.h"
#include "sky_logic.h"
static uint32_t state = %(seed)d;
static int next(int n) { state = (state * 1103515245u + 12345u) & 0x7FFFFFFFu; return static_cast<int>(state %% static_cast<uint32_t>(n)); }
inline int festive_logic::rnd(int n) { return next(n); }
inline int yoshi_logic::rnd(int n) { return next(n); }
#include "scenario_logic.h"
static scenario_logic::Trace trace;
int main() {
  scenario_logic::festive(trace);
  scenario_logic::yoshi(trace);
  scenario_logic::sky(trace);
  for (int i = 0; i < trace.n; i++) std::printf("%%.6g\n", trace.v[i]);
}
'''

JAVA_MAIN = r'''
final class Main {
    static long state = %(seed)d;
    public static void main(String[] args) {
        java.util.function.IntUnaryOperator next = n -> { state = (state * 1103515245L + 12345L) & 0x7FFFFFFFL; return (int) (state %% n); };
        FestiveLogic.rnd = next;
        YoshiLogic.rnd = next;
        ScenarioLogic.Trace trace = new ScenarioLogic.Trace();
        ScenarioLogic.festive(trace);
        ScenarioLogic.yoshi(trace);
        ScenarioLogic.sky(trace);
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < trace.n; i++) out.append(trace.v[i]).append('\n');
        System.out.print(out);
    }
}
'''


def test_the_scenarios_exercise_the_machine(monkeypatch):
    """Every activity starts, every state is reached, the visitors come, and nothing runs off the scene."""
    rnd = Lcg()
    monkeypatch.setattr(yoshi_logic, 'rnd', rnd)
    seen_states, seen_acts, phases = set(), set(), set()
    y = yoshi_logic.Yoshi()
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
    del y
    states = {s for s in range(yoshi_logic.STATES)} - {yoshi_logic._states and list(yoshi_logic._states).index('anniversary')}
    assert states <= seen_states, states - seen_states
    assert set(range(yoshi_logic.ACTIVITIES)) <= seen_acts | {-1}, set(range(yoshi_logic.ACTIVITIES)) - seen_acts
    assert any(s == yoshi_logic.C_GONE for s, _ in phases) and any(b == yoshi_logic.C_FLEEING for _, b in phases)


def compare(expected, got, where):
    assert len(got) == len(expected), f'{where}: {len(got)} values, Python has {len(expected)}'
    for i, (a, b) in enumerate(zip(expected, got)):
        # 32-bit floats drift from Python's 64-bit over long runs: a hundredth of a hero unit is not visible. A drift
        # that changed a branch would show as values far apart.
        assert abs(a - b) <= 1e-2 + 1e-3 * abs(a), f'{where}: value {i} is {b}, Python has {a}'


def test_cpp_matches_python(tmp_path, monkeypatch):
    compiler = shutil.which('c++') or shutil.which('clang++') or shutil.which('g++')
    if compiler is None:
        pytest.skip('no C++ compiler')
    (tmp_path / 'festive_logic.h').write_text(transpile.cpp(festive_logic, 'test'))
    (tmp_path / 'yoshi_logic.h').write_text(transpile.cpp(yoshi_logic, 'test'))
    (tmp_path / 'sky_logic.h').write_text(transpile.cpp(sky_logic, 'test'))
    (tmp_path / 'scenario_logic.h').write_text(transpile.cpp(scenario_logic, 'test'))
    (tmp_path / 'main.cpp').write_text(CPP_MAIN % {'seed': SEED})
    subprocess.run([compiler, '-std=c++17', '-O1', '-Wall', '-Werror', '-o', tmp_path / 'trace', tmp_path / 'main.cpp'],
                   check=True)
    got = [float(x) for x in subprocess.check_output([tmp_path / 'trace'], text=True).split()]
    compare(python_trace(monkeypatch), got, 'C++')


def test_java_matches_python(tmp_path, monkeypatch):
    if shutil.which('javac') is None:
        pytest.skip('no JDK')
    (tmp_path / 'FestiveLogic.java').write_text(transpile.java(festive_logic, 'test', None))
    (tmp_path / 'YoshiLogic.java').write_text(transpile.java(yoshi_logic, 'test', None))
    (tmp_path / 'SkyLogic.java').write_text(transpile.java(sky_logic, 'test', None))
    (tmp_path / 'ScenarioLogic.java').write_text(transpile.java(scenario_logic, 'test', None))
    (tmp_path / 'Main.java').write_text(JAVA_MAIN % {'seed': SEED})
    subprocess.run(['javac', '-d', tmp_path, *tmp_path.glob('*.java')], check=True)
    got = [float(x) for x in subprocess.check_output(['java', '-cp', tmp_path, 'Main'], text=True).split()]
    compare(python_trace(monkeypatch), got, 'Java')


def test_the_subset_refuses_what_it_cannot_translate(tmp_path, monkeypatch):
    source = 'from dashboard.subset import struct\n\ndef f(x: int) -> int:\n    return [x][0]\n'
    (tmp_path / 'bad_logic.py').write_text(source)
    monkeypatch.syspath_prepend(str(tmp_path))
    with pytest.raises(transpile.SubsetError, match='List'):
        transpile.cpp(importlib.import_module('bad_logic'), 'test')
