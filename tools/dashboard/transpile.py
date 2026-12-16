"""Turns a logic module written in the subset (subset.py) into C++ for the firmware and Java for the Android panel.

The module is imported, so its constants come out as their values; its functions and structs are read from the
source with `ast` and type-checked on the way. Anything outside the subset is an error naming the line.

    cpp(module, notice)                 -> a header: namespace <module name> { ... }
    java(module, notice, package, cls)  -> a source file: final class <cls> { ... }

Names stay as written, so a function reads the same in Python, C++ and Java. @extern functions are declared, not
defined: in C++ the host defines `int <namespace>::rnd(int n)`; in Java it sets the static IntUnaryOperator `rnd`.
"""
import ast
import importlib
import inspect

INT, FLOAT, BOOL, VOID, STR = 'int', 'float', 'bool', 'void', 'str'
NUMERIC = (INT, FLOAT)
MATH = {'sin', 'cos', 'sqrt', 'floor', 'hypot'}


class SubsetError(ValueError):
    pass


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
        self.name = module.__name__.rsplit('.', 1)[-1]
        self.tree = ast.parse(inspect.getsource(module))
        self.imports = {}   # alias -> Module, for cross-module calls
        self.constants = {}  # name -> (type, value)
        self.structs = {}    # name -> [(field, type, default ast)]
        self.functions = {}  # name -> ast.FunctionDef
        self.externs = {}    # name -> (params, ret)
        self._read()

    def fail(self, node, why):
        raise SubsetError(f'{self.py.__file__}:{getattr(node, "lineno", "?")}: {why}')

    def type_of(self, ann):
        """An annotation: int, float, bool, None, a struct, or Array[elem, dim, ...]."""
        if isinstance(ann, ast.Constant) and ann.value is None:
            return VOID
        if isinstance(ann, ast.Name):
            if ann.id in (INT, FLOAT, BOOL, STR):
                return ann.id
            if ann.id in self.structs or self._struct_node(ann.id):
                return ann.id
        if isinstance(ann, ast.Attribute) and isinstance(ann.value, ast.Name) and ann.value.id in self.imports \
                and ann.attr in self.imports[ann.value.id].structs:
            return ann.attr
        if isinstance(ann, ast.Subscript) and isinstance(ann.value, ast.Name) and ann.value.id == 'Array':
            parts = ann.slice.elts if isinstance(ann.slice, ast.Tuple) else [ann.slice]
            elem = self.type_of(parts[0])
            dims = [eval(compile(ast.Expression(d), '<dim>', 'eval'), vars(self.py)) for d in parts[1:]]
            if not dims or not all(isinstance(d, int) and d > 0 for d in dims):
                self.fail(ann, 'an Array needs positive whole dimensions')
            return Arr(elem, dims)
        self.fail(ann, f'not a subset type: {ast.unparse(ann)}')

    def _struct_node(self, name):
        return any(isinstance(n, ast.ClassDef) and n.name == name for n in self.tree.body)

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
                fields = []
                for item in node.body:
                    if isinstance(item, ast.Expr) and isinstance(item.value, ast.Constant):
                        continue
                    if not isinstance(item, ast.AnnAssign) or item.value is None:
                        self.fail(item, f'struct {node.name}: fields are `name: type = default`')
                    fields.append((item.target.id, item.annotation, item.value))
                self.structs[node.name] = fields
            elif isinstance(node, (ast.Assign, ast.AnnAssign)) and all(
                    isinstance(t, ast.Name) and t.id.startswith('_')
                    for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
                    for t in (target.elts if isinstance(target, ast.Tuple) else [target])):
                continue  # Python only: works a constant out
            elif isinstance(node, ast.AnnAssign):
                name = node.target.id
                self.constants[name] = (node.annotation, getattr(self.py, name))
            elif isinstance(node, ast.FunctionDef) and node.name.startswith('_'):
                continue  # Python only: works the constants out
            elif isinstance(node, ast.FunctionDef):
                if any(isinstance(d, ast.Name) and d.id == 'extern' for d in node.decorator_list):
                    self.externs[node.name] = node
                else:
                    self.functions[node.name] = node
            else:
                self.fail(node, f'not in the subset at module level: {type(node).__name__}')
        # Resolve types now that every struct name is known.
        self.structs = {n: [(f, self.type_of(a), d) for f, a, d in fields] for n, fields in self.structs.items()}
        self.constants = {n: (self.type_of(a), v) for n, (a, v) in self.constants.items()}
        for name, value in vars(self.py).items():  # imported externs (`from .subset import rnd`) and logic modules
            if getattr(value, '__extern__', False) and name not in self.externs:
                self.externs[name] = ast.parse(inspect.getsource(value)).body[0]
            if inspect.ismodule(value) and _is_logic(value):
                self.imports[name] = Module(value)


