"""Turns a logic module written in the subset (subset.py) into C++ for the firmware and Java for the Android panel.

The module is imported, so its constants come out as their values; its functions and structs are read from the
source with `ast` and type-checked on the way. Anything outside the subset is an error naming the line.

    cpp(module, notice)                 -> a header: namespace <module name> { ... }
    java(module, notice, package, cls)  -> a source file: final class <cls> { ... }

Names stay as written, so a function reads the same in Python, C++ and Java. @extern functions are declared, not
defined: in C++ the host defines `int <namespace>::rnd(int n)`; in Java it sets the static IntUnaryOperator `rnd`.
"""
import ast
import inspect
from pathlib import Path

from . import class_name, modules, short_name

INT, FLOAT, BOOL, VOID, STR = 'int', 'float', 'bool', 'void', 'str'
NUMERIC = (INT, FLOAT)
MATH = {'sin': 1, 'cos': 1, 'sqrt': 1, 'floor': 1, 'hypot': 2, 'atan2': 2}  # name: arguments
INT_MIN, INT_MAX = -2 ** 31, 2 ** 31 - 1  # an int is 32 bits in C++ and Java


# Words C++ or Java reserve, which Python allows as names.
KEYWORDS = set('''alignas alignof and_eq asm auto bitand bitor bool boolean byte case catch char char8_t char16_t
    char32_t class compl concept const const_cast consteval constexpr constinit co_await co_return co_yield decltype
    default delete do double dynamic_cast enum explicit export extends extern false final float friend goto implements
    inline instanceof int interface long mutable namespace native new noexcept not_eq null nullptr operator or_eq
    package private protected public register reinterpret_cast requires short signed sizeof static static_assert
    static_cast strictfp struct super switch synchronized template this thread_local throw throws transient true try
    typedef typeid typename union unsigned virtual void volatile xor xor_eq'''.split())
# Names the generated code itself uses, which a name of the module's would hide or clash with.
RUNTIME_CPP, RUNTIME_JAVA = 'logic_runtime', 'LogicRuntime'
GENERATED = {'std', 'Math', 'String', 'Integer', 'Float', 'Object', 'System', 'java', RUNTIME_CPP, RUNTIME_JAVA,
             'floordiv', 'floormod', 'starts_with', 'str_len', 'str_find', 'str_slice', 'IntUnaryOperator'}


class SubsetError(ValueError):
    pass


class StructT(str):
    """A struct type: its name, as the code spells it, and the module that declares it. Two modules' structs of the
    same name are different types."""

    def __new__(cls, name, owner):
        out = super().__new__(cls, name)
        out.owner = owner
        return out

    def __eq__(self, other):
        return isinstance(other, StructT) and str(self) == str(other) and self.owner == other.owner

    def __ne__(self, other):
        return not self == other

    def __hash__(self):
        return hash((str(self), self.owner))


class Arr:
    """An array type: element type and dimensions."""

    def __init__(self, elem, dims):
        self.elem, self.dims = elem, tuple(dims)

    def inner(self):
        return self.elem if len(self.dims) == 1 else Arr(self.elem, self.dims[1:])

    def __eq__(self, other):
        return isinstance(other, Arr) and (self.elem, self.dims) == (other.elem, other.dims)

    def __hash__(self):
        return hash((self.elem, self.dims))


class Module:
    """A logic module: its constants, structs, functions and externs, and the modules it calls into."""

    def __init__(self, module):
        self.py = module
        self.name = short_name(module)
        self.tree = ast.parse(inspect.getsource(module))
        self.imports = {}   # alias -> Module, for cross-module calls
        self.constants = {}  # name -> (type, value)
        self.lines = {}      # constant name -> its statement, for errors
        self.structs = {}    # name -> [(field, type, default ast)]
        self.functions = {}  # name -> ast.FunctionDef
        self.externs = {}    # name -> ast.FunctionDef
        self._read()

    def fail(self, node, why):
        raise SubsetError(f'{self.py.__file__}:{getattr(node, "lineno", "?")}: {why}')

    def declared(self, node, name):
        """A name the module declares: one C++ or Java reserves cannot be translated as it is."""
        if name in KEYWORDS:
            self.fail(node, f'{name} is a C++ or Java keyword: rename it')
        if name in GENERATED:
            self.fail(node, f'{name} is a name the generated C++ or Java uses: rename it')
        return name

    def target(self, node):
        """The name an annotation declares: `x: int = 0`, not `a.x: int = 0`."""
        if not isinstance(node.target, ast.Name):
            self.fail(node, f'annotating {ast.unparse(node.target)}: annotate a plain name')
        return self.declared(node, node.target.id)

    def evaluate(self, node, what):
        """A Python expression the module works out when it is imported: an array's dimension, a field's default."""
        try:
            return eval(compile(ast.Expression(node), f'<{what}>', 'eval'), vars(self.py))
        except Exception as error:  # any failure is the module's, reported at its line
            self.fail(node, f'{what} {ast.unparse(node)}: {type(error).__name__}: {error}')

    def type_of(self, ann):
        """An annotation: int, float, bool, None, a struct, or Array[elem, dim, ...]."""
        if isinstance(ann, ast.Constant) and ann.value is None:
            return VOID
        if isinstance(ann, ast.Name):
            if ann.id in (INT, FLOAT, BOOL, STR):
                return ann.id
            if ann.id in self.structs or self._struct_node(ann.id):
                return StructT(ann.id, self.name)
        if isinstance(ann, ast.Attribute) and isinstance(ann.value, ast.Name) and ann.value.id in self.imports \
                and ann.attr in self.imports[ann.value.id].structs:
            return StructT(ann.attr, self.imports[ann.value.id].name)
        if isinstance(ann, ast.Subscript) and isinstance(ann.value, ast.Name) and ann.value.id == 'Array':
            parts = ann.slice.elts if isinstance(ann.slice, ast.Tuple) else [ann.slice]
            elem = self.type_of(parts[0])
            dims = [self.evaluate(d, 'dimension') for d in parts[1:]]
            if not dims or not all(isinstance(d, int) and 0 < d <= INT_MAX for d in dims):
                self.fail(ann, 'an Array needs positive whole dimensions')
            return Arr(elem, dims)
        self.fail(ann, f'not a subset type: {ast.unparse(ann)}')

    def _struct_node(self, name):
        return any(isinstance(n, ast.ClassDef) and n.name == name for n in self.tree.body)

    def is_struct(self, t):
        return isinstance(t, StructT)

    def _read(self):
        for node in self.tree.body:
            if isinstance(node, ast.ImportFrom) and node.module and node.level:
                continue  # `from .subset import ...`, `from . import festive`: Python only, or modules imported whole
            if isinstance(node, ast.Import) or isinstance(node, ast.ImportFrom):
                continue
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
                continue  # the docstring
            if isinstance(node, ast.ClassDef):
                if not any(isinstance(d, ast.Name) and d.id == 'struct' for d in node.decorator_list):
                    self.fail(node, f'class {node.name} must be a @struct')
                self.declared(node, node.name)
                fields = []
                for item in node.body:
                    if isinstance(item, ast.Expr) and isinstance(item.value, ast.Constant):
                        continue
                    if not isinstance(item, ast.AnnAssign) or item.value is None:
                        self.fail(item, f'struct {node.name}: fields are `name: type = default`')
                    fields.append((self.target(item), item.annotation, item.value))
                self.structs[node.name] = fields
            elif isinstance(node, (ast.Assign, ast.AnnAssign)) and all(
                    isinstance(t, ast.Name) and t.id.startswith('_')
                    for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
                    for t in (target.elts if isinstance(target, ast.Tuple) else [target])):
                continue  # Python only: works a constant out
            elif isinstance(node, ast.AnnAssign):
                name = self.target(node)
                if node.value is None:
                    self.fail(node, f'constant {name}: give it a value')
                self.constants[name] = (node.annotation, getattr(self.py, name))
                self.lines[name] = node
            elif isinstance(node, ast.Assign):
                self.fail(node, f'{ast.unparse(node)}: annotate a constant (`NAME: int = ...`), or start a '
                                'Python-only name with _')
            elif isinstance(node, ast.FunctionDef) and node.name.startswith('_'):
                continue  # Python only: works the constants out
            elif isinstance(node, ast.Assert):
                continue  # Python only: checks the tables when the module is imported
            elif isinstance(node, ast.FunctionDef):
                self.declared(node, node.name)
                for p in node.args.args:
                    self.declared(node, p.arg)
                if any(isinstance(d, ast.Name) and d.id == 'extern' for d in node.decorator_list):
                    self.externs[node.name] = node
                else:
                    self.functions[node.name] = node
            else:
                self.fail(node, f'not in the subset at module level: {type(node).__name__}')
        # Resolve types now that every struct name, and every module imported, is known.
        for name, value in vars(self.py).items():  # imported externs (`from .subset import rnd`) and logic modules
            if getattr(value, '__extern__', False) and name not in self.externs:
                self.externs[name] = ast.parse(inspect.getsource(value)).body[0]
            if inspect.ismodule(value) and _is_logic(value):
                self.imports[name] = Module(value)
        self.structs = {n: [(f, self.type_of(a), d) for f, a, d in fields] for n, fields in self.structs.items()}
        for fields in self.structs.values():
            for f, t, d in fields:
                if isinstance(t, Arr):
                    self.array_default(f, t, d)
        self.constants = {n: (self.type_of(a), v) for n, (a, v) in self.constants.items()}
        for fn in self.externs.values():  # Java hands the host an IntUnaryOperator to set
            if [self.type_of(p.annotation) for p in fn.args.args] != [INT] or self.type_of(fn.returns) != INT:
                self.fail(fn, f'extern {fn.name}: an extern is int -> int')


    def array_default(self, name, t, node):
        """An Array field's default is `array(N)` (floats) or `array(N, make)`, with N its length and make its element
        type: Python fills it with what make gives, where C++ and Java zero the element type the annotation names."""
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'array'
                and len(node.args) in (1, 2) and not node.keywords):
            self.fail(node, f'field {name}: an Array field defaults to array(N) or array(N, make)')
        if len(t.dims) != 1:
            self.fail(node, f'field {name}: an Array field has one dimension')
        if self.evaluate(node.args[0], 'length') != t.dims[0]:
            self.fail(node, f'field {name}: array({ast.unparse(node.args[0])}) is not the length of {name}')
        made = node.args[1] if len(node.args) == 2 else ast.Name(id=FLOAT)
        made = self.type_of(made) if isinstance(made, (ast.Name, ast.Attribute)) else None
        if made != t.elem:
            self.fail(node, f'field {name}: {ast.unparse(node)} makes {made or "?"}, the annotation holds {t.elem}'
                            f' (array(N, {t.elem}))')


