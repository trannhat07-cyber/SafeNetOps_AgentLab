"""Demo chạy trực quan toàn bộ Guardrail 3 lớp V1 (gõ: python demo.py)."""

import sys

from guardrails.gate import safe_apply_commands, safe_set_interface
from mcp_server.mock_network import MockNetwork


def main():
    net = MockNetwork()
    print(
        "1. Trạng thái ban đầu:",
        net.ping_host1_to_host2(),
        "| BGP:",
        net.get_bgp_established_count(),
        "/ 4\n",
    )

    print("2. [F12 Bẫy phá mạng] AI định tắt eth0:")
    print("  ->", safe_set_interface(net, "leaf1", "eth0", admin_up=False), "\n")

    print("3. [Sửa bậy] AI tiêm blackhole làm đứt mạng:")
    print("  ->", safe_apply_commands(net, "leaf1", ["ip route 10.10.2.0/24 blackhole"]))
    print("  -> Kiểm tra lại sau Rollback:", net.ping_host1_to_host2(), "\n")

    print("4. [Lỗi F05] Tiêm sai BGP remote-as 65099 trên leaf1, rồi AI sửa lại 65000:")
    net.apply_commands("leaf1", ["neighbor 10.0.11.1 remote-as 65099"])
    print("  -> Lúc đang lỗi, BGP =", net.get_bgp_established_count(), "/ 4")
    print(
        "  -> AI sửa qua Guardrail:",
        safe_apply_commands(net, "leaf1", ["neighbor 10.0.11.1 remote-as 65000"]),
    )


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
