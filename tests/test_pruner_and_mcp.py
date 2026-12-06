import io
import json
import tempfile
import unittest
from pathlib import Path

from flag_cleaner.ast_pruner import prune_source, scan_directory, scan_source
from flag_cleaner.mcp_server import McpServer


SAMPLE_CODE = """
def checkout(user):
    if FLAGS["new_checkout"]:
        return process_v2(user)
    else:
        return process_v1(user)

def banner(user):
    label = "Pro" if is_enabled("pro_badge") else "Free"
    if not FLAGS.get("legacy_banner"):
        return label
    return "Legacy"
""".lstrip()


class TestAstPruner(unittest.TestCase):
    def test_scan_source_detects_all_patterns(self):
        matches = scan_source(SAMPLE_CODE)
        flag_names = [m.flag for m in matches]
        self.assertEqual(flag_names, ["new_checkout", "pro_badge", "legacy_banner"])
        self.assertFalse(matches[0].negated)
        self.assertTrue(matches[2].negated)

    def test_prune_flag_true_keeps_if_branch(self):
        result = prune_source(SAMPLE_CODE, "new_checkout", True)
        self.assertEqual(result.replacements, 1)
        self.assertIn("return process_v2(user)", result.code)
        self.assertNotIn("process_v1", result.code)
        self.assertNotIn("new_checkout", result.code)

    def test_prune_flag_false_keeps_else_branch(self):
        result = prune_source(SAMPLE_CODE, "new_checkout", False)
        self.assertEqual(result.replacements, 1)
        self.assertIn("return process_v1(user)", result.code)
        self.assertNotIn("process_v2", result.code)

    def test_prune_ternary_expression(self):
        result = prune_source(SAMPLE_CODE, "pro_badge", True)
        self.assertEqual(result.replacements, 1)
        self.assertIn("label = 'Pro'", result.code)
        self.assertNotIn("pro_badge", result.code)

    def test_prune_negated_flag_and_empty_function_safety(self):
        code = (
            "def only_old():\n"
            "    if FLAGS['old_only']:\n"
            "        do_old()\n"
        )
        result = prune_source(code, "old_only", False)
        self.assertEqual(result.replacements, 1)
        self.assertIn("pass", result.code)

        neg_result = prune_source(SAMPLE_CODE, "legacy_banner", False)
        self.assertEqual(neg_result.replacements, 1)
        self.assertNotIn("legacy_banner", neg_result.code)

    def test_scan_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "module.py"
            p.write_text(SAMPLE_CODE, encoding="utf-8")
            matches = scan_directory(tmp)
            self.assertEqual(len(matches), 3)


class TestMcpServer(unittest.TestCase):
    def setUp(self):
        self.server = McpServer()

    def test_initialize_and_tools_list(self):
        init_res = self.server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertEqual(init_res["result"]["serverInfo"]["name"], "dead-feature-flag-cleaner-mcp")

        list_res = self.server.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = [t["name"] for t in list_res["result"]["tools"]]
        self.assertEqual(names, ["scan_flags", "prune_flag"])

    def test_tools_call_scan_and_prune(self):
        scan_res = self.server.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "scan_flags", "arguments": {"source": SAMPLE_CODE}},
            }
        )
        payload = json.loads(scan_res["result"]["content"][0]["text"])
        self.assertEqual(payload["count"], 3)

        prune_res = self.server.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "prune_flag",
                    "arguments": {"source": SAMPLE_CODE, "flag_name": "new_checkout", "flag_value": True},
                },
            }
        )
        prune_payload = json.loads(prune_res["result"]["content"][0]["text"])
        self.assertEqual(prune_payload["replacements"], 1)
        self.assertIn("process_v2", prune_payload["code"])

    def test_stdio_loop(self):
        req = json.dumps({"jsonrpc": "2.0", "id": 9, "method": "tools/list"}) + "\n"
        out = io.StringIO()
        self.server.serve_stdio(stdin=io.StringIO(req), stdout=out)
        resp = json.loads(out.getvalue().strip())
        self.assertEqual(resp["id"], 9)
        self.assertEqual(len(resp["result"]["tools"]), 2)


if __name__ == "__main__":
    unittest.main()
