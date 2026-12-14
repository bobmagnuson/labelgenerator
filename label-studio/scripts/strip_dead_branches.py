"""One-off: replace `X if False else Y` with Y in the icon generator sources (ast round trip)."""
import ast
import sys
from pathlib import Path


class T(ast.NodeTransformer):
    def visit_IfExp(self, node):
        self.generic_visit(node)
        if isinstance(node.test, ast.Constant) and node.test.value is False:
            return node.orelse
        return node


for f in sys.argv[1:]:
    p = Path(f)
    tree = T().visit(ast.parse(p.read_text(encoding="utf8")))
    ast.fix_missing_locations(tree)
    p.write_text(ast.unparse(tree) + "\n", encoding="utf8")
    print("cleaned", f)