def _root(node):
    """The name an attribute or index path starts from: `f` for f.bursts[i].age."""
    while isinstance(node, (ast.Attribute, ast.Subscript)):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


def _callee(owner, call):
    """(module, ast.FunctionDef) of a call to one of the subset's functions; the FunctionDef is None for anything else."""
    f = call.func
    if isinstance(f, ast.Name) and f.id in owner.functions:
        return owner, owner.functions[f.id]
    if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in owner.imports:
        other = owner.imports[f.value.id]
        return other, other.functions.get(f.attr)
    return owner, None


def mutated(owner, fn, seen=None):
    """The parameters `fn` changes: assigned through, directly or by an alias, or handed to a callee that does."""
    seen = seen if seen is not None else set()
    key = (owner.name, fn.name)
    if key in seen:
        return set()
    seen.add(key)
    params = {p.arg for p in fn.args.args}
    alias = {p: p for p in params}
    out = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            r = _root(node.value)
            if r in alias:
                alias[node.target.id] = alias[r]
    for node in ast.walk(fn):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AugAssign) else []
        for t in targets:
            if isinstance(t, (ast.Attribute, ast.Subscript)) and alias.get(_root(t)) in params:
                out.add(alias[_root(t)])
        if isinstance(node, ast.Call):
            callee_owner, callee = _callee(owner, node)
            if callee is not None:
                changed = mutated(callee_owner, callee, seen)
                for p, arg in zip(callee.args.args, node.args):
                    if p.arg in changed and alias.get(_root(arg)) in params:
                        out.add(alias[_root(arg)])
    return out


def has_effects(owner, fn, seen=None):
    """Whether a call to `fn` does more than return: changes an argument, or draws from an extern."""
    seen = seen if seen is not None else set()
    key = (owner.name, fn.name)
    if key in seen:
        return False
    seen.add(key)
    if mutated(owner, fn):
        return True
    return any(isinstance(node, ast.Call) and effectful(owner, node, seen) for node in ast.walk(fn))


def effectful(owner, call, seen=None):
    """Whether a call is to an extern or to a function with effects (has_effects)."""
    if isinstance(call.func, ast.Name) and call.func.id in owner.externs:
        return True
    callee_owner, callee = _callee(owner, call)
    return callee is not None and has_effects(callee_owner, callee, seen)


def always_returns(statements):
    """Whether a block cannot end without a return: Java requires it, and C++ leaves the result undefined."""
    for st in statements:
        if isinstance(st, ast.Return):
            return True
        if isinstance(st, ast.If) and st.orelse and always_returns(st.body) and always_returns(st.orelse):
            return True
    return False


def _is_logic(module):
    """A module in the subset: its name ends in _logic."""
    return getattr(module, '__name__', '').endswith('_logic')


