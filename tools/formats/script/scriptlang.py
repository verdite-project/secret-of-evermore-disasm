"""The language of the event scripts: bytes <-> commands <-> text. The commands themselves stand in commands.txt.

A decoded command is a Command: address, number, arguments, address of the next one. Arguments, by the type of the parameter:

    expr object addr        a tree
    exprs0 args             a list of trees
    byte word tile money    a number                        text kind kind8     the number of the text, of the kind of object
    flagS ... varL.u16      ("var", type, offset)           jump16 far near8 num8 script ...   ("to", kind, value)

A tree is ("num", n), ("var", type, offset), ("val", name), ("fn", name, tree), ("pre", sign, tree) or ("bin", sign, left, right).
Addresses of scripts are linear: 0 is 92:8000, the next bank's upper half follows at $8000.
"""
import collections
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SAVED, TEMPORARY = 0x2258, 0x2834                # work RAM: ScriptSavedVars, ScriptTempVars
PLACE = {"S": SAVED, "T": TEMPORARY, "L": None}
LETTERS = {"S": "saved", "T": "temporary", "L": "script"}

Param = collections.namedtuple("Param", "name type group", defaults=("",))        # group: of names for its numbers, constants.txt
Spec = collections.namedtuple("Spec", "number name params flags text")
Operation = collections.namedtuple("Operation", "number kind what text")
Command = collections.namedtuple("Command", "at number args next")


class ScriptError(Exception):
    pass


# --------------------------------------------------------------------------------------------------------------------
# commands.txt

TYPES = {"expr", "object", "addr", "exprs0", "byte", "word", "tile", "text", "money", "kind", "kind8", "script", "jump16", "jump8",
         "far", "num8", "num16", "near8", "near16", "args", "flagS", "flagT", "flagL"} | {
             "var%s.%s" % (p, w) for p in "STL" for w in ("s8", "u8", "s16", "u16")}
FLAGS = {"end", "jump", "turn", "none", "twin"}


def load(path=os.path.join(HERE, "commands.txt")):
    """({number: Spec}, {number: Operation}) of commands.txt."""
    specs, ops = {}, {}
    for n, line in enumerate(open(path, encoding="utf-8"), 1):
        line = line.rstrip("\n")
        if not line.strip() or line.startswith("#"):
            continue

        def bad(why):
            raise ScriptError("%s:%d: %s" % (os.path.basename(path), n, why))
        m = re.match(r"expr ([0-9A-F]{2})(?:-([0-9A-F]{2}))?\s+(.*?)(?:\s{2,}\|\s*(.*))?$", line)
        if m:
            first, last = int(m[1], 16), int(m[2] or m[1], 16)
            t = m[3].split()
            for i in range(first, last + 1):
                if i in ops:
                    bad("operation %02X twice" % i)
                what = t[1] if len(t) > 1 else None
                if t[0] == "literal" and not what[0].isalpha():
                    what = int(what) + i - first
                ops[i] = Operation(i, t[0], what, m[4] or "")
            continue
        m = re.match(r"([0-9A-F]{2}(?:,[0-9A-F]{2})*)\s+(\S+)([^;|]*)(?:;([^|]*))?\|\s*(.*)$", line)
        if m is None:
            bad("cannot read this line")
        params = [Param(*p.split(":")) for p in m[3].split()]
        flags = frozenset((m[4] or "").split())
        for p in params:
            if p.type not in TYPES:
                bad("unknown type %s" % p.type)
        if flags - FLAGS:
            bad("unknown flag")
        for x in m[1].split(","):
            x = int(x, 16)
            if x in specs:
                bad("command %02X twice" % x)
            specs[x] = Spec(x, m[2], params, flags, m[5])
    return specs, ops


SPECS, OPS = load()
BY_NAME = collections.defaultdict(list)
for _s in SPECS.values():
    if "none" not in _s.flags:
        BY_NAME[_s.name].append(_s)
