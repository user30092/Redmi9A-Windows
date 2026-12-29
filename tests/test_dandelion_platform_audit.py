import unittest

from tools.dandelion_platform_audit import decode_reg, inspect_tree


def node(name, path, properties=None, raw_properties=None):
    return {
        "name": name, "path": path,
        "properties": properties or {},
        "raw_properties": raw_properties or {},
        "children": [],
    }


class DandelionPlatformAuditTests(unittest.TestCase):
    def test_decodes_two_cell_addresses_and_sizes(self):
        raw = bytes.fromhex("000000000c000000 0000000000040000")
        result = decode_reg(raw, 2, 2)
        self.assertEqual(result, [{"base": "0xc000000", "size": "0x40000"}])

    def test_reports_two_clusters_four_cores_each(self):
        nodes = {
            "/": node("", "/", {"#address-cells": ["0x2"], "#size-cells": ["0x2"]}),
            "/cpus": node("cpus", "/cpus", {"#address-cells": ["0x1"]}),
            "/chosen": node("chosen", "/chosen", {
                "bootargs": ["console=ttyS0,921600n1 maxcpus=8"],
            }),
            "/psci": node("psci", "/psci", {
                "compatible": ["arm,psci-1.0"], "method": ["smc"],
            }),
        }
        for cluster in range(2):
            for core in range(4):
                mpidr = (cluster << 8) | core
                path = f"/cpus/cpu@{mpidr:03x}"
                nodes[path] = node(f"cpu@{mpidr:03x}", path, {
                    "compatible": ["arm,cortex-a53"],
                    "enable-method": ["psci"],
                }, {"reg": mpidr.to_bytes(4, "big")})
        tree = {"root": nodes["/"], "nodes": nodes}
        report = inspect_tree(tree)
        topology = report["cpu_topology"]
        self.assertEqual(topology["cpu_node_count"], 8)
        self.assertEqual(topology["cluster_ids"], [0, 1])
        self.assertEqual(report["chosen"]["maxcpus"], 8)
        self.assertTrue(topology["all_use_psci"])
        self.assertEqual(report["psci"]["method"], ["smc"])

    def test_vendor_sysirq_range_is_not_confused_with_gic_cpu_interface(self):
        raw_range = bytes.fromhex("0000000010200a800000000000000050")
        nodes = {
            "/": node("", "/", {"#address-cells": ["0x2"], "#size-cells": ["0x2"]}),
            "/cpus": node("cpus", "/cpus", {"#address-cells": ["0x1"]}),
            "/interrupt-controller@0c000000": node(
                "interrupt-controller@0c000000",
                "/interrupt-controller@0c000000",
                {"compatible": ["arm,gic-v3"]},
                {"reg": (
                    bytes.fromhex("000000000c0000000000000000040000")
                    + bytes.fromhex("000000000c1000000000000000200000")
                    + raw_range
                )},
            ),
            "/intpol-controller@10200a80": node(
                "intpol-controller@10200a80",
                "/intpol-controller@10200a80",
                {"compatible": ["mediatek,mt6577-sysirq"]},
                {"reg": raw_range},
            ),
        }
        report = inspect_tree({"root": nodes["/"], "nodes": nodes})
        self.assertTrue(report["gic"]["third_register_matches_sysirq"])
        self.assertEqual(
            report["mediatek_sysirq"]["register_ranges"],
            [{"base": "0x10200a80", "size": "0x50"}],
        )

    def test_memory_is_reported_as_static_not_live(self):
        nodes = {
            "/": node("", "/", {"#address-cells": ["0x2"], "#size-cells": ["0x2"]}),
            "/memory": node("memory", "/memory", {}, {
                "reg": bytes.fromhex("00000000400000000000000020000000"),
            }),
        }
        report = inspect_tree({"root": nodes["/"], "nodes": nodes})
        self.assertEqual(
            report["static_memory_ranges"],
            [{"base": "0x40000000", "size": "0x20000000"}],
        )
        self.assertTrue(any("static base DTB" in item for item in report["warnings"]))

    def test_uart_register_address_is_decoded(self):
        nodes = {
            "/": node("", "/", {"#address-cells": ["0x2"], "#size-cells": ["0x2"]}),
            "/cpus": node("cpus", "/cpus", {"#address-cells": ["0x1"]}),
            "/serial@11020000": node("serial@11020000", "/serial@11020000", {
                "compatible": ["mediatek,mt6577-uart"],
            }, {
                "reg": bytes.fromhex("00000000110020000000000000001000"),
            }),
        }
        report = inspect_tree({"root": nodes["/"], "nodes": nodes})
        self.assertEqual(
            report["uarts"][0]["register_ranges"],
            [{"base": "0x11002000", "size": "0x1000"}],
        )


if __name__ == "__main__":
    unittest.main()