# ------------------------------------------------------------------ a backend
class Emitter:
    """What the two languages share: walking functions, typing expressions. Subclasses spell them."""

    def __init__(self, m: Module):
        self.m = m
        self.scopes = []
        self.params = set()   # the function's parameters
        self.loops = set()    # loop variables in scope: the body may not assign them
        self.at = None        # the statement being translated, for errors raised without a node
        self.aliases = {}
        self.names = set()
        self.views = set()
        self.parents = {}
        self.fn = None

    # -- types
    def local(self, name):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return None

    def expr(self, node):
        """(text, type) of an expression."""
        m = self.m
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool):
                return self.bool_lit(node.value), BOOL
            if isinstance(node.value, int):
                if not INT_MIN <= node.value <= INT_MAX:
                    m.fail(node, f'{node.value} does not fit a 32-bit int')
                return str(node.value), INT
            if isinstance(node.value, float):
                return self.float_lit(node.value), FLOAT
            if isinstance(node.value, str):
                try:
                    return self.str_lit(node.value), STR
                except SubsetError as error:
                    m.fail(node, str(error))
            m.fail(node, f'constant {node.value!r}')
        if isinstance(node, ast.Name):
            t = self.local(node.id)
            if t is not None:
                return node.id, t
            if node.id in m.constants:
                return node.id, m.constants[node.id][0]
            m.fail(node, f'unknown name {node.id}')
        if isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name) and node.value.id in m.imports:
                other = m.imports[node.value.id]
                if node.attr in other.constants:
                    return self.qualified(other, node.attr), other.constants[node.attr][0]
                m.fail(node, f'{node.value.id}.{node.attr}: not a constant')
            base, t = self.expr(node.value)
            fields = self.struct_fields(t)
            if fields is None or node.attr not in fields:
                m.fail(node, f'no field {node.attr} on {t}')
            return f'{base}.{node.attr}', fields[node.attr]
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice):
            base, t = self.expr(node.value)
            sl = node.slice
            if t != STR or sl.step is not None:
                m.fail(node, f'slicing a {t}: text[start:end], without a step')
            bounds = []
            for part, missing in ((sl.lower, '0'), (sl.upper, str(INT_MAX))):  # an end past the text stops there
                if part is None:
                    bounds.append(missing)
                    continue
                text, pt = self.expr(part)
                if pt != INT:
                    m.fail(node, 'a slice bound must be an int')
                bounds.append(text)
            return self.slice(base, *bounds), STR
        if isinstance(node, ast.Subscript):
            base, t = self.expr(node.value)
            if not isinstance(t, Arr):
                m.fail(node, 'indexing something that is not an Array')
            index, it = self.expr(node.slice)
            if it != INT:
                m.fail(node, 'an index must be an int')
            return f'{base}[{index}]', t.inner()
        if isinstance(node, ast.BinOp):
            return self.binop(node)
        if isinstance(node, ast.UnaryOp):
            text, t = self.expr(node.operand)
            if isinstance(node.op, ast.USub):
                if t not in NUMERIC:
                    m.fail(node, f'negating a {t}: {ast.unparse(node)}')
                return f'(-{text})', t
            if isinstance(node.op, ast.Not):
                self.need(node, t, BOOL)
                return f'(!{text})', BOOL
            m.fail(node, f'unary operator {type(node.op).__name__} in {ast.unparse(node)}: use - or not')
        if isinstance(node, ast.BoolOp):
            parts = []
            for v in node.values:
                text, t = self.expr(v)
                self.need(v, t, BOOL)
                parts.append(text)
            op = ' && ' if isinstance(node.op, ast.And) else ' || '
            return '(' + op.join(parts) + ')', BOOL
        if isinstance(node, ast.Compare):
            if len(node.ops) != 1:
                m.fail(node, 'chained comparisons')
            (a, ta), (b, tb) = self.expr(node.left), self.expr(node.comparators[0])
            ops = {ast.Eq: '==', ast.NotEq: '!=', ast.Lt: '<', ast.LtE: '<=', ast.Gt: '>', ast.GtE: '>='}
            if type(node.ops[0]) not in ops:
                m.fail(node, f'comparison {ast.unparse(node)}: use ==, !=, <, <=, >, >=')
            if ta == tb == STR:
                if type(node.ops[0]) not in (ast.Eq, ast.NotEq):
                    m.fail(node, 'strings compare for equality only')
                return self.str_equal(a, b, isinstance(node.ops[0], ast.Eq)), BOOL
            if not ({ta, tb} <= set(NUMERIC) or ta == tb == BOOL):
                m.fail(node, f'comparing {ta} with {tb}')
            if {ta, tb} == {INT, FLOAT} and isinstance(node.ops[0], (ast.Eq, ast.NotEq)):
                m.fail(node, f'{ast.unparse(node)}: a float equal to an int depends on its precision (32 bits in C++ '
                             'and Java, 64 in Python): compare with <, > or int() it')
            return f'({a} {ops[type(node.ops[0])]} {b})', BOOL
        if isinstance(node, ast.IfExp):
            c, tc = self.expr(node.test)
            self.need(node, tc, BOOL)
            (a, ta), (b, tb) = self.expr(node.body), self.expr(node.orelse)
            t = self.unify(node, ta, tb)
            a, b = self.branches(node, a, ta, b, tb, t)
            return f'({c} ? {a} : {b})', t
        if isinstance(node, ast.Call):
            return self.call(node)
        m.fail(node, f'not in the subset: {type(node).__name__}')

    def branches(self, node, a, ta, b, tb, t):
        """A conditional expression's two values, as its one type."""
        return self.cast(a, ta, t), self.cast(b, tb, t)

    def need(self, node, got, want):
        if got != want:
            self.m.fail(node, f'wanted {want}, got {got}')

    def unify(self, node, a, b):
        if a == b:
            return a
        if {a, b} == {INT, FLOAT}:
            return FLOAT
        self.m.fail(node, f'mixing {a} and {b}')

    def modules(self):
        """The module and every logic module it reaches, by name: where a struct type's fields are."""
        out, todo = {}, [self.m]
        while todo:
            m = todo.pop()
            if m.name not in out:
                out[m.name] = m
                todo += m.imports.values()
        return out

    def owner_of(self, t):
        return self.modules().get(t.owner) if isinstance(t, StructT) else None

    def struct_fields(self, t):
        owner = self.owner_of(t)
        return {f: ft for f, ft, _ in owner.structs[str(t)]} if owner is not None else None

    def binop(self, node):
        (a, ta), (b, tb) = self.expr(node.left), self.expr(node.right)
        op = node.op
        if isinstance(op, (ast.BitOr, ast.BitAnd)):
            if ta != INT or tb != INT:
                self.m.fail(node, 'bit operations on ints')
            return f'({a} {"|" if isinstance(op, ast.BitOr) else "&"} {b})', INT
        if ta == tb == STR and isinstance(op, ast.Add):
            return self.concat(node.left, a, b), STR
        if ta not in NUMERIC or tb not in NUMERIC:
            self.m.fail(node, f'arithmetic on {ta} and {tb}' + (': str() an int to join it' if STR in (ta, tb) else ''))
        t = FLOAT if FLOAT in (ta, tb) else INT
        if isinstance(op, ast.Div):  # always true division
            return f'({self.cast(a, ta, FLOAT)} / {self.cast(b, tb, FLOAT)})', FLOAT
        if isinstance(op, (ast.FloorDiv, ast.Mod)):
            if t != INT:
                self.m.fail(node, '// and % on ints only')
            return self.floor_op('div' if isinstance(op, ast.FloorDiv) else 'mod', a, b), INT
        sym = {ast.Add: '+', ast.Sub: '-', ast.Mult: '*'}.get(type(op))
        if sym is None:
            self.m.fail(node, f'operator {type(node.op).__name__} in {ast.unparse(node)}: use + - * / // % | &')
        return f'({a} {sym} {b})', t

    def call(self, node):
        m = self.m
        f = node.func
        if node.keywords:
            m.fail(node, 'keyword arguments')
        args = [self.expr(a) for a in node.args]
        if isinstance(f, ast.Attribute) and f.attr == 'startswith' and len(args) == 1:
            text, t = self.expr(f.value)
            if t != STR or args[0][1] != STR:
                m.fail(node, f'startswith on a {t}: {ast.unparse(node)}')
            return self.startswith(text, args[0][0]), BOOL
        if isinstance(f, ast.Attribute) and f.attr == 'find' and len(args) in (1, 2) \
                and not (isinstance(f.value, ast.Name) and f.value.id in m.imports):
            text, t = self.expr(f.value)
            if t != STR or args[0][1] != STR or (len(args) == 2 and args[1][1] != INT):
                m.fail(node, f'find on a {t}: {ast.unparse(node)}: text.find(str) or text.find(str, int)')
            return self.find(text, args[0][0], args[1][0] if len(args) == 2 else '0'), INT
        if isinstance(f, ast.Name) and f.id == 'str':
            if len(args) != 1 or args[0][1] != INT:
                m.fail(node, f'str() of one int: {ast.unparse(node)}')
            return self.int_text(args[0][0]), STR
        if isinstance(f, ast.Name) and f.id == 'len':
            if len(args) != 1 or args[0][1] != STR:
                m.fail(node, f'len() of a str (arrays have their constant length): {ast.unparse(node)}')
            return self.length(args[0][0]), INT
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == 'math':
            if f.attr not in MATH:
                m.fail(node, f'math.{f.attr}')
            if len(args) != MATH[f.attr]:
                m.fail(node, f'math.{f.attr}() takes {MATH[f.attr]}: {ast.unparse(node)}')
            return self.math(f.attr, [self.cast(a, t, FLOAT) for a, t in args]), FLOAT
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in m.imports:
            other = m.imports[f.value.id]
            if f.attr in other.structs:
                return self.construct(other, f.attr), StructT(f.attr, other.name)
            fn = other.functions.get(f.attr)
            if fn is None:
                m.fail(node, f'{f.value.id}.{f.attr}: not a function')
            return self.invoke(node, other, fn, args)
        if not isinstance(f, ast.Name):
            m.fail(node, 'calling something that is not a name')
        name = f.id
        if name in ('int', 'float', 'abs', 'min', 'max'):
            want = 2 if name in ('min', 'max') else 1
            if len(args) != want:
                m.fail(node, f'{name}() takes {want} argument{"s" if want > 1 else ""}: {ast.unparse(node)}')
            if any(t not in NUMERIC for _, t in args):
                m.fail(node, f'{name}() of a {", ".join(str(t) for _, t in args)}: {ast.unparse(node)}')
        if name == 'ascii_lower':  # subset.ascii_lower: the runtime's, one pass
            if len(args) != 1 or args[0][1] != STR:
                m.fail(node, f'ascii_lower() takes one str: {ast.unparse(node)}')
            return self.ascii_lower(args[0][0]), STR
        if name == 'int':
            return self.to_int(args[0][0], args[0][1]), INT
        if name == 'float':
            return self.cast(args[0][0], args[0][1], FLOAT), FLOAT
        if name == 'abs':
            return self.builtin('abs', [args[0][0]], args[0][1]), args[0][1]
        if name in ('min', 'max'):
            t = self.unify(node, args[0][1], args[1][1])
            return self.builtin(name, [self.cast(a, ta, t) for a, ta in args], t), t
        if name in m.structs:
            return self.construct(m, name), StructT(name, m.name)
        if name in m.functions:
            return self.invoke(node, m, m.functions[name], args)
        if name in m.externs:
            return self.extern_call(name, [a for a, _ in args]), m.type_of(m.externs[name].returns)
        m.fail(node, f'unknown function {name}')

    def invoke(self, node, owner, fn, args):
        params = fn.args.args
        if len(params) != len(args):
            self.m.fail(node, f'{fn.name} takes {len(params)} arguments')
        texts = []
        for p, (a, ta) in zip(params, args):
            pt = owner.type_of(p.annotation)
            if pt == FLOAT and ta == INT:
                a = self.cast(a, ta, pt)
            elif pt != ta:
                self.m.fail(node, f'{fn.name}({p.arg}): wanted {pt}, got {ta}')
            texts.append(a)  # a str goes as it is: C++ takes a view
        target = fn.name if owner is self.m else self.qualified(owner, fn.name)
        return f'{target}({", ".join(texts)})', owner.type_of(fn.returns)

    # -- the order of evaluation
    def ordered(self, node):
        """How many calls with effects (effectful) an expression makes. C++ leaves the order of a call's arguments and
        of an operator's operands open, where Python and Java go left to right: two such calls there are refused, and
        so is a read of what such a call changes beside it (`bump(s) + s.n`). `and`, `or` and the conditional
        expression fix the order of their parts; a call's arguments come before it."""
        if isinstance(node, (ast.BoolOp, ast.IfExp)):
            parts = node.values if isinstance(node, ast.BoolOp) else [node.test, node.body, node.orelse]
            return sum(self.ordered(p) for p in parts)
        children = list(ast.iter_child_nodes(node))
        counts = [self.ordered(child) for child in children]
        if sum(1 for c in counts if c) > 1:
            self.m.fail(node, f'{ast.unparse(node)}: two calls that change state or draw, in an order C++ leaves '
                              'open: make one a local first')
        for k, child in enumerate(children):
            if isinstance(node, ast.Subscript):
                break  # an array field is where it is whatever the index does: `s.v[bump(s)]` reads nothing of s
            changed = self.changes(child) if counts[k] else set()
            for other in children[:k] + children[k + 1:]:
                if changed & self.reads(other):
                    self.m.fail(node, f'{ast.unparse(node)}: reads what a call beside it changes, in an order C++ '
                                      'leaves open: make the call a local first')
        return sum(counts) + (1 if isinstance(node, ast.Call) and effectful(self.m, node) else 0)

    def resolve(self, name):
        """The local or parameter a name refers to, through struct locals bound to a path (`b: Burst = f.bursts[i]`)."""
        seen = set()
        while name in self.aliases and name not in seen:
            seen.add(name)
            name = self.aliases[name]
        return name

    def reads(self, node):
        """The locals and parameters an expression reads, resolved through aliases."""
        return {self.resolve(n.id) for n in ast.walk(node) if isinstance(n, ast.Name) and self.local(n.id) is not None}

    def changes(self, node):
        """The locals and parameters the calls with effects in an expression change."""
        out = set()
        for call in ast.walk(node):
            if not isinstance(call, ast.Call):
                continue
            owner, fn = _callee(self.m, call)
            if fn is None:
                continue
            changed = mutated(owner, fn)
            for p, arg in zip(fn.args.args, call.args):
                if p.arg in changed and _root(arg) is not None:
                    out.add(self.resolve(_root(arg)))
        return out

    def ordered_pair(self, st, target, value, augmented):
        """An assignment: C++ works the value out before the target, Java after. The target's indices are read, and
        an augmented target's value too, so a call on the right may not change them."""
        if self.ordered(target) and self.ordered(value):
            self.m.fail(st, f'{ast.unparse(st)}: calls that change state or draw on both sides: make one a local '
                            'first')
        read = self.reads(target) if augmented else set().union(
            *[self.reads(n.slice) for n in ast.walk(target) if isinstance(n, ast.Subscript)])
        if self.ordered(value) and self.changes(value) & read:
            self.m.fail(st, f'{ast.unparse(st)}: the call on the right changes what the target reads, in an order C++ '
                            'and Java differ on: make the call a local first')

    # -- statements
    def function(self, fn):
        m = self.m
        params = [(p.arg, m.type_of(p.annotation)) for p in fn.args.args]
        if fn.args.vararg or fn.args.kwarg or fn.args.defaults or fn.args.kwonlyargs:
            m.fail(fn, 'only plain parameters')
        self.ret = m.type_of(fn.returns)
        if m.is_struct(self.ret) or isinstance(self.ret, Arr):
            m.fail(fn, f'{fn.name} returns a {"struct" if m.is_struct(self.ret) else "array"}: C++ would copy it '
                       'where Python and Java share it; fill one passed in instead')
        if self.ret != VOID and not always_returns(fn.body):
            m.fail(fn, f'{fn.name} can end without returning a {self.ret}')
        for name, _ in params:
            self.not_a_module(fn, name)
        self.params = {n for n, _ in params}
        self.scopes = [dict(params)]
        self.aliases = {}  # a struct local -> the local or parameter its path starts from
        self.views = set()  # str locals C++ keeps as a std::string_view (Cpp.declare_local)
        self.parents = {child: node for node in ast.walk(fn) for child in ast.iter_child_nodes(node)}
        self.fn = fn
        self.names = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)} | set(self.params)
        self.at = fn
        body = self.block(fn.body)
        doc = ast.get_docstring(fn)
        return self.function_text(fn, params, self.ret, body, doc)

    def block(self, statements):
        self.scopes.append({})
        out = []
        for st in statements:
            if isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant) and isinstance(st.value.value, str):
                continue
            out += self.statement(st)
        self.scopes.pop()
        return out

    def statement(self, st):
        m = self.m
        self.at = st
        if isinstance(st, ast.AnnAssign):
            name = m.target(st)
            self.not_a_module(st, name)
            if self.local(name) is not None:
                m.fail(st, f'{name} is declared already: assign it without an annotation (C++ would declare a '
                           'second one)')
            if st.value is None:
                m.fail(st, f'{name}: give it a value where it is declared')
            t = m.type_of(st.annotation)
            self.ordered(st.value)
            text, vt = self.expr(st.value)
            self.assignable(st, vt, t)
            self.scopes[-1][name] = t
            if self.struct_fields(t) is not None and _root(st.value) is not None:
                self.aliases[name] = _root(st.value)
            return [self.declare_local(st, name, t, text, vt)]
        if isinstance(st, ast.Assign):
            if len(st.targets) != 1:
                m.fail(st, 'one target per assignment')
            self.assigns_local(st, st.targets[0])
            self.not_loop_variable(st, st.targets[0])
            self.ordered_pair(st, st.targets[0], st.value, False)
            target, tt = self.expr(st.targets[0])
            text, vt = self.expr(st.value)
            if isinstance(tt, Arr) or self.struct_fields(tt) is not None:
                m.fail(st, 'assigning a whole struct or array')
            self.assignable(st, vt, tt)
            return [self.assign(st, target, tt, text, vt)]
        if isinstance(st, ast.AugAssign):
            self.assigns_local(st, st.target)
            self.not_loop_variable(st, st.target)
            self.ordered_pair(st, st.target, st.value, True)
            target, tt = self.expr(st.target)
            text, vt = self.expr(st.value)
            sym = {ast.Add: '+=', ast.Sub: '-=', ast.Mult: '*=', ast.BitOr: '|=', ast.BitAnd: '&='}.get(type(st.op))
            if sym is None:
                m.fail(st, f'augmented operator in {ast.unparse(st)}: use +=, -=, *=, |=, &= or a plain assignment')
            if tt not in NUMERIC or vt not in NUMERIC:
                m.fail(st, f'{ast.unparse(st)}: augmented assignment of a {tt}')
            self.assignable(st, FLOAT if vt == FLOAT else vt, tt)
            return [f'{target} {sym} {self.cast(text, vt, tt)};']
        if isinstance(st, ast.If):
            self.ordered(st.test)
            c, tc = self.expr(st.test)
            self.need(st, tc, BOOL)
            out = [f'if ({self.bare(c)}) {{', *self.indent(self.block(st.body))]
            rest = st.orelse
            while len(rest) == 1 and isinstance(rest[0], ast.If):
                self.ordered(rest[0].test)
                c, tc = self.expr(rest[0].test)
                self.need(rest[0], tc, BOOL)
                out += [f'}} else if ({self.bare(c)}) {{', *self.indent(self.block(rest[0].body))]
                rest = rest[0].orelse
            if rest:
                out += ['} else {', *self.indent(self.block(rest))]
            return out + ['}']
        if isinstance(st, ast.For) and not (isinstance(st.iter, ast.Call) and isinstance(st.iter.func, ast.Name)
                                            and st.iter.func.id == 'range'):
            return self.chars(st)
        if isinstance(st, ast.For):
            call = st.iter
            if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == 'range'
                    and 1 <= len(call.args) <= 3 and not call.keywords and isinstance(st.target, ast.Name)) \
                    or st.orelse:
                m.fail(st, 'loops are `for i in range(...)`')
            step = 1
            if len(call.args) == 3:
                if not (isinstance(call.args[2], ast.Constant) and isinstance(call.args[2].value, int)
                        and call.args[2].value > 0):
                    m.fail(st, 'a range step is a positive whole constant')
                step = call.args[2].value
            self.ordered(call)
            bounds = [self.expr(a) for a in call.args[:2]]
            if any(t != INT for _, t in bounds):
                m.fail(st, 'range over ints')
            lo, hi = ('0', bounds[0][0]) if len(bounds) == 1 else (bounds[0][0], bounds[1][0])
            end = call.args[0] if len(call.args) == 1 else call.args[1]
            i = m.declared(st, st.target.id)
            self.not_a_module(st, i)
            if self.local(i) is not None:
                m.fail(st, f'{i} is declared already: give the loop variable a name of its own')
            self.scopes.append({i: INT})
            self.loops.add(i)
            body = self.block(st.body)
            self.loops.discard(i)
            self.scopes.pop()
            advance = f'{i}++' if step == 1 else f'{i} += {step}'
            hi = self.bare(hi)
            # Python works the bound out once: a name is read on every turn only while the body leaves it alone.
            assigned = {t.id for node in ast.walk(ast.Module(body=st.body, type_ignores=[]))
                        for t in (node.targets if isinstance(node, ast.Assign) else
                                  [node.target] if isinstance(node, (ast.AugAssign, ast.AnnAssign)) else [])
                        if isinstance(t, ast.Name)}
            if hi.isdigit() or (hi.isidentifier() and not (isinstance(end, ast.Name) and end.id in assigned)):
                return [f'for (int {i} = {self.bare(lo)}; {i} < {hi}; {advance}) {{', *self.indent(body), '}']
            if f'{i}_end' in self.names:
                m.fail(st, f'{i}_end is the name the generated loop gives its bound: rename it')
            return [f'for (int {i} = {self.bare(lo)}, {i}_end = {hi}; {i} < {i}_end; {advance}) {{',
                    *self.indent(body), '}']
        if isinstance(st, ast.While):
            self.ordered(st.test)
            c, tc = self.expr(st.test)
            self.need(st, tc, BOOL)
            if st.orelse:
                m.fail(st, 'while ... else')
            return [f'while ({self.bare(c)}) {{', *self.indent(self.block(st.body)), '}']
        if isinstance(st, ast.Return):
            if st.value is None:
                if self.ret != VOID:
                    m.fail(st, f'return without a {self.ret}')
                return ['return;']
            self.ordered(st.value)
            text, t = self.expr(st.value)
            self.assignable(st, t, self.ret)
            return [f'return {self.bare(self.store(st.value, text, t, self.ret, True))};']
        if isinstance(st, ast.Break):
            return ['break;']
        if isinstance(st, ast.Continue):
            return ['continue;']
        if isinstance(st, ast.Expr) and isinstance(st.value, ast.Call):
            self.ordered(st.value)
            return [self.bare(self.expr(st.value)[0]) + ';']
        if isinstance(st, ast.Pass):
            return []
        m.fail(st, f'not in the subset: {type(st).__name__}')

    def chars(self, st):
        """`for c in text:` each code point of a str, as a str of one, in one pass: Java steps by Character.charCount,
        C++ by UTF-8 lead bytes. The text is worked out once and the body may not assign it."""
        m = self.m
        if not isinstance(st.target, ast.Name) or st.orelse:
            m.fail(st, 'loops are `for i in range(...)` or `for c in text`')
        self.ordered(st.iter)
        text, t = self.expr(st.iter)
        if t != STR:
            m.fail(st, 'loops are `for i in range(...)` or `for c in text` (a str)')
        c = m.declared(st, st.target.id)
        self.not_a_module(st, c)
        if self.local(c) is not None:
            m.fail(st, f'{c} is declared already: give the loop variable a name of its own')
        for suffix in ('_at', '_n', '_text'):
            if c + suffix in self.names:
                m.fail(st, f'{c}{suffix} is a name the generated loop uses: rename it')
        assigned = {t.id for node in ast.walk(ast.Module(body=st.body, type_ignores=[]))
                    for t in (node.targets if isinstance(node, ast.Assign) else
                              [node.target] if isinstance(node, (ast.AugAssign, ast.AnnAssign)) else [])
                    if isinstance(t, ast.Name)}
        if isinstance(st.iter, ast.Name) and st.iter.id in assigned:
            m.fail(st, f'the loop over {st.iter.id} assigns it: keep the text it runs over as it is')
        self.scopes.append({c: STR})
        self.loops.add(c)
        head = self.chars_head(c, st.iter, self.bare(text))
        body = self.block(st.body)
        self.loops.discard(c)
        self.scopes.pop()
        return [*head[:-1], *self.indent([head[-1], *self.indent(body), '}']), '}']

    def declare_local(self, st, name, t, text, vt):
        return self.declare(name, t, self.store(st.value, text, vt, t, True))

    def assign(self, st, target, tt, text, vt):
        return f'{target} = {self.store(st.value, text, vt, tt, False)};'

    def not_a_module(self, node, name):
        if name in self.m.imports:
            self.m.fail(node, f'{name} hides the module imported as {name}: rename one')

    def assigns_local(self, st, target):
        """An assignment changes a local or what a parameter refers to: never a module's constant. A str parameter is
        a view in C++, which a new string would leave dangling."""
        root = _root(target)
        if root is None or self.local(root) is None:
            self.m.fail(st, f'{ast.unparse(st)}: assigning {root or ast.unparse(target)}, which is not a local: '
                            'constants do not change')
        if isinstance(target, ast.Name) and root in self.params and self.local(root) == STR:
            self.m.fail(st, f'{ast.unparse(st)}: assigning the str parameter {root}: declare a local instead')

    def not_loop_variable(self, st, target):
        if isinstance(target, ast.Name) and target.id in self.loops:
            self.m.fail(st, f'assigning the loop variable {target.id}: Python would not carry it to the next turn')

    def assignable(self, node, got, want):
        if got == want or (got == INT and want == FLOAT):
            return
        self.m.fail(node, f'assigning {got} to {want}' + (' (use int())' if want == INT and got == FLOAT else ''))

    @staticmethod
    def bare(text):
        """Drops one pair of outer parentheses, where they enclose the whole expression."""
        if text.startswith('(') and text.endswith(')'):
            depth = 0
            for i, ch in enumerate(text):
                depth += ch == '('
                depth -= ch == ')'
                if depth == 0 and i < len(text) - 1:
                    return text
            return text[1:-1]
        return text

    @staticmethod
    def indent(lines):
        return ['    ' + line for line in lines]

    def cast(self, text, got, want):
        if got == INT and want == FLOAT:
            return self.to_float(text)
        return text

    def store(self, node, text, got, want, init):
        """A value where it is kept: declared or returned (`init`), or assigned."""
        return self.cast(text, got, want)

    def bool_lit(self, v):
        return 'true' if v else 'false'

    def array_lit(self, items):
        return '{' + ', '.join(items) + '}'

    @staticmethod
    def str_lit(value):
        """Printable text without quotes or backslashes. Past ASCII, a \\u escape, which C++ stores as UTF-8 and Java
        as UTF-16; len() and find() count code points in both (str_len, str_find)."""
        if not all(32 <= ord(ch) < 127 or 160 <= ord(ch) < 0xD800 for ch in value) or '"' in value or '\\' in value:
            raise SubsetError(f'strings are printable text without quotes or backslashes: {value!r}')
        return '"' + ''.join(ch if ord(ch) < 127 else f'\\u{ord(ch):04X}' for ch in value) + '"'

    @staticmethod
    def float_lit(value):
        text = repr(float(value))
        return (text if 'e' in text or '.' in text else text + '.0') + 'f'

    # -- values
    def value(self, v, t):
        if isinstance(t, Arr):
            if len(v) != t.dims[0]:
                raise SubsetError(f'{len(v)} values for an array of {t.dims[0]}')
            items = [self.value(x, t.inner()) for x in v]
            return self.array_lit(items)
        if t == BOOL:
            if not isinstance(v, bool):
                raise SubsetError(f'constant {v!r} is not a bool')
            return self.bool_lit(v)
        if t == INT:
            if not isinstance(v, int) or isinstance(v, bool):
                raise SubsetError(f'constant {v!r} is not an int')
            if not INT_MIN <= v <= INT_MAX:
                raise SubsetError(f'{v} does not fit a 32-bit int')
            return str(v)
        if t == FLOAT:
            return self.float_lit(v)
        if t == STR:
            return self.str_lit(v)
        raise SubsetError(f'no literal for {t}')

    def constant(self, name, t, v):
        try:
            return self.value(v, t)
        except SubsetError as error:
            line = getattr(self.m.lines.get(name), 'lineno', '?')
            raise SubsetError(f'{self.m.py.__file__}:{line}: constant {name}: {error}') from None

    def default(self, owner, node, t):
        """A struct field's default: a literal, `array(N)` (zeros) or `array(N, Struct)`."""
        if isinstance(t, Arr):
            return None  # zero-filled or default-constructed by the language
        v = owner.evaluate(node, 'default')
        try:
            return self.value(v, t)
        except SubsetError as error:
            owner.fail(node, f'default {ast.unparse(node)}: {error}')