LITERALS = {o.what: o.number for o in OPS.values() if o.kind == "literal" and isinstance(o.what, int)}
WIDE = {o.what: o.number for o in OPS.values() if o.kind == "literal" and isinstance(o.what, str)}
VARIABLES = {o.what: o.number for o in OPS.values() if o.kind == "variable"}
VALUES = {o.what: o.number for o in OPS.values() if o.kind == "value"}
FUNCTIONS = {o.what: o.number for o in OPS.values() if o.kind == "function"}
PREFIX = {o.what: o.number for o in OPS.values() if o.kind == "prefix"}
BINARY = {o.what: o.number for o in OPS.values() if o.kind == "binary"}
PUSH = next(o.number for o in OPS.values() if o.kind == "push")
LEVELS = [["||"], ["&&"], ["|"], ["^"], ["&"], ["==", "!="], ["<", ">", "<=", ">="], ["<<", ">>"], ["+", "-"], ["*", "/"]]
LEVEL = {sign: i for i, row in enumerate(LEVELS) for sign in row}
JUMPS = {"jump": 1, "jump_if": 1, "jump_unless": 1}
SIZES = {"byte": 1, "tile": 1, "word": 2, "money": 3, "text": 2, "kind": 2, "kind8": 1}
FACTOR = {"text": 3, "kind": 2}
TARGETS = {"jump16": 2, "jump8": 1, "far": 3, "num8": 1, "num16": 2, "near8": 1, "near16": 2, "script": 2}


def is_expression(kind):
    return kind in ("expr", "object", "addr")


# --------------------------------------------------------------------------------------------------------------------
# bytes -> commands

def number(data, p, size):
    if p + size > len(data):
        raise ScriptError("the script runs out of its bank at $%X" % p)
    return int.from_bytes(data[p:p + size], "little")


def decode_expression(data, p):
    """The tree at p, and the address behind it."""
    stack, value = [], None
    while True:
        byte = number(data, p, 1)
        op = OPS.get(byte & 0x7F)
        p += 1
        if op is None or op.kind == "-":
            raise ScriptError("no operation %02X (at $%X)" % (byte & 0x7F, p - 1))
        if op.kind in ("literal", "variable", "value"):
            if value is not None:
                raise ScriptError("a value is lost at $%X" % (p - 1))
            if op.kind == "value":
                value = ("val", op.what)
            elif op.kind == "variable":
                size = 1 if op.what[4 if op.what.startswith("flag") else 3] == "L" else 2
                value = ("var", op.what, number(data, p, size))
                p += size
            elif isinstance(op.what, int):
                value = ("num", op.what)
            else:
                size = 1 if op.what.endswith("8") else 2
                n = number(data, p, size)
                if op.what[0] == "s" and n >> 8 * size - 1:
                    n -= 1 << 8 * size
                value = ("num", n)
                p += size
        elif value is None:
            raise ScriptError("nothing to work on at $%X" % (p - 1))
        elif op.kind == "push":
            stack.append(value)
            value = None
        elif op.kind == "binary":
            if not stack:
                raise ScriptError("no left side at $%X" % (p - 1))
            value = ("bin", op.what, stack.pop(), value)
        else:
            value = ({"function": "fn", "prefix": "pre"}[op.kind], op.what, value)
        if byte & 0x80:
            if stack or value is None:
                raise ScriptError("the expression that ends at $%X is not complete" % (p - 1))
            return value, p