def _root(node):
    """The name an attribute or index path starts from: `f` for f.bursts[i].age."""
    while isinstance(node, (ast.Attribute, ast.Subscript)):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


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
            callee_owner, callee = None, None
            if isinstance(node.func, ast.Name) and node.func.id in owner.functions:
                callee_owner, callee = owner, owner.functions[node.func.id]
            elif isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) \
                    and node.func.value.id in owner.imports:
                other = owner.imports[node.func.value.id]
                if node.func.attr in other.functions:
                    callee_owner, callee = other, other.functions[node.func.attr]
            if callee is not None:
                changed = mutated(callee_owner, callee, seen)
                for p, arg in zip(callee.args.args, node.args):
                    if p.arg in changed and alias.get(_root(arg)) in params:
                        out.add(alias[_root(arg)])
    return out


def _is_logic(module):
    """A module in the subset: its name ends in _logic."""
    return getattr(module, '__name__', '').endswith('_logic')


# ------------------------------------------------------------------ a backend
class Emitter:
    """What the two languages share: walking functions, typing expressions. Subclasses spell them."""

    def __init__(self, m: Module):
        self.m = m
        self.scopes = []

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
                return str(node.value), INT
            if isinstance(node.value, float):
                return self.float_lit(node.value), FLOAT
            if isinstance(node.value, str):
                return self.str_lit(node.value), STR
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
                return f'(-{text})', t
            if isinstance(node.op, ast.Not):
                self.need(node, t, BOOL)
                return f'(!{text})', BOOL
            m.fail(node, 'unary operator')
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
                m.fail(node, 'comparison')
            if ta == tb == STR:
                if type(node.ops[0]) not in (ast.Eq, ast.NotEq):
                    m.fail(node, 'strings compare for equality only')
                return self.str_equal(a, b, isinstance(node.ops[0], ast.Eq)), BOOL
            if not ({ta, tb} <= set(NUMERIC) or ta == tb == BOOL):
                m.fail(node, f'comparing {ta} with {tb}')
            return f'({a} {ops[type(node.ops[0])]} {b})', BOOL
        if isinstance(node, ast.IfExp):
            c, tc = self.expr(node.test)
            self.need(node, tc, BOOL)
            (a, ta), (b, tb) = self.expr(node.body), self.expr(node.orelse)
            t = self.unify(node, ta, tb)
            return f'({c} ? {self.cast(a, ta, t)} : {self.cast(b, tb, t)})', t
        if isinstance(node, ast.Call):
            return self.call(node)
        m.fail(node, f'not in the subset: {type(node).__name__}')

    def need(self, node, got, want):
        if got != want:
            self.m.fail(node, f'wanted {want}, got {got}')

    def unify(self, node, a, b):
        if a == b:
            return a
        if {a, b} == {INT, FLOAT}:
            return FLOAT
        self.m.fail(node, f'mixing {a} and {b}')

    def owner_of(self, t):
        for owner in [self.m, *self.m.imports.values()]:
            if isinstance(t, str) and t in owner.structs:
                return owner
        return None

    def struct_fields(self, t):
        for owner in [self.m, *self.m.imports.values()]:
            if isinstance(t, str) and t in owner.structs:
                return {f: ft for f, ft, _ in owner.structs[t]}
        return None

    def binop(self, node):
        (a, ta), (b, tb) = self.expr(node.left), self.expr(node.right)
        op = node.op
        if isinstance(op, (ast.BitOr, ast.BitAnd)):
            if ta != INT or tb != INT:
                self.m.fail(node, 'bit operations on ints')
            return f'({a} {"|" if isinstance(op, ast.BitOr) else "&"} {b})', INT
        if ta not in NUMERIC or tb not in NUMERIC:
            self.m.fail(node, f'arithmetic on {ta} and {tb}')
        t = FLOAT if FLOAT in (ta, tb) else INT
        if isinstance(op, ast.Div):  # always true division
            return f'({self.cast(a, ta, FLOAT)} / {self.cast(b, tb, FLOAT)})', FLOAT
        if isinstance(op, (ast.FloorDiv, ast.Mod)):
            if t != INT:
                self.m.fail(node, '// and % on ints only')
            return self.floor_op('div' if isinstance(op, ast.FloorDiv) else 'mod', a, b), INT
        sym = {ast.Add: '+', ast.Sub: '-', ast.Mult: '*'}.get(type(op))
        if sym is None:
            self.m.fail(node, 'operator')
        return f'({a} {sym} {b})', t

    def call(self, node):
        m = self.m
        f = node.func
        args = [self.expr(a) for a in node.args]
        if node.keywords:
            m.fail(node, 'keyword arguments')
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == 'math':
            if f.attr not in MATH:
                m.fail(node, f'math.{f.attr}')
            return self.math(f.attr, [self.cast(a, t, FLOAT) for a, t in args]), FLOAT
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in m.imports:
            other = m.imports[f.value.id]
            if f.attr in other.structs:
                return self.construct(other, f.attr), f.attr
            fn = other.functions.get(f.attr)
            if fn is None:
                m.fail(node, f'{f.value.id}.{f.attr}: not a function')
            return self.invoke(node, other, fn, args)
        if not isinstance(f, ast.Name):
            m.fail(node, 'calling something that is not a name')
        name = f.id
        if name == 'int':
            return self.to_int(args[0][0], args[0][1]), INT
        if name == 'float':
            return self.cast(args[0][0], args[0][1], FLOAT, force=True), FLOAT
        if name == 'abs':
            return self.builtin('abs', [args[0][0]], args[0][1]), args[0][1]
        if name in ('min', 'max'):
            t = self.unify(node, args[0][1], args[1][1])
            return self.builtin(name, [self.cast(a, ta, t) for a, ta in args], t), t
        if name in m.structs:
            return self.construct(m, name), name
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
                a = self.cast(a, INT, FLOAT)
            elif pt != ta:
                self.m.fail(node, f'{fn.name}({p.arg}): wanted {pt}, got {ta}')
            texts.append(a)
        target = fn.name if owner is self.m else self.qualified(owner, fn.name)
        return f'{target}({", ".join(texts)})', owner.type_of(fn.returns)

    # -- statements
    def function(self, fn):
        m = self.m
        params = [(p.arg, m.type_of(p.annotation)) for p in fn.args.args]
        if fn.args.vararg or fn.args.kwarg or fn.args.defaults:
            m.fail(fn, 'only plain parameters')
        self.ret = m.type_of(fn.returns)
        self.changed = mutated(m, fn)
        self.scopes = [dict(params)]
        body = self.block(fn.body)
        doc = ast.get_docstring(fn)
        return self.function_text(fn.name, params, self.ret, body, doc)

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
        if isinstance(st, ast.AnnAssign):
            name = st.target.id
            t = m.type_of(st.annotation)
            text, vt = self.expr(st.value)
            self.assignable(st, vt, t)
            self.scopes[-1][name] = t
            return [self.declare(name, t, self.cast(text, vt, t))]
        if isinstance(st, ast.Assign):
            if len(st.targets) != 1:
                m.fail(st, 'one target per assignment')
            target, tt = self.expr(st.targets[0])
            text, vt = self.expr(st.value)
            if isinstance(tt, Arr) or self.struct_fields(tt) is not None:
                m.fail(st, 'assigning a whole struct or array')
            self.assignable(st, vt, tt)
            return [f'{target} = {self.cast(text, vt, tt)};']
        if isinstance(st, ast.AugAssign):
            target, tt = self.expr(st.target)
            text, vt = self.expr(st.value)
            sym = {ast.Add: '+=', ast.Sub: '-=', ast.Mult: '*=', ast.BitOr: '|=', ast.BitAnd: '&='}.get(type(st.op))
            if sym is None:
                m.fail(st, 'augmented operator')
            self.assignable(st, FLOAT if vt == FLOAT else vt, tt)
            return [f'{target} {sym} {self.cast(text, vt, tt)};']
        if isinstance(st, ast.If):
            c, tc = self.expr(st.test)
            self.need(st, tc, BOOL)
            out = [f'if ({self.bare(c)}) {{', *self.indent(self.block(st.body))]
            rest = st.orelse
            while len(rest) == 1 and isinstance(rest[0], ast.If):
                c, tc = self.expr(rest[0].test)
                self.need(rest[0], tc, BOOL)
                out += [f'}} else if ({self.bare(c)}) {{', *self.indent(self.block(rest[0].body))]
                rest = rest[0].orelse
            if rest:
                out += ['} else {', *self.indent(self.block(rest))]
            return out + ['}']
        if isinstance(st, ast.For):
            call = st.iter
            if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == 'range'
                    and 1 <= len(call.args) <= 3 and isinstance(st.target, ast.Name)) or st.orelse:
                m.fail(st, 'loops are `for i in range(...)`')
            step = 1
            if len(call.args) == 3:
                if not (isinstance(call.args[2], ast.Constant) and isinstance(call.args[2].value, int)
                        and call.args[2].value > 0):
                    m.fail(st, 'a range step is a positive whole constant')
                step = call.args[2].value
            bounds = [self.expr(a) for a in call.args[:2]]
            if any(t != INT for _, t in bounds):
                m.fail(st, 'range over ints')
            lo, hi = ('0', bounds[0][0]) if len(bounds) == 1 else (bounds[0][0], bounds[1][0])
            i = st.target.id
            self.scopes.append({i: INT})
            body = self.block(st.body)
            self.scopes.pop()
            advance = f'{i}++' if step == 1 else f'{i} += {step}'
            return [f'for (int {i} = {self.bare(lo)}; {i} < {self.bare(hi)}; {advance}) {{', *self.indent(body), '}']
        if isinstance(st, ast.While):
            c, tc = self.expr(st.test)
            self.need(st, tc, BOOL)
            if st.orelse:
                m.fail(st, 'while ... else')
            return [f'while ({self.bare(c)}) {{', *self.indent(self.block(st.body)), '}']
        if isinstance(st, ast.Return):
            if st.value is None:
                return ['return;']
            text, t = self.expr(st.value)
            self.assignable(st, t, self.ret)
            return [f'return {self.bare(self.cast(text, t, self.ret))};']
        if isinstance(st, ast.Break):
            return ['break;']
        if isinstance(st, ast.Continue):
            return ['continue;']
        if isinstance(st, ast.Expr) and isinstance(st.value, ast.Call):
            return [self.bare(self.expr(st.value)[0]) + ';']
        if isinstance(st, ast.Pass):
            return []
        m.fail(st, f'not in the subset: {type(st).__name__}')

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

    def cast(self, text, got, want, force=False):
        if got == INT and want == FLOAT:
            return self.to_float(text)
        if force and got == FLOAT:
            return text
        return text

    @staticmethod
    def str_lit(value):
        if not all(32 <= ord(ch) < 127 for ch in value) or '"' in value or '\\' in value:
            raise SubsetError(f'strings are plain ASCII without quotes: {value!r}')
        return f'"{value}"'

    @staticmethod
    def float_lit(value):
        text = repr(float(value))
        return (text if 'e' in text or '.' in text else text + '.0') + 'f'

    # -- values
    def value(self, v, t):
        if isinstance(t, Arr):
            items = [self.value(x, t.inner()) for x in v]
            return self.array_lit(items)
        if t == BOOL:
            return self.bool_lit(bool(v))
        if t == INT:
            if not isinstance(v, int):
                raise SubsetError(f'constant {v!r} is not an int')
            return str(v)
        if t == FLOAT:
            return self.float_lit(v)
        if t == STR:
            return self.str_lit(v)
        raise SubsetError(f'no literal for {t}')

    def default(self, owner, node, t):
        """A struct field's default: a literal, `array(N)` (zeros) or `array(N, Struct)`."""
        if isinstance(t, Arr):
            return None  # zero-filled or default-constructed by the language
        v = eval(compile(ast.Expression(node), '<default>', 'eval'), vars(owner.py))
        return self.value(v, t)