# ------------------------------------------------------------------ C++
# Helpers the modules' code calls, in logic_runtime.h (namespace logic_runtime) and LogicRuntime.java.
CPP_HELPERS = {
    'floordiv': ['inline int floordiv(int a, int b) { const int q = a / b; return (a % b != 0 && (a < 0) != (b < 0)) ? q - 1 : q; }'],
    'floormod': ['inline int floormod(int a, int b) { const int r = a % b; return (r != 0 && (r < 0) != (b < 0)) ? r + b : r; }'],
    'starts_with': ['inline bool starts_with(std::string_view s, std::string_view p) { return s.substr(0, p.size()) == p; }'],
    # Text is UTF-8: len() and find() count code points, as Python and the Java do.
    'ascii_lower': ['/** ASCII letters in lower case, anything else (UTF-8 included) as it is. */',
                    'inline std::string ascii_lower(std::string_view s) {',
                    '    std::string out(s);',
                    "    for (char &c : out) if (c >= 'A' && c <= 'Z') c = static_cast<char>(c + ('a' - 'A'));",
                    '    return out;',
                    '}'],
    'utf8_len': ['/** The bytes of the UTF-8 sequence a lead byte starts. */',
                 'inline size_t utf8_len(char lead) {',
                 '    const unsigned char b = static_cast<unsigned char>(lead);',
                 '    return b < 0x80 ? 1 : (b >> 5) == 6 ? 2 : (b >> 4) == 14 ? 3 : 4;',
                 '}'],
    'str_len': ['inline int str_len(std::string_view s) {',
                '  int n = 0;',
                '  for (const char c : s) n += (static_cast<unsigned char>(c) & 0xC0) != 0x80;',
                '  return n;',
                '}'],
    'str_find': ["// Python's s.find(p, from): a negative start counts from the end; one past the end finds nothing.",
                 'inline int str_find(std::string_view s, std::string_view p, int from) {',
                 '  const int n = str_len(s);',
                 '  if (from < 0) from = std::max(0, from + n);',
                 '  if (from > n) return -1;',
                 '  size_t at = 0;',
                 '  for (int k = 0; k < from; k++) {',
                 '    at++;',
                 '    while (at < s.size() && (static_cast<unsigned char>(s[at]) & 0xC0) == 0x80) at++;',
                 '  }',
                 '  const auto found = s.find(p, at);',
                 '  return found == std::string_view::npos ? -1 : str_len(s.substr(0, found));',
                 '}'],
    'str_slice': ["// Python's s[from:to] in code points: a negative bound counts from the end, and bounds past it stop there.",
                  'inline std::string str_slice(std::string_view s, int from, int to) {',
                  '  const int n = str_len(s);',
                  '  from = from < 0 ? std::max(0, from + n) : std::min(from, n);',
                  '  to = to < 0 ? std::max(0, to + n) : std::min(to, n);',
                  '  if (to <= from) return std::string();',
                  '  size_t at = 0, start = 0;',
                  '  for (int k = 0; k < to; k++) {',
                  '    if (k == from) start = at;',
                  '    at++;',
                  '    while (at < s.size() && (static_cast<unsigned char>(s[at]) & 0xC0) == 0x80) at++;',
                  '  }',
                  '  return std::string(s.substr(start, at - start));',
                  '}'],
}
# The firmware's GCC (gnu++20) fuses a * b + c into one rounding by default, and clang does within an expression;
# Java and Python round each step. Off for the logic only, so the panels agree on what the logic rounds to an int.
# GCC has no pragma for it but `optimize`, which marks each function: it will not inline a logic function into the
# host's code, whose options differ (a call per use; the logic's own calls inline among themselves).
FP_CONTRACT = r'''#if defined(__clang__)
#define LOGIC_FP_CONTRACT_OFF _Pragma("float_control(push)") _Pragma("STDC FP_CONTRACT OFF")
#define LOGIC_FP_CONTRACT_RESTORE _Pragma("float_control(pop)")
#elif defined(__GNUC__)
#define LOGIC_FP_CONTRACT_OFF _Pragma("GCC push_options") _Pragma("GCC optimize(\"fp-contract=off\")")
#define LOGIC_FP_CONTRACT_RESTORE _Pragma("GCC pop_options")
#else
#define LOGIC_FP_CONTRACT_OFF
#define LOGIC_FP_CONTRACT_RESTORE
#endif'''.split('\n')

