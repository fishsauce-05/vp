#!/usr/bin/env python
"""Generate the Python skeleton of the code from the layer diagram description.

usage: gen_skeleton.py LAYER_SPEC.txt [MORE_SPECS.txt ...] OUT_DIR

Each package node becomes a folder (marketplacex.controller -> marketplacex/controller/), each class inside it one
module, and each operation a method that raises NotImplementedError. Existing modules are never overwritten,
so it is safe to run again after the bodies have been written.
"""
import os
import sys

from spec import parse_spec


def param_list(params):
    return ", ".join(["self"] + [n + (f": {t}" if t and is_python(t) else "") for n, t in params])


def is_python(type_name):
    return type_name in {"int", "str", "float", "bool", "bytes", "None", "dict", "list"}


def module_text(cls):
    lines = [f'"""{cls.name} of package {cls.package}, generated from the design."""', ""]
    if cls.kind == "interface":
        lines += ["from abc import ABC, abstractmethod", "", ""]
        lines.append(f"class {cls.name}(ABC):")
    else:
        lines += ["", f"class {cls.name}:"]
    if cls.attributes:
        args = ", ".join(a for a, _ in cls.attributes)
        lines += [f"    def __init__(self, {args}):"] + [f"        self.{a} = {a}" for a, _ in cls.attributes] + [""]
    for op in cls.operations:
        ret = f" -> {op.returns}" if op.returns and is_python(op.returns) else ""
        if cls.kind == "interface":
            lines.append("    @abstractmethod")
        lines += [f"    def {op.name}({param_list(op.params)}){ret}:", "        raise NotImplementedError", ""]
    if not cls.attributes and not cls.operations:
        lines.append("    pass")
    return "\n".join(lines).rstrip() + "\n"


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    out = sys.argv[-1]
    made = kept = 0
    # one class may be placed in the layer diagram and detailed in the class diagram: merge what they say
    merged = {}
    for path in sys.argv[1:-1]:
        for cls in parse_spec(path).classes:
            known = merged.setdefault(cls.name, cls)
            if known is cls:
                continue
            known.package = known.package or cls.package
            known.kind = cls.kind if cls.kind != "class" else known.kind
            known.attributes += [a for a in cls.attributes if a[0] not in {x[0] for x in known.attributes}]
            names = {o.name for o in known.operations}
            known.operations += [o for o in cls.operations if o.name not in names]
    for cls in merged.values():
        if not cls.package:
            continue
        folder = os.path.join(out, *cls.package.split("."))
        os.makedirs(folder, exist_ok=True)
        walk = out
        for part in cls.package.split("."):
            walk = os.path.join(walk, part)
            open(os.path.join(walk, "__init__.py"), "a", encoding="utf-8").close()
        target = os.path.join(folder, cls.name + ".py")
        if os.path.exists(target):
            kept += 1
            continue
        with open(target, "w", encoding="utf-8") as f:
            f.write(module_text(cls))
        made += 1
    print(f"created {made} modules, kept {kept} existing")


if __name__ == "__main__":
    main()
