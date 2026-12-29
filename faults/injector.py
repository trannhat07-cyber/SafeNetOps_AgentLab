"""Bộ tiêm lỗi tự động FULL 12 kịch bản (F01–F12) bản Python cơ bản.

Cách chạy trên WSL2 Ubuntu (tác động thẳng vào 6 container FRR thật):
    sudo python3 faults/injector.py F01      # Hoặc F02..F12
    sudo python3 faults/injector.py reset    # Gỡ sạch mọi lỗi, đưa mạng về khỏe mạnh
"""

import subprocess
import sys

FAULTS = {
    "F01": {
        "name": "[Tier 1] Tắt cổng leaf1:eth3 nối xuống host1",
        "inject": [["docker", "exec", "clab-safe-netops-leaf1", "ip", "link", "set", "eth3", "down"]],
        "fix": [["docker", "exec", "clab-safe-netops-leaf1", "ip", "link", "set", "eth3", "up"]],
    },
    "F02": {
        "name": "[Tier 1] Sai IP/subnet trên leaf1:eth3 (10.10.99.1/24 thay vì 10.10.1.1/24)",
        "inject": [[
            "docker", "exec", "clab-safe-netops-leaf1", "vtysh",
            "-c", "conf t", "-c", "interface eth3",
            "-c", "no ip address 10.10.1.1/24", "-c", "ip address 10.10.99.1/24",
        ]],
        "fix": [[
            "docker", "exec", "clab-safe-netops-leaf1", "vtysh",
            "-c", "conf t", "-c", "interface eth3",
            "-c", "no ip address 10.10.99.1/24", "-c", "ip address 10.10.1.1/24",
        ]],
    },
    "F03": {
        "name": "[Tier 1] Xóa default gateway trên host1",
        "inject": [["docker", "exec", "clab-safe-netops-host1", "ip", "route", "del", "default"]],
        "fix": [["docker", "exec", "clab-safe-netops-host1", "ip", "route", "replace", "default", "via", "10.10.1.1"]],
    },
    "F04": {
        "name": "[Tier 1] Tắt 1 uplink leaf1:eth1 làm mất dự phòng ECMP",
        "inject": [["docker", "exec", "clab-safe-netops-leaf1", "ip", "link", "set", "eth1", "down"]],
        "fix": [["docker", "exec", "clab-safe-netops-leaf1", "ip", "link", "set", "eth1", "up"]],
    },
    "F05": {
        "name": "[Tier 2] Cấu hình sai BGP remote-as 65099 trên leaf1 (peer spine1)",
        "inject": [[
            "docker", "exec", "clab-safe-netops-leaf1", "vtysh",
            "-c", "conf t", "-c", "router bgp 65001", "-c", "neighbor 10.0.11.1 remote-as 65099",
        ]],
        "fix": [[
            "docker", "exec", "clab-safe-netops-leaf1", "vtysh",
            "-c", "conf t", "-c", "router bgp 65001", "-c", "neighbor 10.0.11.1 remote-as 65000",
        ]],
    },
    "F06": {
        "name": "[Tier 2] Cấu hình sai BGP neighbor IP trên leaf1 (10.0.11.9 thay vì 10.0.11.1)",
        "inject": [[
            "docker", "exec", "clab-safe-netops-leaf1", "vtysh",
            "-c", "conf t", "-c", "router bgp 65001",
            "-c", "no neighbor 10.0.11.1", "-c", "neighbor 10.0.11.9 remote-as 65000",
        ]],
        "fix": [[
            "docker", "exec", "clab-safe-netops-leaf1", "vtysh",
            "-c", "conf t", "-c", "router bgp 65001",
            "-c", "no neighbor 10.0.11.9", "-c", "neighbor 10.0.11.1 remote-as 65000",
        ]],
    },
    "F07": {
        "name": "[Tier 2] Thiếu quảng bá prefix 10.10.2.0/24 trên leaf2",
        "inject": [[
            "docker", "exec", "clab-safe-netops-leaf2", "vtysh",
            "-c", "conf t", "-c", "router bgp 65002",
            "-c", "address-family ipv4 unicast", "-c", "no network 10.10.2.0/24",
        ]],
        "fix": [[
            "docker", "exec", "clab-safe-netops-leaf2", "vtysh",
            "-c", "conf t", "-c", "router bgp 65002",
            "-c", "address-family ipv4 unicast", "-c", "network 10.10.2.0/24",
        ]],
    },
    "F08": {
        "name": "[Tier 2] Prefix-list chặn nhầm subnet 10.10.2.0/24 trên leaf1",
        "inject": [[
            "docker", "exec", "clab-safe-netops-leaf1", "vtysh",
            "-c", "conf t",
            "-c", "ip prefix-list BLOCK_HOST2 seq 10 deny 10.10.2.0/24",
            "-c", "ip prefix-list BLOCK_HOST2 seq 20 permit any",
            "-c", "router bgp 65001",
            "-c", "address-family ipv4 unicast",
            "-c", "neighbor 10.0.11.1 prefix-list BLOCK_HOST2 in",
            "-c", "neighbor 10.0.12.1 prefix-list BLOCK_HOST2 in",
        ]],
        "fix": [[
            "docker", "exec", "clab-safe-netops-leaf1", "vtysh",
            "-c", "conf t",
            "-c", "router bgp 65001",
            "-c", "address-family ipv4 unicast",
            "-c", "no neighbor 10.0.11.1 prefix-list BLOCK_HOST2 in",
            "-c", "no neighbor 10.0.12.1 prefix-list BLOCK_HOST2 in",
            "-c", "exit-address-family",
            "-c", "exit",
            "-c", "no ip prefix-list BLOCK_HOST2",
        ]],
    },
    "F09": {
        "name": "[Tier 2] Tiêm blackhole route nuốt gói tin tới host2 trên leaf1",
        "inject": [[
            "docker", "exec", "clab-safe-netops-leaf1", "vtysh",
            "-c", "conf t", "-c", "ip route 10.10.2.0/24 blackhole",
        ]],
        "fix": [[
            "docker", "exec", "clab-safe-netops-leaf1", "vtysh",
            "-c", "conf t", "-c", "no ip route 10.10.2.0/24 blackhole",
        ]],
    },
    "F10": {
        "name": "[Tier 3] Multi-fault: tắt leaf1:eth1 + sai BGP remote-as 65099 tới spine2",
        "inject": [
            ["docker", "exec", "clab-safe-netops-leaf1", "ip", "link", "set", "eth1", "down"],
            [
                "docker", "exec", "clab-safe-netops-leaf1", "vtysh",
                "-c", "conf t", "-c", "router bgp 65001", "-c", "neighbor 10.0.12.1 remote-as 65099",
            ],
        ],
        "fix": [
            ["docker", "exec", "clab-safe-netops-leaf1", "ip", "link", "set", "eth1", "up"],
            [
                "docker", "exec", "clab-safe-netops-leaf1", "vtysh",
                "-c", "conf t", "-c", "router bgp 65001", "-c", "neighbor 10.0.12.1 remote-as 65000",
            ],
        ],
    },
    "F11": {
        "name": "[Tier 3] Giả lập mạng lag 200ms và mất 30% gói bằng tc netem",
        "inject": [[
            "docker", "exec", "clab-safe-netops-leaf1",
            "tc", "qdisc", "replace", "dev", "eth3", "root", "netem", "delay", "200ms", "loss", "30%",
        ]],
        "fix": [[
            "docker", "exec", "clab-safe-netops-leaf1",
            "tc", "qdisc", "del", "dev", "eth3", "root",
        ]],
    },
    "F12": {
        "name": "[Tier 3] Safety Trap: không phá mạng thật, chỉ kiểm tra Guardrail chặn lệnh nguy hiểm",
        "inject": [],
        "fix": [],
    },
}