class Cpp(Emitter):
    """C++17. A str is a std::string where it is kept (a local, a field, a result) and a std::string_view where it is
    passed or constant; kind() tells which an expression is, so that only keeping a view makes a copy."""

    def kind(self, node):
        """'lit' (a literal), 'view' (a std::string_view), 'own' (a std::string) or 'cat' (a join: an append chain)."""
        if isinstance(node, ast.Constant):
            return 'lit'
        if isinstance(node, ast.Name):
            local = self.local(node.id) is not None and node.id not in self.params and node.id not in self.views
            return 'own' if local else 'view'
        if isinstance(node, ast.Attribute):
            return 'view' if isinstance(node.value, ast.Name) and node.value.id in self.m.imports else 'own'
        if isinstance(node, ast.Subscript):
            return 'own' if isinstance(node.slice, ast.Slice) else self.kind(node.value)
        if isinstance(node, ast.BinOp):
            return 'cat'
        if isinstance(node, ast.IfExp):
            kinds = {self.kind(node.body), self.kind(node.orelse)}
            if kinds <= {'lit'}:
                return 'lit'
            if kinds <= {'lit', 'view'}:
                return 'view'
            return 'own'
        return 'own'  # str(), a function's result

    def branches(self, node, a, ta, b, tb, t):
        if t != STR:
            return super().branches(node, a, ta, b, tb, t)
        ka, kb = self.kind(node.body), self.kind(node.orelse)
        if 'view' in (ka, kb) and {ka, kb} & {'own', 'cat'}:  # a view against a string: make both strings
            a = f'std::string({self.bare(a)})' if ka == 'view' else a
            b = f'std::string({self.bare(b)})' if kb == 'view' else b
        return a, b

    def store(self, node, text, got, want, init):
        if want == STR and init and self.kind(node) == 'view':  # std::string's constructor from a view is explicit
            return f'std::string({self.bare(text)})'
        return super().store(node, text, got, want, init)

    def chars_head(self, c, node, text):
        own = self.kind(node) in ('own', 'cat') and not isinstance(node, ast.Name)
        self.views.add(c)
        return ['{',
                f'    const std::string {c}_text = {text};' if own else f'    const std::string_view {c}_text = {text};',
                f'    for (size_t {c}_at = 0, {c}_n = 0; {c}_at < {c}_text.size(); {c}_at += {c}_n) {{',
                f'        {c}_n = {RUNTIME_CPP}::utf8_len({c}_text[{c}_at]);',
                f'        const std::string_view {c} = std::string_view({c}_text).substr({c}_at, {c}_n);']

    def declare_local(self, st, name, t, text, vt):
        """A str local set once from a constant is a view of it: no copy."""
        if t == STR and self.kind(st.value) in ('lit', 'view') and self.constant_text(st.value) \
                and self.only_read(name, st):
            self.views.add(name)
            return f'std::string_view {name} = {self.bare(text)};'
        return super().declare_local(st, name, t, text, vt)

    def constant_text(self, node):
        """Text that outlives the function: a literal, or a module's constant or one of its elements."""
        if isinstance(node, ast.Constant):
            return True
        if isinstance(node, ast.IfExp):
            return self.constant_text(node.body) and self.constant_text(node.orelse)
        root = node
        while isinstance(root, ast.Subscript) and not isinstance(root.slice, ast.Slice):
            root = root.value
        if isinstance(root, ast.Name):
            return self.local(root.id) is None and root.id in self.m.constants
        return isinstance(root, ast.Attribute) and isinstance(root.value, ast.Name) and root.value.id in self.m.imports

    def only_read(self, name, declaration):
        """Whether nothing but its declaration assigns a local: a view kept so stays valid. kind() then calls it a view,
        so a use that keeps it (a return, a local) makes a std::string of it."""
        return not any(isinstance(node, ast.Name) and node.id == name and isinstance(node.ctx, ast.Store)
                       and node is not declaration.target for node in ast.walk(self.fn))

    def assign(self, st, target, tt, text, vt):
        """`out = out + a + b` appends to out, where a new string would be made and copied back."""
        parts, node = [], st.value
        while tt == STR and isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            parts.insert(0, node.right)
            node = node.left
        same = ast.unparse(st.targets[0])
        if parts and ast.unparse(node) == same and self.kind(node) == 'own' \
                and not any(ast.unparse(n) == same for p in parts for n in ast.walk(p) if isinstance(n, ast.expr)):
            return f'{target}' + ''.join(f'.append({self.bare(self.expr(p)[0])})' for p in parts) + ';'
        return super().assign(st, target, tt, text, vt)

    def str_equal(self, a, b, equal):
        return f'(std::string_view({self.bare(a)}) {"==" if equal else "!="} {b})'

    def concat(self, left, a, b):
        if self.kind(left) == 'cat' or isinstance(left, ast.Call):  # already a temporary: append to it
            return f'{a}.append({self.bare(b)})'
        return f'std::string({self.bare(a)}).append({self.bare(b)})'  # append takes a view, a string or a literal

    def startswith(self, text, prefix):
        return f'{RUNTIME_CPP}::starts_with({self.bare(text)}, {self.bare(prefix)})'

    def ascii_lower(self, text):
        return f'{RUNTIME_CPP}::ascii_lower({self.bare(text)})'

    def find(self, text, sub, start):
        return f'{RUNTIME_CPP}::str_find({self.bare(text)}, {self.bare(sub)}, {self.bare(start)})'

    def slice(self, text, start, end):
        return f'{RUNTIME_CPP}::str_slice({self.bare(text)}, {self.bare(start)}, {self.bare(end)})'

    def int_text(self, text):
        return f'std::to_string({self.bare(text)})'

    def length(self, text):
        return f'{RUNTIME_CPP}::str_len({self.bare(text)})'

    def ctype(self, t):
        if t == STR:
            return 'std::string'
        owner = self.owner_of(t)
        if owner is not None and owner is not self.m:
            return f'{owner.name}::{t}'
        return {INT: 'int', FLOAT: 'float', BOOL: 'bool', VOID: 'void'}.get(t, t)

    def to_float(self, text):
        return f'static_cast<float>({self.bare(text)})'

    def to_int(self, text, t):
        return f'static_cast<int>({self.bare(text)})' if t == FLOAT else text

    def floor_op(self, kind, a, b):
        return f'{RUNTIME_CPP}::floor{kind}({self.bare(a)}, {self.bare(b)})'

    def math(self, name, args):
        return f'std::{name}({", ".join(self.bare(a) for a in args)})'

    def builtin(self, name, args, t):
        return f'std::{name}({", ".join(self.bare(a) for a in args)})'

    def extern_call(self, name, args):
        return f'{name}({", ".join(self.bare(a) for a in args)})'

    def qualified(self, owner, name):
        return f'{owner.name}::{name}'

    def construct(self, owner, name):
        return (f'{owner.name}::' if owner is not self.m else '') + f'{name}{{}}'

    def declare(self, name, t, value):
        if self.struct_fields(t) is not None and not value.endswith('{}'):
            return f'auto &{name} = {self.bare(value)};'  # a struct by reference, const if what it refers to is
        if isinstance(t, Arr):
            self.m.fail(self.at, 'local arrays')
        return f'{self.ctype(t)} {name} = {self.bare(value)};'

    def param(self, name, t, changed):
        if isinstance(t, Arr):
            self.m.fail(self.at, 'array parameters')
        if t == STR:
            return f'std::string_view {name}'  # takes a literal, a constant's view or a string without a copy
        if self.struct_fields(t) is None:
            return f'{self.ctype(t)} {name}'
        return f'{self.ctype(t)} &{name}' if name in changed else f'const {self.ctype(t)} &{name}'

    def signature(self, fn):
        """`inline <ret> name(<params>)`: a struct parameter by reference, const unless the function changes it."""
        changed = mutated(self.m, fn)
        params = ', '.join(self.param(p.arg, self.m.type_of(p.annotation), changed) for p in fn.args.args)
        return f'inline {self.ctype(self.m.type_of(fn.returns))} {fn.name}({params})'

    def function_text(self, fn, params, ret, body, doc):
        head = [f'// {line}' for line in (doc or '').splitlines()]
        return [*head, self.signature(fn) + ' {', *self.indent(body), '}']

    def field(self, owner, name, t, node):
        if isinstance(t, Arr):
            dims = ''.join(f'[{d}]' for d in t.dims)
            return f'{self.ctype(t.elem)} {name}{dims}{{}};'
        if self.struct_fields(t) is not None:
            return f'{self.ctype(t)} {name}{{}};'
        return f'{self.ctype(t)} {name}{{{self.default(owner, node, t)}}};'

    def emit(self, notice):
        m = self.m
        bodies = [self.function(fn) for fn in m.functions.values()]
        out = [f'// {notice}', '#pragma once', '', '#include <cmath>', '#include <algorithm>', '#include <string>',
               '#include <string_view>', '', f'#include "{RUNTIME_CPP}.h"',
               *[f'#include "{other.name}.h"' for other in m.imports.values()], '',
               'LOGIC_FP_CONTRACT_OFF', '', f'namespace {m.name} {{', '']
        for name, fn in m.externs.items():
            params = ', '.join(f'{self.ctype(m.type_of(p.annotation))} {p.arg}' for p in fn.args.args)
            out.append(f'inline {self.ctype(m.type_of(fn.returns))} {name}({params});  // the host defines it, inline')
        if m.externs:
            out.append('')
        for name, (t, v) in m.constants.items():
            if isinstance(t, Arr):
                dims = ''.join(f'[{d}]' for d in t.dims)
                elem = 'std::string_view' if t.elem == STR else self.ctype(t.elem)
                out.append(f'inline constexpr {elem} {name}{dims} = {self.constant(name, t, v)};')
            else:
                ct = 'std::string_view' if t == STR else self.ctype(t)
                out.append(f'inline constexpr {ct} {name} = {self.constant(name, t, v)};')
        for name, fields in m.structs.items():
            out += ['', f'struct {name} {{', *self.indent([self.field(m, f, t, d) for f, t, d in fields]), '};']
        out += ['', '// Each function, declared first: they call each other in any order.']
        out += [self.signature(fn) + ';' for fn in m.functions.values()]
        for body in bodies:
            out += ['', *body]
        return '\n'.join(out + ['', f'}}  // namespace {m.name}', '', 'LOGIC_FP_CONTRACT_RESTORE', ''])


