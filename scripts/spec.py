"""Reads the diagram description format of references/diagram-format.md."""
import re
from dataclasses import dataclass, field


@dataclass
class Operation:
    name: str
    params: list
    returns: str = ""


@dataclass
class ClassSpec:
    name: str
    kind: str
    package: str = ""
    attributes: list = field(default_factory=list)
    operations: list = field(default_factory=list)


@dataclass
class Table:
    name: str
    columns: list = field(default_factory=list)


@dataclass
class Spec:
    type: str
    name: str
    classes: list = field(default_factory=list)
    tables: list = field(default_factory=list)
    messages: list = field(default_factory=list)
    lifelines: dict = field(default_factory=dict)


def _strip_visibility(text):
    return text[1:] if text[:1] in "-+#" else text


def _name_type(text):
    name, _, type_name = text.partition(":")
    return name.strip(), type_name.strip()


def parse_operation(text):
    text = _strip_visibility(text.strip())
    open_at, close_at = text.index("("), text.rindex(")")
    inner = text[open_at + 1:close_at].strip()
    params = [_name_type(p) for p in inner.split(",")] if inner else []
    return Operation(text[:open_at].strip(), params, text[close_at + 1:].lstrip(": ").strip())


def parse_spec(path):
    with open(path, encoding="utf-8") as f:
        lines = [l.rstrip("\n") for l in f if l.strip() and not l.startswith("#")]
    head = lines[0].split("|")
    spec = Spec(head[1], head[2])
    packages = {}
    rows = [l.split("|") for l in lines[1:]]
    for f in rows:
        if f[0] == "N" and f[2] == "package":
            packages[f[1]] = f[3]
    for f in rows:
        if f[0] == "N":
            f = f + [""] * (10 - len(f))
            kind, body = f[2], f[8]
            if kind in ("class", "abstract", "interface", "enum"):
                attrs, _, ops = body.partition("//")
                spec.classes.append(ClassSpec(
                    f[3], kind, packages.get(f[9], ""),
                    [_name_type(_strip_visibility(a.strip())) for a in attrs.split(";") if a.strip()],
                    [parse_operation(o) for o in ops.split(";") if o.strip()]))
            elif kind == "table":
                spec.tables.append(Table(f[3], [c.split(":") for c in body.split(";") if c.strip()]))
            elif kind in ("lifeline", "seqactor"):
                spec.lifelines[f[1]] = (f[3], kind)
        elif f[0] == "E" and f[1] == "message":
            f = f + [""] * (5 - len(f))
            match = re.match(r"\s*(?:[\d.]+\s*:?\s*)?(\w+)\s*\(", f[4])
            if match:
                spec.messages.append((f[3], match.group(1)))
    return spec
