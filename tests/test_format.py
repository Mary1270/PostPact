import ast
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as handle:
        return handle.read()


class TestContractFormat(unittest.TestCase):
    def test_only_two_header_lines_then_code(self):
        for name in ("contract.py", "contract_sandbox.py"):
            lines = read(name).split("\n")
            self.assertEqual(lines[0], "# v0.2.16")
            self.assertTrue(lines[1].startswith('# { "Depends": "py-genlayer:'))
            self.assertEqual(lines[2], "from genlayer import *")
            comments = [l for l in lines[2:] if l.strip().startswith("#")]
            self.assertEqual(comments, [], name)
            tree = ast.parse(read(name))
            self.assertIsNone(ast.get_docstring(tree))
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                    self.assertIsNone(ast.get_docstring(node), node.name)

    def test_ascii_and_english_only(self):
        for name in ("contract.py", "contract_sandbox.py", "index.html", "README.md"):
            text = read(name)
            self.assertIsNone(re.search(r"[؀-ۿ]", text), name)

    def test_sandbox_differs_only_in_time_constants(self):
        prod = read("contract.py").split("\n")
        sand = read("contract_sandbox.py").split("\n")
        self.assertEqual(len(prod), len(sand))
        diff = [(a.strip(), b.strip()) for a, b in zip(prod, sand) if a != b]
        names = sorted(a.split("=")[0].strip() for a, _ in diff)
        self.assertEqual(names, ["APPEAL_WINDOW_SECONDS", "DAY_SECONDS", "INCONCLUSIVE_TIMEOUT_SECONDS", "MODE",
                                 "RETRY_SECONDS", "SUBMITTED_TIMEOUT_SECONDS"])

    def test_nondeterminism_only_inside_run_nondet(self):
        src = read("contract.py")
        self.assertEqual(src.count("gl.nondet.web.render("), 1)
        self.assertEqual(src.count("gl.nondet.exec_prompt("), 1)
        self.assertEqual(src.count("gl.vm.run_nondet_unsafe("), 1)
        self.assertIn('response_format="json"', src)


if __name__ == "__main__":
    unittest.main()
