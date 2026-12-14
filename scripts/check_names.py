#!/usr/bin/env python
"""Check that the code matches the diagrams: same classes, same methods, same tables and columns.

usage: check_names.py CODE_DIR SCHEMA.sql SPEC.txt [SPEC.txt ...]

A class, operation, attribute, table or column drawn in a diagram but absent from the code is an error. A public
method in the code that no diagram shows is reported as a warning, because Chapter 5 may need helpers but must say so.
Exit code 1 when there is an error.
"""
import ast
import os
import re
import sys

from spec import parse_spec


def read_code(root):
    classes = {}
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in ("__pycache__", ".venv", "node_modules", "tests")]
        for name in fn:
            if not name.endswith(".py"):
                continue
            path = os.path.join(dp, name)
            tree = ast.parse(open(path, encoding="utf-8").read())
            for node in tree.body:
                if isinstance(node, ast.ClassDef):
                    methods = {n.name: n for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
                    fields = set()
                    for n in node.body:
                        if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
                            fields.add(n.target.id)
                    for n in ast.walk(node):
                        if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Store) \
                                and isinstance(n.value, ast.Name) and n.value.id == "self":
                            fields.add(n.attr)
                    classes[node.name] = {"methods": methods, "fields": fields, "file": os.path.relpath(path, root)}
    return classes


def read_schema(path):
    tables = {}
    text = re.sub(r"--.*", "", open(path, encoding="utf-8").read())
    for match in re.finditer(r"CREATE TABLE\s+(?:IF NOT EXISTS\s+)?\"?(\w+)\"?\s*\((.*?)\)\s*;", text, re.S | re.I):
        columns = set()
        depth = 0
        part = ""
        for ch in match.group(2) + ",":
            depth += ch == "("
            depth -= ch == ")"
            if ch == "," and depth == 0:
                word = part.strip().split()
                if word and word[0].upper() not in ("PRIMARY", "FOREIGN", "UNIQUE", "CHECK", "CONSTRAINT"):
                    columns.add(word[0].strip('"'))
                part = ""
            else:
                part += ch
        tables[match.group(1)] = columns
    return tables


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    code_dir, schema, specs = sys.argv[1], sys.argv[2], [parse_spec(p) for p in sys.argv[3:]]
    code, tables = read_code(code_dir), read_schema(schema)
    errors, warnings = [], []
    drawn_ops = set()
    checked = {"classes": 0, "operations": 0, "tables": 0, "columns": 0, "messages": 0}
    for spec in specs:
        for cls in spec.classes:
            checked["classes"] += 1
            found = code.get(cls.name)
            if found is None:
                # an analysis class may stay outside the implemented slice; only the design layers must exist
                if spec.type == "layer" or cls.operations:
                    errors.append(f"[{spec.name}] class {cls.name} is not in the code")
                continue
            for op in cls.operations:
                checked["operations"] += 1
                drawn_ops.add((cls.name, op.name))
                node = found["methods"].get(op.name)
                if node is None:
                    errors.append(f"[{spec.name}] {cls.name}.{op.name}() is not in {found['file']}")
                    continue
                names = [a.arg for a in node.args.args if a.arg not in ("self", "cls")]
                wanted = [n for n, _ in op.params]
                if names != wanted:
                    errors.append(f"[{spec.name}] {cls.name}.{op.name}: parameters {names} in the code, {wanted} drawn")
            for attr, _ in cls.attributes:
                if spec.type != "layer" and attr not in found["fields"]:
                    errors.append(f"[{spec.name}] attribute {cls.name}.{attr} is not in {found['file']}")
        for table in spec.tables:
            checked["tables"] += 1
            have = tables.get(table.name)
            if have is None:
                errors.append(f"[{spec.name}] table {table.name} is not in the schema")
                continue
            drawn = {c[0] for c in table.columns}
            checked["columns"] += len(drawn)
            for column in sorted(drawn - have):
                errors.append(f"[{spec.name}] column {table.name}.{column} is not in the schema")
            for column in sorted(have - drawn):
                errors.append(f"[{spec.name}] column {table.name}.{column} is in the schema but not drawn")
        for target, method in spec.messages:
            checked["messages"] += 1
            name = spec.lifelines.get(target, (target, ""))[0]
            if name in code and method not in code[name]["methods"]:
                errors.append(f"[{spec.name}] message {name}.{method}() is not in the code")
            if name not in code:
                warnings.append(f"[{spec.name}] lifeline {name} is not a class of the code")
    drawn_tables = {t.name for s in specs for t in s.tables}
    for name in sorted(set(tables) - drawn_tables):
        errors.append(f"table {name} is in the schema but in no diagram")
    drawn_classes = {c.name for s in specs for c in s.classes}
    for name, found in sorted(code.items()):
        if name not in drawn_classes:
            warnings.append(f"class {name} ({found['file']}) is in no diagram")
            continue
        for method in sorted(found["methods"]):
            if not method.startswith("_") and (name, method) not in drawn_ops:
                warnings.append(f"method {name}.{method}() is in no diagram")
    print("checked", checked)
    for w in warnings:
        print("WARNING", w)
    for e in errors:
        print("ERROR", e)
    print(f"{len(errors)} errors, {len(warnings)} warnings")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