# ------------------------------------------------------------------ C++
class Cpp(Emitter):
    def bool_lit(self, v):
        return 'true' if v else 'false'

    def str_equal(self, a, b, equal):
        return f'(std::string({a}) {"==" if equal else "!="} {b})'

    def ctype(self, t):
        if t == STR:
            return 'const char *'
        owner = self.owner_of(t)
        if owner is not None and owner is not self.m:
            return f'{owner.name}::{t}'
        return {INT: 'int', FLOAT: 'float', BOOL: 'bool', VOID: 'void'}.get(t, t)

    def to_float(self, text):
        return f'static_cast<float>({self.bare(text)})'

    def to_int(self, text, t):
        return f'static_cast<int>({self.bare(text)})' if t == FLOAT else text

    def floor_op(self, kind, a, b):
        return f'floor{kind}({self.bare(a)}, {self.bare(b)})'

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

    def array_lit(self, items):
        return '{' + ', '.join(items) + '}'

    def declare(self, name, t, value):
        if self.struct_fields(t) is not None and not value.endswith('{}'):
            return f'auto &{name} = {self.bare(value)};'  # a struct by reference, const if what it refers to is
        if isinstance(t, Arr):
            self.m.fail(None, 'local arrays')
        return f'{self.ctype(t)} {name} = {self.bare(value)};'

    def param(self, name, t):
        if isinstance(t, Arr):
            self.m.fail(None, 'array parameters')
        if t == STR:
            return f'const std::string &{name}'
        if self.struct_fields(t) is None:
            return f'{self.ctype(t)} {name}'
        return f'{self.ctype(t)} &{name}' if name in self.changed else f'const {self.ctype(t)} &{name}'

    def function_text(self, name, params, ret, body, doc):
        head = [f'// {line}' for line in (doc or '').splitlines()]
        sig = f'inline {self.ctype(ret)} {name}({", ".join(self.param(n, t) for n, t in params)}) {{'
        return [*head, sig, *self.indent(body), '}']

    def field(self, owner, name, t, node):
        if isinstance(t, Arr):
            dims = ''.join(f'[{d}]' for d in t.dims)
            return f'{self.ctype(t.elem)} {name}{dims}{{}};'
        if self.struct_fields(t) is not None:
            return f'{self.ctype(t)} {name}{{}};'
        return f'{self.ctype(t)} {name}{{{self.default(owner, node, t)}}};'

    def emit(self, notice):
        m = self.m
        out = [f'// {notice}', '#pragma once', '', '#include <cmath>', '#include <algorithm>', '#include <string>', '',
               f'namespace {m.name} {{', '']
        for name, fn in m.externs.items():
            params = ', '.join(f'{self.ctype(m.type_of(p.annotation))} {p.arg}' for p in fn.args.args)
            out.append(f'inline {self.ctype(m.type_of(fn.returns))} {name}({params});  // the host defines it, inline')
        out += ['inline int floordiv(int a, int b) { const int q = a / b; return (a % b != 0 && (a < 0) != (b < 0)) ? q - 1 : q; }',
                'inline int floormod(int a, int b) { const int r = a % b; return (r != 0 && (r < 0) != (b < 0)) ? r + b : r; }', '']
        for name, (t, v) in m.constants.items():
            if isinstance(t, Arr):
                dims = ''.join(f'[{d}]' for d in t.dims)
                elem = 'const char *const' if t.elem == STR else self.ctype(t.elem)
                out.append(f'inline constexpr {elem} {name}{dims} = {self.value(v, t)};')
            else:
                out.append(f'inline constexpr {self.ctype(t)} {name} = {self.value(v, t)};')
        for name, fields in m.structs.items():
            out += ['', f'struct {name} {{', *self.indent([self.field(m, f, t, d) for f, t, d in fields]), '};']
        bodies = [self.function(fn) for fn in m.functions.values()]
        out += ['', '// Each function, declared first: they call each other in any order.']
        out += [self.prototype(fn) for fn in m.functions.values()]
        for body in bodies:
            out += ['', *body]
        return '\n'.join(out + ['', f'}}  // namespace {m.name}', ''])

    def prototype(self, fn):
        m = self.m
        self.changed = mutated(m, fn)
        params = [(p.arg, m.type_of(p.annotation)) for p in fn.args.args]
        return f'inline {self.ctype(m.type_of(fn.returns))} {fn.name}({", ".join(self.param(n, t) for n, t in params)});'