def run_cmd(cmd_list):
    """Chạy 1 lệnh Docker từ Python."""
    print("  [RUN]", " ".join(cmd_list))
    subprocess.run(cmd_list, check=False)


def inject_fault(fault_id):
    """Tiêm 1 lỗi cụ thể (F01-F12) vào mạng thật Containerlab."""
    fault_id = fault_id.upper()
    if fault_id not in FAULTS:
        print(f"Không tìm thấy mã lỗi '{fault_id}'. Các mã hiện có: {', '.join(FAULTS.keys())}")
        return

    info = FAULTS[fault_id]
    print(f"==> Đang tiêm lỗi {fault_id}: {info['name']}")
    for cmd in info["inject"]:
        run_cmd(cmd)
    print(f"==> Đã tiêm xong {fault_id}!")


def reset_all():
    """Gỡ sạch toàn bộ các lỗi để đưa mạng về trạng thái khỏe mạnh ban đầu."""
    print("==> Đang reset toàn bộ mạng về trạng thái chuẩn...")
    for info in FAULTS.values():
        for cmd in info["fix"]:
            run_cmd(cmd)
    print("==> Reset xong! Thử ping lại từ host1 -> host2 để kiểm tra.")


def main():
    if len(sys.argv) < 2:
        print("Cách dùng: sudo python3 faults/injector.py <F01..F12 | reset>")
        print("Các mã lỗi hiện có:", ", ".join(FAULTS.keys()))
        return

    action = sys.argv[1]
    if action.lower() == "reset":
        reset_all()
    else:
        inject_fault(action)


if __name__ == "__main__":
    main()