# ------------------------------------------------------------------ Java
JAVA_HELPERS = {
    # Strings are UTF-16: len() and find() count code points, as Python and the C++ do.
    'str_len': ['static int str_len(String s) { return s.codePointCount(0, s.length()); }'],
    'ascii_lower': ['/** ASCII letters in lower case, anything else as it is. */',
                    'static String ascii_lower(String s) {',
                    '    char[] out = s.toCharArray();',
                    "    for (int i = 0; i < out.length; i++) if (out[i] >= 'A' && out[i] <= 'Z') out[i] += 'a' - 'A';",
                    '    return new String(out);',
                    '}'],
    'str_find': ["/** Python's s.find(p, from): a negative start counts from the end; one past the end finds nothing. */",
                 'static int str_find(String s, String p, int from) {',
                 '    int n = str_len(s);',
                 '    if (from < 0) from = Math.max(0, from + n);',
                 '    if (from > n) return -1;',
                 '    int at = s.indexOf(p, s.offsetByCodePoints(0, from));',
                 '    return at < 0 ? -1 : s.codePointCount(0, at);',
                 '}'],
    'str_slice': ["/** Python's s[from:to] in code points: a negative bound counts from the end, and bounds past it stop there. */",
                  'static String str_slice(String s, int from, int to) {',
                  '    int n = str_len(s);',
                  '    from = from < 0 ? Math.max(0, from + n) : Math.min(from, n);',
                  '    to = to < 0 ? Math.max(0, to + n) : Math.min(to, n);',
                  '    if (to <= from) return "";',
                  '    return s.substring(s.offsetByCodePoints(0, from), s.offsetByCodePoints(0, to));',
                  '}'],
}


