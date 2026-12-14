"""Symbol and line lookup over a code tree, and translation of 'file Lx-y' references."""
import ast, re, os


class Tree:
    def __init__(self, root):
        self.root = root
        self.files = {}
        self.sym = {}
        for dp, dn, fn in os.walk(root):
            dn[:] = [d for d in dn if d not in ('__pycache__', '.venv', '.pytest_cache')]
            for f in fn:
                if f.endswith(('.py', '.sql', '.txt')):
                    rel = os.path.relpath(os.path.join(dp, f), root).replace('\\', '/')
                    self.files[rel] = open(os.path.join(dp, f), encoding='utf-8').read().split('\n')
                    if self.files[rel] and self.files[rel][-1] == '':
                        self.files[rel].pop()
        self.base = {}
        for rel in self.files:
            b = rel.rsplit('/', 1)[-1]
            if b != '__init__.py':
                self.base[b] = rel
        for b, rel in self.base.items():
            if b.endswith('.py'):
                self.sym[b] = self._index(rel)

    def _index(self, rel):
        tree = ast.parse('\n'.join(self.files[rel]))
        out = {}

        def rng(n):
            start = min([d.lineno for d in getattr(n, 'decorator_list', [])] + [n.lineno])
            return start, n.end_lineno

        def walk(body, prefix):
            for n in body:
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    q = prefix + n.name
                    out[q] = rng(n)
                    if isinstance(n, ast.ClassDef):
                        walk(n.body, q + '.')
                elif isinstance(n, (ast.Assign, ast.AnnAssign)):
                    targets = n.targets if isinstance(n, ast.Assign) else [n.target]
                    for t in targets:
                        if isinstance(t, ast.Name):
                            out[prefix + t.id] = (n.lineno, n.end_lineno)

        walk(tree.body, '')
        return out

    def lines(self, base, a, b):
        return self.files[self.base[base]][a - 1:b]

    def code(self, base, sym):
        a, b = self.sym[base][sym]
        return '\n'.join(self.lines(base, a, b))

    def where(self, base, sym):
        a, b = self.sym[base][sym]
        return fmt(base, a, b)

    def find_symbol(self, base, a, b):
        """Qualified symbol whose range equals [a,b], else the smallest that encloses it."""
        best = None
        for q, (x, y) in self.sym.get(base, {}).items():
            if x == a and y == b:
                return q, True
            if x <= a and b <= y and (best is None or y - x < best[1] - best[0]):
                best = (x, y, q)
        return (best[2], False) if best else (None, False)


def fmt(base, a, b):
    return f"{base} L{a}" if a == b else f"{base} L{a}–{b}"


REF = re.compile(r'(\w+\.(?:py|sql)) L(\d+)(?:–\s?(\d+))?')


class Translator:
    def __init__(self, old: Tree, new: Tree, overrides=None):
        self.old, self.new, self.over = old, new, overrides or {}
        self.unresolved, self.fallback = [], []

    def one(self, m):
        base, a = m.group(1), int(m.group(2))
        b = int(m.group(3)) if m.group(3) else a
        key = m.group(0).replace('– ', '–')
        if key in self.over:
            return self.over[key]
        if base.endswith('.sql') and self.old.files.get(self.old.base[base]) == self.new.files.get(self.new.base[base]):
            return fmt(base, a, b)
        if base not in self.new.base or base not in self.old.base:
            self.unresolved.append(key)
            return key
        q, exact = self.old.find_symbol(base, a, b)
        if exact and q in self.new.sym.get(base, {}):
            return self.new.where(base, q)
        # statement-level reference: find the same text in the new file
        want = [x.strip() for x in self.old.lines(base, a, b)]
        hay = [x.strip() for x in self.new.files[self.new.base[base]]]
        na = next((i + 1 for i, x in enumerate(hay) if x == want[0]), None)
        nb = next((i + 1 for i, x in enumerate(hay) if x == want[-1] and na and i + 1 >= na), None)
        if na and nb:
            self.fallback.append((key, fmt(base, na, nb)))
            return fmt(base, na, nb)
        self.unresolved.append(f"{key}  [{q}] {want[0][:70]}")
        return key

    def text(self, s):
        return REF.sub(self.one, s)
