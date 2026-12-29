import unittest

from tools.dtbo_resolve import resolve_overlay


def node(name, path, properties=None, raw_properties=None, children=None):
    return {
        "name": name,
        "path": path,
        "properties": properties or {},
        "raw_properties": raw_properties or {},
        "children": children or [],
    }


class DtboResolveTests(unittest.TestCase):
    def test_external_target_fixup_resolves_to_base_symbol(self):
        base = {"nodes": {
            "/chosen": node("chosen", "/chosen"),
            "/__symbols__": node("__symbols__", "/__symbols__", {
                "chosen": ["/chosen"],
            }),
        }}
        overlay = {"nodes": {
            "/__fixups__": node("__fixups__", "/__fixups__", {
                "chosen": ["/fragment@0:target:0"],
            }),
            "/fragment@0": node("fragment@0", "/fragment@0", {
                "target": ["0xffffffff"],
            }, {"target": b"\xff\xff\xff\xff"}, [
                node("__overlay__", "/fragment@0/__overlay__", children=[
                    node("test-device", "/fragment@0/__overlay__/test-device"),
                ]),
            ]),
        }}
        result = resolve_overlay(base, overlay)
        self.assertEqual(result["fragment_count"], 1)
        self.assertEqual(result["resolved_fragment_count"], 1)
        self.assertEqual(result["resolved_fragments"][0]["target_path"], "/chosen")
        self.assertEqual(result["external_fixup_site_count"], 1)
        self.assertEqual(result["missing_base_symbols"], [])

    def test_memory_target_is_reported_not_applied(self):
        base = {"nodes": {
            "/memory": node("memory", "/memory"),
            "/__symbols__": node("__symbols__", "/__symbols__", {
                "memory": ["/memory"],
            }),
        }}
        overlay = {"nodes": {
            "/__fixups__": node("__fixups__", "/__fixups__", {
                "memory": ["/fragment@1:target:0"],
            }),
            "/fragment@1": node("fragment@1", "/fragment@1", {
                "target": ["0xffffffff"],
            }, {"target": b"\xff\xff\xff\xff"}, [
                node("__overlay__", "/fragment@1/__overlay__"),
            ]),
        }}
        result = resolve_overlay(base, overlay)
        self.assertEqual(
            result["memory_or_reserved_memory_targets"][0]["target_path"],
            "/memory",
        )

    def test_missing_symbol_leaves_fragment_unresolved(self):
        base = {"nodes": {
            "/__symbols__": node("__symbols__", "/__symbols__", {}),
        }}
        overlay = {"nodes": {
            "/__fixups__": node("__fixups__", "/__fixups__", {
                "not_in_base": ["/fragment@2:target:0"],
            }),
            "/fragment@2": node("fragment@2", "/fragment@2", {
                "target": ["0xffffffff"],
            }, {"target": b"\xff\xff\xff\xff"}, [
                node("__overlay__", "/fragment@2/__overlay__"),
            ]),
        }}
        result = resolve_overlay(base, overlay)
        self.assertEqual(result["unresolved_fragment_count"], 1)
        self.assertEqual(result["missing_base_symbols"], ["not_in_base"])

    def test_bad_fixup_offset_is_rejected(self):
        base = {"nodes": {
            "/chosen": node("chosen", "/chosen"),
            "/__symbols__": node("__symbols__", "/__symbols__", {
                "chosen": ["/chosen"],
            }),
        }}
        overlay = {"nodes": {
            "/__fixups__": node("__fixups__", "/__fixups__", {
                "chosen": ["/fragment@0:target:8"],
            }),
            "/fragment@0": node("fragment@0", "/fragment@0", {
                "target": ["0xffffffff"],
            }, {"target": b"\xff\xff\xff\xff"}, [
                node("__overlay__", "/fragment@0/__overlay__"),
            ]),
        }}
        result = resolve_overlay(base, overlay)
        self.assertEqual(result["malformed_fixup_sites"], [
            "/fragment@0:target:8",
        ])
        self.assertEqual(result["unresolved_fragment_count"], 1)


if __name__ == "__main__":
    unittest.main()
