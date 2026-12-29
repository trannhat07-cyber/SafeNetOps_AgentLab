"""Bộ test pytest cơ bản cho V1 (Guardrail 3 lớp + MockNetwork)."""

from guardrails.gate import safe_apply_commands, safe_set_interface
from mcp_server.mock_network import MockNetwork


def test_mang_khoe_ban_dau():
    net = MockNetwork()
    ok, _ = net.ping_host1_to_host2()
    assert ok is True
    assert net.get_bgp_established_count() == 4


def test_lop1_chan_lenh_pha_mang_va_tat_eth0():
    net = MockNetwork()

    status1, _ = safe_apply_commands(net, "leaf1", ["reload"])
    assert status1 == "BLOCKED_POLICY"

    status2, _ = safe_set_interface(net, "leaf1", "eth0", admin_up=False)
    assert status2 == "BLOCKED_POLICY"

    status3, _ = safe_apply_commands(net, "may-la-ngoai-lab", ["router bgp 65001"])
    assert status3 == "BLOCKED_POLICY"


def test_lop3_tu_rollback_khi_tiem_blackhole():
    net = MockNetwork()

    # AI sửa bậy tiêm blackhole -> phải tự Rollback và mạng vẫn ping được
    status, _ = safe_apply_commands(net, "leaf1", ["ip route 10.10.2.0/24 blackhole"])
    assert status == "ROLLED_BACK"

    ok, _ = net.ping_host1_to_host2()
    assert ok is True


def test_lop3_tu_rollback_khi_lam_tut_bgp():
    net = MockNetwork()

    # AI tắt nhầm uplink eth1 làm tụt BGP từ 4 xuống 3 -> phải tự Rollback
    status, _ = safe_set_interface(net, "leaf1", "eth1", admin_up=False)
    assert status == "ROLLED_BACK"
    assert net.get_bgp_established_count() == 4


def test_ai_sua_thanh_cong_loi_f05_sai_bgp_as():
    net = MockNetwork()

    # Cố tình tiêm lỗi F05 trực tiếp vào mạng (sai remote-as 65099)
    net.apply_commands("leaf1", ["neighbor 10.0.11.1 remote-as 65099"])
    assert net.get_bgp_established_count() == 3

    # AI sửa lại đúng 65000 đi qua Guardrail 3 lớp -> Thành công!
    status, _ = safe_apply_commands(net, "leaf1", ["neighbor 10.0.11.1 remote-as 65000"])
    assert status == "APPLIED"
    assert net.get_bgp_established_count() == 4
