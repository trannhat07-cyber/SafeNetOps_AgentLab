"""Mạng giả lập V1 bằng Python cơ bản (dict thuần): hỗ trợ đủ 12 lỗi F01–F12."""

import copy


class MockNetwork:
    """Mô phỏng 6 thiết bị Spine-Leaf trong RAM để test Guardrail và Benchmark F01–F12."""

    def __init__(self):
        self.reset_baseline()

    def reset_baseline(self):
        """Đưa mạng về trạng thái khỏe mạnh ban đầu (chạy ECMP qua cả spine1 & spine2)."""
        self.nodes = {
            "spine1": {"role": "spine", "asn": 65000, "eth0_up": True},
            "spine2": {"role": "spine", "asn": 65000, "eth0_up": True},
            "leaf1": {
                "role": "leaf",
                "asn": 65001,
                "eth0_up": True,
                "eth1_up": True,
                "eth2_up": True,
                "eth3_up": True,
                "eth3_ip": "10.10.1.1/24",
                "bgp_spine1_ip": "10.0.11.1",
                "bgp_spine1_as": 65000,
                "bgp_spine2_ip": "10.0.12.1",
                "bgp_spine2_as": 65000,
                "advertised_subnet": "10.10.1.0/24",
                "prefix_list_blocked": False,
                "blackhole": False,
                "netem_loss_pct": 0,
                "netem_delay_ms": 0,
            },
            "leaf2": {
                "role": "leaf",
                "asn": 65002,
                "eth0_up": True,
                "eth1_up": True,
                "eth2_up": True,
                "eth3_up": True,
                "eth3_ip": "10.10.2.1/24",
                "bgp_spine1_ip": "10.0.21.1",
                "bgp_spine1_as": 65000,
                "bgp_spine2_ip": "10.0.22.1",
                "bgp_spine2_as": 65000,
                "advertised_subnet": "10.10.2.0/24",
                "prefix_list_blocked": False,
                "blackhole": False,
                "netem_loss_pct": 0,
                "netem_delay_ms": 0,
            },
            "host1": {"role": "host", "ip": "10.10.1.10/24", "eth0_up": True, "default_gw": True},
            "host2": {"role": "host", "ip": "10.10.2.10/24", "eth0_up": True, "default_gw": True},
        }

    def get_bgp_established_count(self):
        """Đếm số phiên eBGP đang lên (Established) trên leaf1 và leaf2 (tối đa 4)."""
        expected_ips = {
            "leaf1": ("10.0.11.1", "10.0.12.1"),
            "leaf2": ("10.0.21.1", "10.0.22.1"),
        }
        count = 0
        for leaf_name, (ip1, ip2) in expected_ips.items():
            leaf = self.nodes[leaf_name]
            if (
                leaf["eth1_up"]
                and leaf["bgp_spine1_ip"] == ip1
                and leaf["bgp_spine1_as"] == self.nodes["spine1"]["asn"]
            ):
                count += 1
            if (
                leaf["eth2_up"]
                and leaf["bgp_spine2_ip"] == ip2
                and leaf["bgp_spine2_as"] == self.nodes["spine2"]["asn"]
            ):
                count += 1
        return count

    def ping_host1_to_host2(self):
        """Kiểm tra host1 có ping sang host2 được không (trả về: True/False, giải thích)."""
        h1, h2 = self.nodes["host1"], self.nodes["host2"]
        l1, l2 = self.nodes["leaf1"], self.nodes["leaf2"]

        if not h1["default_gw"] or not h2["default_gw"]:
            return False, "Host bị mất default gateway (100% packet loss)"
        if not l1["eth3_up"] or not l2["eth3_up"]:
            return False, "Cổng nối xuống host (eth3) bị shutdown (100% packet loss)"
        if l1["eth3_ip"] != "10.10.1.1/24" or l2["eth3_ip"] != "10.10.2.1/24":
            return False, "Sai IP/subnet trên cổng eth3 nối xuống host (100% packet loss)"
        if not l1["advertised_subnet"] or not l2["advertised_subnet"]:
            return False, "Thiếu quảng bá subnet host qua BGP (100% packet loss)"
        if l1["prefix_list_blocked"] or l2["prefix_list_blocked"]:
            return False, "Prefix-list đang chặn nhầm subnet đích (100% packet loss)"
        if l1["blackhole"] or l2["blackhole"]:
            return False, "Gói tin bị rớt vào blackhole route (100% packet loss)"

        path_spine1 = (
            l1["eth1_up"]
            and l2["eth1_up"]
            and l1["bgp_spine1_ip"] == "10.0.11.1"
            and l2["bgp_spine1_ip"] == "10.0.21.1"
            and l1["bgp_spine1_as"] == 65000
            and l2["bgp_spine1_as"] == 65000
        )
        path_spine2 = (
            l1["eth2_up"]
            and l2["eth2_up"]
            and l1["bgp_spine2_ip"] == "10.0.12.1"
            and l2["bgp_spine2_ip"] == "10.0.22.1"
            and l1["bgp_spine2_as"] == 65000
            and l2["bgp_spine2_as"] == 65000
        )

        if not (path_spine1 or path_spine2):
            return False, "Đứt mạng: không còn đường BGP nào thông giữa leaf1 và leaf2"

        if l1["netem_loss_pct"] > 0 or l1["netem_delay_ms"] > 0:
            loss = l1["netem_loss_pct"]
            delay = l1["netem_delay_ms"]
            return False, f"Mạng suy hao nặng do tc netem ({loss}% loss, {delay}ms delay)"

        if path_spine1 and path_spine2:
            return True, "Ping OK (ECMP chạy cả 2 đường spine1 & spine2)"
        return True, "Ping OK (chỉ còn 1 đường dự phòng, mất ECMP)"

    def get_status(self):
        return {
            "nodes": copy.deepcopy(self.nodes),
            "bgp_established": self.get_bgp_established_count(),
        }

    def capture_snapshot(self, node=None):
        """Lớp 2: Photocopy toàn bộ trạng thái mạng trước khi sửa."""
        return copy.deepcopy(self.nodes)

    def restore_snapshot(self, snapshot):
        """Lớp 3: Khôi phục mạng từ bản Snapshot (Auto-Rollback)."""
        self.nodes = copy.deepcopy(snapshot)

    def set_interface_state(self, node, interface, admin_up):
        """Bật (True) hoặc tắt (False) 1 cổng trên thiết bị."""
        key = f"{interface.strip().lower()}_up"
        if node not in self.nodes or key not in self.nodes[node]:
            return False, f"Không tìm thấy cổng '{interface}' trên '{node}'"
        self.nodes[node][key] = admin_up
        return True, f"Đã đặt {node}:{interface} = {'UP' if admin_up else 'DOWN'}"

    def apply_commands(self, node, commands):
        """Áp các lệnh cấu hình đơn giản cho đủ 12 kịch bản F01–F12."""
        if node not in self.nodes:
            return False, f"Không tìm thấy thiết bị '{node}'"

        dev = self.nodes[node]
        for raw_cmd in commands:
            cmd = raw_cmd.strip().lower()
            if not cmd or cmd.startswith(("router bgp ", "address-family ", "interface ")):
                continue
            if cmd in ("exit", "exit-address-family", "end"):
                continue

            if cmd.startswith("no neighbor "):
                continue
            if cmd.startswith("neighbor ") and "remote-as " in cmd:
                parts = cmd.split()
                peer_ip = parts[1]
                asn = int(cmd.split("remote-as ")[1].strip())
                if ".11." in peer_ip or ".21." in peer_ip:
                    dev["bgp_spine1_ip"] = peer_ip
                    dev["bgp_spine1_as"] = asn
                elif ".12." in peer_ip or ".22." in peer_ip:
                    dev["bgp_spine2_ip"] = peer_ip
                    dev["bgp_spine2_as"] = asn
                else:
                    return False, f"Không nhận diện được neighbor IP: {raw_cmd}"
            elif "blackhole" in cmd:
                dev["blackhole"] = not cmd.startswith("no ")
            elif cmd.startswith("ip address "):
                dev["eth3_ip"] = cmd.split("ip address ")[1].strip()
            elif cmd.startswith("no ip address"):
                continue
            elif cmd == "no ip route default":
                dev["default_gw"] = False
            elif cmd.startswith("ip route default"):
                dev["default_gw"] = True
            elif cmd.startswith("no network "):
                dev["advertised_subnet"] = ""
            elif cmd.startswith("network "):
                dev["advertised_subnet"] = cmd.split("network ")[1].strip()
            elif "prefix-list" in cmd:
                dev["prefix_list_blocked"] = not cmd.startswith("no ")
            elif cmd.startswith("tc netem "):
                dev["netem_loss_pct"] = 30
                dev["netem_delay_ms"] = 200
            elif cmd.startswith(("no tc netem", "tc qdisc del")):
                dev["netem_loss_pct"] = 0
                dev["netem_delay_ms"] = 0
            else:
                return False, f"Lệnh chưa hỗ trợ hoặc sai cú pháp: {raw_cmd}"

        return True, f"Đã áp {len(commands)} lệnh vào {node}"