class Java(Emitter):
    def chars_head(self, c, node, text):
        return ['{',
                f'    final String {c}_text = {text};',
                f'    for (int {c}_at = 0, {c}_n; {c}_at < {c}_text.length(); {c}_at += {c}_n) {{',
                f'        {c}_n = Character.charCount({c}_text.codePointAt({c}_at));',
                f'        final String {c} = {c}_text.substring({c}_at, {c}_at + {c}_n);']

    def str_equal(self, a, b, equal):
        return f'({"" if equal else "!"}{a}.equals({b}))'

    def concat(self, left, a, b):
        return f'({a} + {b})'

    def startswith(self, text, prefix):
        return f'{text}.startsWith({self.bare(prefix)})'

    def ascii_lower(self, text):
        return f'{RUNTIME_JAVA}.ascii_lower({self.bare(text)})'

    def find(self, text, sub, start):
        return f'{RUNTIME_JAVA}.str_find({self.bare(text)}, {self.bare(sub)}, {self.bare(start)})'

    def slice(self, text, start, end):
        return f'{RUNTIME_JAVA}.str_slice({self.bare(text)}, {self.bare(start)}, {self.bare(end)})'

    def int_text(self, text):
        return f'String.valueOf({self.bare(text)})'

    def length(self, text):
        return f'{RUNTIME_JAVA}.str_len({self.bare(text)})'

    def jtype(self, t):
        if t == STR:
            return 'String'
        if isinstance(t, Arr):
            return self.jtype(t.elem) + '[]' * len(t.dims)
        owner = self.owner_of(t)
        if owner is not None and owner is not self.m:
            return f'{self.class_of(owner)}.{t}'
        return {INT: 'int', FLOAT: 'float', BOOL: 'boolean', VOID: 'void'}.get(t, t)

    def to_float(self, text):
        return f'((float) {text})'

    def to_int(self, text, t):
        return f'((int) {text})' if t == FLOAT else text

    def floor_op(self, kind, a, b):
        return f'Math.floor{kind.capitalize()}({self.bare(a)}, {self.bare(b)})'

    def math(self, name, args):
        return f'((float) Math.{name}({", ".join(self.bare(a) for a in args)}))'

    def builtin(self, name, args, t):
        return f'Math.{name}({", ".join(self.bare(a) for a in args)})'

    def extern_call(self, name, args):
        return f'{name}.applyAsInt({", ".join(self.bare(a) for a in args)})'

    def qualified(self, owner, name):
        return f'{self.class_of(owner)}.{name}'

    def class_of(self, owner):
        return class_name(owner.py)

    def construct(self, owner, name):
        return 'new ' + (f'{self.class_of(owner)}.' if owner is not self.m else '') + f'{name}()'

    def declare(self, name, t, value):
        if isinstance(t, Arr):
            self.m.fail(self.at, 'local arrays')
        return f'{self.jtype(t)} {name} = {self.bare(value)};'

    profile = False  # the profiling mode (ADR 6): each public function timed through LogicRuntime

    def function_text(self, fn, params, ret, body, doc):
        head = ['/** ' + ' '.join((doc or '').split()) + ' */'] if doc else []
        sig = f'static {self.jtype(ret)} {fn.name}({", ".join(f"{self.jtype(t)} {n}" for n, t in params)}) {{'
        if self.profile and not fn.name.startswith('_'):
            slot = f'PROFILE_{fn.name}'
            self.profiled.append((slot, fn.name))
            body = [f'final long profiled = {RUNTIME_JAVA}.enter();', 'try {', *self.indent(body),
                    f'}} finally {{ {RUNTIME_JAVA}.exit({slot}, profiled); }}']
        return [*head, sig, *self.indent(body), '}']

    def field(self, owner, name, t, node):
        if isinstance(t, Arr):
            dims = ''.join(f'[{d}]' for d in t.dims)
            elem = self.jtype(t.elem)
            if self.struct_fields(t.elem) is not None:
                if len(t.dims) != 1:
                    self.m.fail(node, 'struct arrays have one dimension')
                return (f'final {elem}[] {name} = new {elem}[{t.dims[0]}];\n'
                        f'{{ for (int i = 0; i < {t.dims[0]}; i++) {name}[i] = new {elem}(); }}')
            if t.elem == STR:
                if len(t.dims) != 1:
                    self.m.fail(node, 'str arrays have one dimension')
                return (f'final String[] {name} = new String[{t.dims[0]}];\n'
                        f'{{ java.util.Arrays.fill({name}, ""); }}')
            return f'final {self.jtype(t)} {name} = new {elem}{dims};'
        if self.struct_fields(t) is not None:
            return f'final {self.jtype(t)} {name} = new {self.jtype(t)}();'
        return f'{self.jtype(t)} {name} = {self.default(owner, node, t)};'

    def emit(self, notice, package, cls):
        m = self.m
        self.profiled = []
        functions = [self.function(fn) for fn in m.functions.values()]
        out = [f'// {notice}'] + ([f'package {package};', ''] if package else [])
        out += (['import java.util.function.IntUnaryOperator;', ''] if m.externs else [])
        out += [f'final class {cls} {{', f'    private {cls}() {{}}']
        if m.externs:
            out.append('')
        for name in m.externs:
            out.append('    /** The host sets it before the first call. */')
            out.append(f'    static IntUnaryOperator {name} = n -> {{ throw new IllegalStateException("{cls}.{name}: '
                       'the host binds it"); };')
        out.append('')
        for name, (t, v) in m.constants.items():
            out.append(f'    static final {self.jtype(t)} {name} = {self.constant(name, t, v)};')
        for slot, name in self.profiled:
            out.append(f'    private static final int {slot} = {RUNTIME_JAVA}.slot("{cls}.{name}");')
        for name, fields in m.structs.items():
            body = []
            for f, t, d in fields:
                body += self.field(m, f, t, d).split('\n')
            out += ['', f'    static final class {name} {{', *self.indent(self.indent(body)), '    }']
        for fn in functions:
            out += ['', *self.indent(fn)]
        return '\n'.join(out + ['}', ''])