def decode(data, at):
    """The Command at the linear address `at`."""
    n = number(data, at, 1)
    spec = SPECS.get(n)
    if spec is None or "none" in spec.flags:
        raise ScriptError("no command %02X (at $%X)" % (n, at))
    p, args = at + 1, []
    for _name, kind, _group in spec.params:
        if is_expression(kind):
            tree, p = decode_expression(data, p)
            args.append(tree)
        elif kind == "exprs0":
            trees = []
            while True:
                tree, p = decode_expression(data, p)
                if tree == ("num", 0):
                    break
                trees.append(tree)
            args.append(trees)
        elif kind == "args":
            count = number(data, p, 1)
            p += 1
            if not 1 <= count <= 10:
                raise ScriptError("%d arguments at $%X" % (count, at))
            trees = []
            for _i in range(count):
                tree, p = decode_expression(data, p)
                trees.append(tree)
            args.append(trees)
        elif kind in SIZES:
            v = number(data, p, SIZES[kind])
            p += SIZES[kind]
            if v % FACTOR.get(kind, 1):
                raise ScriptError("$%X is no number of a %s (at $%X)" % (v, kind, at))
            args.append(v // FACTOR.get(kind, 1))
        elif kind in TARGETS:
            v = number(data, p, TARGETS[kind])
            p += TARGETS[kind]
            if kind == "jump16":
                v = p + v - (0x10000 if v & 0x8000 else 0)
            elif kind in ("jump8", "near8"):
                v += at - 0x100
            elif kind == "near16":
                v += at - 0x10000
            args.append(("to", kind, v))
        else:
            size = 1 if kind.split(".")[0].endswith("L") else 2
            args.append(("var", kind, number(data, p, size)))
            p += size
    return Command(at, n, args, p)


def ends(command):
    """The command behind this one is not reached from it."""
    return bool(SPECS[command.number].flags & {"end", "jump"})


# --------------------------------------------------------------------------------------------------------------------
# commands -> bytes

def encode_expression(tree, last=True):
    out = bytearray()

    def put(n, *more):
        out.append(n)
        for v, size in more:
            out.extend((v & (1 << 8 * size) - 1).to_bytes(size, "little"))
        return len(out) - 1 - sum(size for _v, size in more)

    def walk(t):
        if t[0] == "num":
            n = t[1]
            if n in LITERALS:
                return put(LITERALS[n])
            for kind, low, high in (("s8", -128, -1), ("u8", 0, 255), ("s16", -32768, -1), ("u16", 0, 65535)):
                if low <= n <= high:
                    return put(WIDE[kind], (n, 1 if kind.endswith("8") else 2))
            raise ScriptError("%d does not fit in 16 bits" % n)
        if t[0] == "var":
            return put(VARIABLES[t[1]], (t[2], 1 if t[1].split(".")[0].endswith("L") else 2))
        if t[0] == "val":
            return put(VALUES[t[1]])
        if t[0] == "name":
            raise ScriptError("unknown name `%s`" % t[1])
        if t[0] == "bin":
            walk(t[2])
            put(PUSH)
            walk(t[3])
            return put(BINARY[t[1]])
        walk(t[2])
        return put((FUNCTIONS if t[0] == "fn" else PREFIX)[t[1]])
    end = walk(tree)
    if last:
        out[end] |= 0x80
    return bytes(out)


def encode(number_, args):
    """(bytes, [(position, kind, target)]): the command with zeros where the addresses of scripts and jumps go."""
    spec = SPECS[number_]
    out, places = bytearray([number_]), []
    if len(args) != len(spec.params):
        raise ScriptError("%s has %d parameters, not %d" % (spec.name, len(spec.params), len(args)))
    for (name, kind, _group), a in zip(spec.params, args):
        def bad(want):
            raise ScriptError("%s: %s is not %s" % (spec.name, name, want))
        if is_expression(kind):
            if not isinstance(a, tuple) or a[0] in ("to", "name"):
                bad("a value")
            out += encode_expression(a)
        elif kind in ("exprs0", "args"):
            if not isinstance(a, list):
                bad("a list")
            if kind == "args":
                if not 1 <= len(a) <= 10:
                    bad("a list of 1 to 10 values")
                out.append(len(a))
            for t in a:
                if kind == "exprs0" and t == ("num", 0):
                    bad("a list without 0, which ends it")
                out += encode_expression(t)
            if kind == "exprs0":
                out += encode_expression(("num", 0))
        elif kind in SIZES:
            v = a if isinstance(a, int) else a[1] if isinstance(a, tuple) and a[0] == "num" else bad("a number")
            v *= FACTOR.get(kind, 1)
            if not 0 <= v < 1 << 8 * SIZES[kind]:
                bad("a number that fits")
            out += v.to_bytes(SIZES[kind], "little")
        elif kind in TARGETS:
            if a[0] == "num" and kind == "script":
                out += (a[1] & 0xFFFF).to_bytes(2, "little")
                continue
            if a[0] not in ("to", "name"):
                bad("a label")
            places.append((len(out), kind, a[-1]))
            out += bytes(TARGETS[kind])
        else:
            if not isinstance(a, tuple) or a[0] != "var" or a[1] != kind:
                bad("a variable of the type %s" % kind)
            size = 1 if kind.split(".")[0].endswith("L") else 2
            if not 0 <= a[2] < 1 << 8 * size:
                bad("a variable in reach")
            out += a[2].to_bytes(size, "little")
    return bytes(out), places


# --------------------------------------------------------------------------------------------------------------------
# names (scriptnames.py reads them from db/script/)

class NoConstants:
    values = {}

    def show(self, _group, _value, _one=False):
        return None


class Names:
    """Names of variables, flags, fields of an object and numbers: here none, all numbers stand as they are."""

    def __init__(self):
        self.vars, self.back, self.fields, self.offsets, self.groups = {}, {}, {}, {}, {}
        self.constants = NoConstants()

    def of(self, _file):
        return self


def parse_variable(where, width):
    """("var", type, offset) for `2391`, `22EB.3`, `local+3`."""
    bit = 0
    if width == "flag":
        where, _dot, b = where.partition(".")
        if not re.fullmatch("[0-7]", b):
            raise ScriptError("a flag needs a bit from 0 to 7")
        bit = int(b)
    if where.startswith("local+"):
        place, offset = "L", int(where[6:].lstrip("$"), 16)
    else:
        a = int(where, 16)
        place = "T" if a >= TEMPORARY else "S"
        offset = a - PLACE[place]
        if offset < 0:
            raise ScriptError("$%04X is in front of the variables" % a)
    return ("var", "flag" + place, offset * 8 + bit) if width == "flag" else ("var", "var%s.%s" % (place, width), offset)


# --------------------------------------------------------------------------------------------------------------------
# trees -> text

def show_number(n):
    return str(n) if -1000 < n < 1000 else "$%04X" % n if n >= 0 else str(n)


def show_variable(t, names):
    if t in names.vars:
        return names.vars[t]
    kind, offset = t[1], t[2]
    flag = kind.startswith("flag")
    place = kind[4] if flag else kind[3]
    byte = offset >> 3 if flag else offset
    where = "local+$%02X" % byte if place == "L" else "$%04X" % (PLACE[place] + byte)
    if place == "S" and SAVED + byte >= TEMPORARY:
        raise ScriptError("saved variable $%X lies in the temporary ones" % byte)
    return "flag[%s.%d]" % (where, offset & 7) if flag else "%s[%s]" % (kind.split(".")[1], where)


COMPARE = {"==", "!=", "<", ">", "<=", ">="}


def group_of(t, names):
    """The group of names for the numbers a variable or value is compared with."""
    return names.groups.get(t, "") if t[0] == "var" else {"events": "event"}.get(t[1], "") if t[0] == "val" else ""


def show_tree(t, names, address=False, level=-1, group=""):
    """Text of a tree. address: it is an address, so a number added to an object is a field. group: of names for a number."""
    if t[0] == "num":
        name = names.constants.show(group, t[1], True) if group else None
        if name:
            return name
        return "$%04X" % t[1] if address and t[1] >= 256 else show_number(t[1])
    if t[0] == "var":
        return show_variable(t, names)
    if t[0] == "val":
        return t[1]
    if t[0] == "fn":
        return "%s(%s)" % (t[1], show_tree(t[2], names, t[1] in ("word", "byte")))
    if t[0] == "pre":
        inner = show_tree(t[2], names, False, len(LEVELS))
        return t[1] + ("(%s)" % inner if t[2][0] == "num" and t[1] == "-" else inner)
    mine = LEVEL[t[1]]
    compared = t[1] in COMPARE or t[1] == "&"
    left = show_tree(t[2], names, address and t[1] == "+", mine, group_of(t[3], names) if compared else "")
    if address and t[1] == "+" and t[3][0] == "num" and t[3][1] >= 0:
        right = "." + names.fields[t[3][1]] if t[3][1] in names.fields else "$%02X" % t[3][1]
    else:
        right = show_tree(t[3], names, False, mine + 1, group_of(t[2], names) if compared else "")
    s = "%s %s %s" % (left, t[1], right)
    return "(%s)" % s if mine < level else s


# --------------------------------------------------------------------------------------------------------------------
# text -> trees

TOKEN = re.compile(r"\s*(?:(\$[0-9A-Fa-f]+|\d+)|(flag|[su](?:8|16))\[\s*(\$[0-9A-Fa-f]+(?:\.\d)?|local\+\$?[0-9A-Fa-f]+(?:\.\d)?)\s*\]|"
                   r"([A-Za-z_][A-Za-z_0-9]*)|\.([A-Za-z_][A-Za-z_0-9]*)|(\|\||&&|==|!=|<=|>=|<<|>>|:=|[-+*/&|^~!<>()=,]))")


class Reader:
    """Reads the expressions of one line."""

    def __init__(self, text, names):
        self.names, self.items, p = names, [], 0
        text = text.rstrip()
        while p < len(text):
            m = TOKEN.match(text, p)
            if m is None:
                raise ScriptError("cannot read `%s`" % text[p:].strip())
            p = m.end()
            if m[1]:
                self.items.append(("num", int(m[1][1:], 16) if m[1][0] == "$" else int(m[1])))
            elif m[2]:
                self.items.append(parse_variable(m[3].lstrip("$"), m[2]))
            elif m[4]:
                self.items.append(("name", m[4]))
            elif m[5]:
                if m[5] not in names.offsets:
                    raise ScriptError("no field .%s" % m[5])
                self.items.append(("num", names.offsets[m[5]]))
            else:
                self.items.append(("sign", m[6]))
        self.p = 0

    def peek(self):
        return self.items[self.p] if self.p < len(self.items) else (None, None)

    def sign(self, s):
        if self.peek() == ("sign", s):
            self.p += 1
            return True
        return False

    def need(self, s):
        if not self.sign(s):
            raise ScriptError("`%s` is missing" % s)

    def one(self):
        kind, *rest = t = self.peek()
        self.p += 1
        if kind == "num" or kind == "var":
            return t
        if kind == "name":
            name = rest[0]
            if name in self.names.back:
                return self.names.back[name]
            if name in self.names.constants.values:
                return ("num", self.names.constants.values[name])
            if name in VALUES:
                return ("val", name)
            if name in FUNCTIONS:
                self.need("(")
                inner = self.tree()
                self.need(")")
                return ("fn", name, inner)
            return t
        if kind == "sign" and rest[0] == "(":
            inner = self.tree()
            self.need(")")
            return inner
        if kind == "sign" and rest[0] in PREFIX:
            if rest[0] == "-" and self.peek()[0] == "num":
                self.p += 1
                return ("num", -self.items[self.p - 1][1])
            return ("pre", rest[0], self.one())
        raise ScriptError("a value is missing")

    def tree(self, level=0):
        if level == len(LEVELS):
            return self.one()
        left = self.tree(level + 1)
        while self.peek()[0] == "sign" and self.peek()[1] in LEVELS[level]:
            sign = self.peek()[1]
            self.p += 1
            left = ("bin", sign, left, self.tree(level + 1))
        return left

    def trees(self, close=None):
        """A list with commas, up to the end or to `close`."""
        out = []
        if close and self.sign(close):
            return out
        while self.peek()[0] is not None:
            out.append(self.tree())
            if close and self.sign(close):
                return out
            if self.peek()[0] is not None:
                self.need(",")
        if close:
            raise ScriptError("`%s` is missing" % close)
        return out

    def done(self):
        if self.peek()[0] is not None:
            raise ScriptError("cannot read what follows `%s`" % (self.items[self.p - 1][1] if self.p else ""))


# --------------------------------------------------------------------------------------------------------------------
# commands <-> text

def fits(spec, args):
    """args, as the parameters of spec want them, or None."""
    params, out = spec.params, []
    if params and params[-1].type == "exprs0":
        args = args[:len(params) - 1] + [args[len(params) - 1:]] if len(args) >= len(params) - 1 else args
    if len(args) != len(params):
        return None
    for (_name, kind, _group), a in zip(params, args):
        if is_expression(kind):
            if has_name(a):
                return None
        elif kind in SIZES:
            a = folded(a)
            if not isinstance(a, tuple) or a[0] != "num" or not 0 <= a[1] * FACTOR.get(kind, 1) < 1 << 8 * SIZES[kind]:
                return None
            a = a[1]
        elif kind in TARGETS:
            if a[0] != "name" and not (kind == "script" and a[0] == "num"):
                return None
        elif kind not in ("args", "exprs0") and (not isinstance(a, tuple) or a[0] != "var" or a[1] != kind):
            return None
        out.append(a)
    return out


def folded(a):
    """A sum of bits, written with |, as one number."""
    if isinstance(a, tuple) and a[0] == "bin" and a[1] == "|":
        left, right = folded(a[2]), folded(a[3])
        if left[0] == right[0] == "num":
            return ("num", left[1] | right[1])
    return a


def has_name(tree):
    return tree[0] == "name" or any(has_name(t) for t in tree[1:] if isinstance(t, tuple))


def names_in(tree):
    """The names in an expression that stand for nothing."""
    return [tree[1]] if tree[0] == "name" else [n for t in tree[1:] if isinstance(t, tuple) for n in names_in(t)]


def candidates(name):
    """The numbers of a command, the one to prefer first: constants before expressions."""
    return sorted((s for s in BY_NAME.get(name, ()) if "twin" not in s.flags),
                  key=lambda s: (sum(is_expression(p.type) for p in s.params), s.number))


def choose(name, args):
    """(number, arguments) for a command as it stands in the text."""
    for spec in candidates(name):
        a = fits(spec, args)
        if a is not None:
            return spec.number, a
    if name not in BY_NAME:
        raise ScriptError("no command `%s`" % name)
    unknown = [n for a in args if isinstance(a, tuple) for n in names_in(a) if not any(p.type in TARGETS for s in BY_NAME[name] for p in s.params) or n.isupper()]
    if unknown:
        raise ScriptError("%s: no variable, constant or object has the name %s" % (name, ", ".join(unknown)))
    raise ScriptError("%s wants: %s" % (name, " or: ".join(sorted({", ".join("%s (%s)" % p[:2] for p in s.params) or "nothing" for s in BY_NAME[name]}))))


def show_argument(param, a, names, label):
    kind = param.type
    if is_expression(kind):
        return show_tree(a, names, kind == "addr", -1, param.group)
    if kind in ("args", "exprs0"):
        return ", ".join(show_tree(t, names) for t in a)
    if kind in TARGETS:
        return label(a[1], a[2])
    if isinstance(a, tuple):
        return show_variable(a, names)
    name = names.constants.show(param.group, a) if param.group else None
    return name or ("$%04X" % a if kind == "word" and a > 255 else str(a))


def show(command, names, label, exact=False):
    """The text of a command. label(kind, value) names a script or a place. exact: with the number of the command."""
    spec = SPECS[command.number]
    mark = "#%02X" % command.number if exact else ""
    a = [show_argument(p, x, names, label) for p, x in zip(spec.params, command.args)]
    if spec.name in ("call", "start"):
        return "%s%s %s(%s)" % (spec.name, mark, a[-1], a[0] if len(a) > 1 else "")
    if spec.name == "jump":
        return "goto%s %s" % (mark, a[0])
    if spec.name in ("jump_if", "jump_unless"):
        return "%s (%s) goto %s" % ("if" if spec.name == "jump_if" else "unless", a[0], a[1])
    if spec.name in ("set", "set_word") and names.groups.get(command.args[0]):
        group, value = names.groups[command.args[0]], command.args[1]
        a[1] = show_argument(spec.params[1]._replace(group=group), value, names, label)
    if spec.name in ("set", "set_flag", "set_word") and not mark:
        return "%s %s %s" % (a[0], ":=" if spec.name == "set_word" else "=", a[1])
    a = [x for x in a if x or len(a) == 1]
    return (spec.name + mark + " " + ", ".join(a)).rstrip()


def parse(text, names):
    """(number, None or name, arguments) of a line of text. The number of `call`, `start` and `goto` depends on where the target is:
    it is None unless the text gives it."""
    m = re.match(r"(if|unless)\s*(\(.*\))\s*goto\s+(\w+)$", text)
    if m:
        r = Reader(m[2], names)
        tree = r.tree()
        r.done()
        return choose("jump_if" if m[1] == "if" else "jump_unless", [tree, ("name", m[3])]) + (None,)
    m = re.match(r"(call|start)(?:#([0-9A-F]{2}))?\s+(\w+)\s*(\(.*\))$", text)
    if m:
        r = Reader(m[4], names)
        r.need("(")
        args = r.trees(")")
        r.done()
        return int(m[2], 16) if m[2] else None, ([args] if args else []) + [("name", m[3])], m[1]
    m = re.match(r"goto(?:#([0-9A-F]{2}))?\s+(\w+)$", text)
    if m:
        return int(m[1], 16) if m[1] else None, [("name", m[2])], "goto"
    r = Reader(re.sub(r"^\w+(?:#[0-9A-F]{2})?", "", text, count=1) if not re.match(r"(?:\w+\[[^]]*\]|\w+)\s*:?=(?!=)", text) else text, names)
    if any(t in (("sign", "="), ("sign", ":=")) for t in r.items[1:2]):
        target = r.one()
        word = r.sign(":=")
        if not word:
            r.need("=")
        if target[0] != "var":
            raise ScriptError("`%s` is no variable" % target[1])
        value = r.tree()
        r.done()
        return choose("set_word" if word else "set_flag" if target[1].startswith("flag") else "set", [target, value]) + (None,)
    m = re.match(r"(\w+)(?:#([0-9A-F]{2}))?", text)
    if m is None:
        raise ScriptError("cannot read `%s`" % text)
    args = r.trees()
    if m[2]:
        spec = SPECS.get(int(m[2], 16))
        a = fits(spec, args) if spec is not None and spec.name == m[1] else None
        if a is None:
            raise ScriptError("%s#%s does not take this" % (m[1], m[2]))
        return spec.number, a, None
    return choose(m[1], args) + (None,)
