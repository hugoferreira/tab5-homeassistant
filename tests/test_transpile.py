"""The logic modules in Python, and transpiled to C++ and Java, play the same scenarios to the same numbers."""
import importlib
import shutil
import subprocess

import pytest

from dashboard import festive_logic, transpile

import scenario_logic

SEED = 12345


class Lcg:
    """The random numbers every language draws in the scenarios: the C library's classic LCG."""

    def __init__(self):
        self.state = SEED

    def __call__(self, n):
        self.state = (self.state * 1103515245 + 12345) & 0x7FFFFFFF
        return self.state % n


def python_trace(monkeypatch):
    rnd = Lcg()
    monkeypatch.setattr(festive_logic, 'rnd', rnd)
    trace = scenario_logic.Trace()
    scenario_logic.festive(trace)
    return trace.v[:trace.n]


CPP_MAIN = r'''
#include <cstdio>
#include <cstdint>
#include "festive_logic.h"
static uint32_t state = %(seed)d;
inline int festive_logic::rnd(int n) { state = (state * 1103515245u + 12345u) & 0x7FFFFFFFu; return static_cast<int>(state %% static_cast<uint32_t>(n)); }
#include "scenario_logic.h"
static scenario_logic::Trace trace;
int main() {
  scenario_logic::festive(trace);
  for (int i = 0; i < trace.n; i++) std::printf("%%.6g\n", trace.v[i]);
}
'''

JAVA_MAIN = r'''
final class Main {
    static long state = %(seed)d;
    public static void main(String[] args) {
        FestiveLogic.rnd = n -> { state = (state * 1103515245L + 12345L) & 0x7FFFFFFFL; return (int) (state %% n); };
        ScenarioLogic.Trace trace = new ScenarioLogic.Trace();
        ScenarioLogic.festive(trace);
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < trace.n; i++) out.append(trace.v[i]).append('\n');
        System.out.print(out);
    }
}
'''


def compare(expected, got, where):
    assert len(got) == len(expected), f'{where}: {len(got)} values, Python has {len(expected)}'
    for i, (a, b) in enumerate(zip(expected, got)):
        assert abs(a - b) <= 1e-3 + 1e-4 * abs(a), f'{where}: value {i} is {b}, Python has {a}'


def test_cpp_matches_python(tmp_path, monkeypatch):
    compiler = shutil.which('c++') or shutil.which('clang++') or shutil.which('g++')
    if compiler is None:
        pytest.skip('no C++ compiler')
    (tmp_path / 'festive_logic.h').write_text(transpile.cpp(festive_logic, 'test'))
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