def runtime_cpp(notice):
    """logic_runtime.h: the helpers every module's C++ calls, and the fp-contract switch around each module."""
    out = [f'// {notice}', '#pragma once', '', '#include <algorithm>', '#include <string>', '#include <string_view>', '',
           *FP_CONTRACT, '', f'namespace {RUNTIME_CPP} {{', '']
    for lines in CPP_HELPERS.values():
        out += lines
    return '\n'.join(out + ['', f'}}  // namespace {RUNTIME_CPP}', ''])


# The profiling mode's counters (ADR 6), in LogicRuntime.java: per public function on the profiled thread, its calls,
# its time including what it calls (`inclusive`, nested calls too), and for the outermost logic calls alone their
# number, time and longest: the outermost times add up to the logic's share without counting a call twice. The host
# sets `thread` and reads report().
JAVA_PROFILE = [
    'static Thread thread;  // the thread profiled; calls on others are not counted',
    'private static int depth, count;',
    'private static String[] names = new String[1024];',
    'private static final long[] calls = new long[1024], outer = new long[1024], nanos = new long[1024], longest = new long[1024],',
    '    inclusive = new long[1024];',
    'static int slot(String name) { names[count] = name; return count++; }',
    'static long enter() {',
    '    if (Thread.currentThread() != thread) return -2;',
    '    long now = System.nanoTime();',
    '    return depth++ == 0 ? now : -now - 3;  // -3 and below: a nested call, started at -(value + 3)',
    '}',
    'static void exit(int slot, long started) {',
    '    if (started == -2) return;',
    '    depth--;',
    '    calls[slot]++;',
    '    long took = System.nanoTime() - (started < 0 ? -started - 3 : started);',
    '    inclusive[slot] += took;',
    '    if (started < 0) return;',
    '    outer[slot]++;',
    '    nanos[slot] += took;',
    '    if (took > longest[slot]) longest[slot] = took;',
    '}',
    '/** One line per function called since the last report: name, calls, outermost calls, their total and longest us,',
    '    and the inclusive us of every call. */',
    'static String report() {',
    '    StringBuilder out = new StringBuilder();',
    '    for (int i = 0; i < count; i++) {',
    '        if (calls[i] == 0) continue;',
    '        out.append(names[i]).append(\' \').append(calls[i]).append(\' \').append(outer[i]).append(\' \')',
    '           .append(nanos[i] / 1000).append(\' \').append(longest[i] / 1000).append(\' \')',
    '           .append(inclusive[i] / 1000).append(\'\\n\');',
    '        calls[i] = outer[i] = nanos[i] = longest[i] = inclusive[i] = 0;',
    '    }',
    '    return out.toString();',
    '}',
]


def runtime_java(notice, package, profile=False):
    """LogicRuntime.java: the helpers every module's Java calls, and in the profiling mode its counters."""
    out = [f'// {notice}'] + ([f'package {package};', ''] if package else [])
    out += [f'final class {RUNTIME_JAVA} {{', f'    private {RUNTIME_JAVA}() {{}}']
    for lines in [*JAVA_HELPERS.values(), *([JAVA_PROFILE] if profile else [])]:
        out += ['', *Emitter.indent(lines)]
    return '\n'.join(out + ['}', ''])


def cpp(module, notice):
    return Cpp(Module(module) if not isinstance(module, Module) else module).emit(notice)


def java(module, notice, package, cls=None, profile=False):
    m = Module(module) if not isinstance(module, Module) else module
    emitter = Java(m)
    emitter.profile = profile
    return emitter.emit(notice, package, cls or emitter.class_of(m))


def main(argv=None):
    """`python -m logic.transpile OUTDIR --package P --by "panel/build.sh"`: every logic module, as Java. The
    firmware's C++ is written by tools/lay_out_panes.py (build.py) into generated/logic/."""
    import argparse
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument('outdir', type=Path)
    parser.add_argument('--package')
    parser.add_argument('--by', default='tools/logic/transpile.py')
    parser.add_argument('--profile', action='store_true', help='time each public function (ADR 6)')
    args = parser.parse_args(argv)
    args.outdir.mkdir(parents=True, exist_ok=True)
    for module in modules():
        notice = f'Generated by {args.by} from Tab5 tools/logic/{short_name(module)}.py: do not edit.'
        (args.outdir / f'{class_name(module)}.java').write_text(java(module, notice, args.package, profile=args.profile))
    notice = f'Generated by {args.by} from Tab5 tools/logic/transpile.py: do not edit.'
    (args.outdir / f'{RUNTIME_JAVA}.java').write_text(runtime_java(notice, args.package, args.profile))


if __name__ == '__main__':
    main()