# ------------------------------------------------------------------ Java
class Java(Emitter):
    def bool_lit(self, v):
        return 'true' if v else 'false'

    def str_equal(self, a, b, equal):
        return f'({"" if equal else "!"}{a}.equals({b}))'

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
        return ''.join(part.capitalize() for part in owner.name.split('_'))

    def construct(self, owner, name):
        return 'new ' + (f'{self.class_of(owner)}.' if owner is not self.m else '') + f'{name}()'

    def array_lit(self, items):
        return '{' + ', '.join(items) + '}'

    def declare(self, name, t, value):
        if isinstance(t, Arr):
            self.m.fail(None, 'local arrays')
        return f'{self.jtype(t)} {name} = {self.bare(value)};'

    def function_text(self, name, params, ret, body, doc):
        head = ['/** ' + ' '.join((doc or '').split()) + ' */'] if doc else []
        sig = f'static {self.jtype(ret)} {name}({", ".join(f"{self.jtype(t)} {n}" for n, t in params)}) {{'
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
            return f'final {self.jtype(t)} {name} = new {elem}{dims};'
        if self.struct_fields(t) is not None:
            return f'final {self.jtype(t)} {name} = new {self.jtype(t)}();'
        return f'{self.jtype(t)} {name} = {self.default(owner, node, t)};'

    def emit(self, notice, package, cls):
        m = self.m
        out = [f'// {notice}'] + ([f'package {package};', ''] if package else [])
        out += ['import java.util.function.IntUnaryOperator;', '', f'final class {cls} {{',
                f'    private {cls}() {{}}', '']
        for name, fn in m.externs.items():
            if [m.type_of(p.annotation) for p in fn.args.args] != [INT] or m.type_of(fn.returns) != INT:
                m.fail(fn, 'an extern is int -> int in Java')
            out.append('    /** The host sets it before the first call. */')
            out.append(f'    static IntUnaryOperator {name};')
        out.append('')
        for name, (t, v) in m.constants.items():
            out.append(f'    static final {self.jtype(t)} {name} = {self.value(v, t)};')
        for name, fields in m.structs.items():
            body = []
            for f, t, d in fields:
                body += self.field(m, f, t, d).split('\n')
            out += ['', f'    static final class {name} {{', *self.indent(self.indent(body)), '    }']
        for fn in m.functions.values():
            out += ['', *self.indent(self.function(fn))]
        return '\n'.join(out + ['}', ''])


def load(name):
    return Module(importlib.import_module(name))


def cpp(module, notice):
    return Cpp(Module(module) if not isinstance(module, Module) else module).emit(notice)


def java(module, notice, package, cls=None):
    m = Module(module) if not isinstance(module, Module) else module
    emitter = Java(m)
    return emitter.emit(notice, package, cls or emitter.class_of(m))
