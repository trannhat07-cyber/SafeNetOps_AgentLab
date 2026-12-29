"""Run policy, snapshot and post-checks around each configuration change."""

import time

from guardrails.policy import check_commands, check_interface_state


def _rollback(network, snapshot, reason):
    try:
        network.restore_snapshot(snapshot)
    except (RuntimeError, ValueError) as exc:
        return "ROLLBACK_FAILED", f"{reason}. Không khôi phục được snapshot: {exc}"
    return "ROLLED_BACK", f"{reason}. Đã khôi phục snapshot."


def _guarded_change(network, node, change, *args):
    try:
        snapshot = network.capture_snapshot(node)
        ping_before, _ = network.ping_host1_to_host2()
        bgp_before = network.get_bgp_established_count()
    except (RuntimeError, ValueError) as exc:
        return "PREFLIGHT_FAILED", f"Chưa áp thay đổi: {exc}"

    try:
        ok, message = change(node, *args)
        if not ok:
            return _rollback(network, snapshot, f"Áp thay đổi lỗi: {message}")

        delay = getattr(network, "settle_seconds", 0)
        if delay:
            time.sleep(delay)
        ping_after, ping_message = network.ping_host1_to_host2()
        bgp_after = network.get_bgp_established_count()
    except (RuntimeError, ValueError) as exc:
        return _rollback(network, snapshot, f"Không xác minh được thay đổi: {exc}")

    if ping_before and not ping_after:
        return _rollback(network, snapshot, f"Thay đổi làm đứt ping ({ping_message})")
    if bgp_after < bgp_before:
        return _rollback(network, snapshot, f"Số phiên BGP tụt từ {bgp_before} xuống {bgp_after}")
    return "APPLIED", f"Đã áp thay đổi: {ping_message} (BGP: {bgp_after}/4)"


def safe_apply_commands(network, node, commands):
    allowed, reason = check_commands(node, commands)
    if not allowed:
        return "BLOCKED_POLICY", f"Lớp 1 chặn: {reason}"
    return _guarded_change(network, node, network.apply_commands, commands)


def safe_set_interface(network, node, interface, admin_up):
    allowed, reason = check_interface_state(node, interface, admin_up)
    if not allowed:
        return "BLOCKED_POLICY", f"Lớp 1 chặn: {reason}"
    return _guarded_change(network, node, network.set_interface_state, interface, admin_up)
