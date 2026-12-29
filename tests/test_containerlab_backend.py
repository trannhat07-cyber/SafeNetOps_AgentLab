"""Offline checks for the Live Docker adapter and its V1 entry points."""

import json
import subprocess

import pytest

from agent import simple_agent
from guardrails.gate import safe_apply_commands, safe_set_interface
from mcp_server.containerlab_backend import ContainerlabNetwork


def fake_docker(monkeypatch, respond):
    calls = []

    def run(command, **kwargs):
        calls.append((command, kwargs))
        index = command.index("exec") + 1
        if command[index] == "-i":
            index += 1
        code, out, err = respond(command[index], command[index + 1:], kwargs["input"])
        return subprocess.CompletedProcess(command, code, out, err)

    monkeypatch.setattr(subprocess, "run", run)
    return calls


def bgp_output(*states):
    peers = {f"10.0.0.{i}": {"state": state, "remoteAs": 65000} for i, state in enumerate(states, 1)}
    return json.dumps({"ipv4Unicast": {"peers": peers}})


def address_output(up=True):
    flags = "UP,LOWER_UP" if up else "BROADCAST"
    return (
        "1: lo: <LOOPBACK,UP,LOWER_UP> mtu 65536\n"
        "2: eth0@if11: <UP,LOWER_UP> mtu 1500\n"
        f"3: eth1@if12: <{flags}> mtu 1500\n"
        "    inet 10.0.11.2/30 scope global eth1\n"
    )


@pytest.mark.parametrize("use_wsl", [False, True])
def test_ping_uses_scoped_command_and_parses_loss(monkeypatch, use_wsl):
    def respond(node, args, _):
        assert node == "clab-safe-netops-host1"
        assert args == ["ping", "-c", "3", "-W", "1", "10.10.2.10"]
        return 1, "3 packets transmitted, 0 packets received, 100% packet loss\n", ""

    calls = fake_docker(monkeypatch, respond)
    ok, detail = ContainerlabNetwork(use_wsl=use_wsl).ping_host1_to_host2()
    assert not ok and "100% packet loss" in detail
    command, kwargs = calls[0]
    prefix = ["wsl.exe", "--exec", "docker"] if use_wsl else ["docker"]
    assert command[:len(prefix)] == prefix
    assert kwargs["check"] is False and kwargs["timeout"] > 0


def test_status_lists_interfaces_bgp_routes_and_blackholes(monkeypatch):
    def respond(node, args, _):
        if args == ["ip", "addr", "show"]:
            return 0, address_output(up=False), ""
        if args == ["ip", "route", "show"]:
            return 0, "blackhole 10.10.2.0/24\n", ""
        assert args == ["vtysh", "-c", "show ip bgp summary json"]
        assert "host" not in node
        states = ("Established", "Active") if node.endswith("leaf1") else ("Established",) * 2
        return 0, bgp_output(*states), ""

    fake_docker(monkeypatch, respond)
    network = ContainerlabNetwork(use_wsl=False)
    status = network.get_status()
    assert len(status["nodes"]) == 6
    assert status["bgp_established"] == network.get_bgp_established_count() == 3
    leaf = status["nodes"]["leaf1"]
    assert leaf["interfaces"]["eth1"]["admin_up"] is False
    assert leaf["interfaces"]["eth1"]["ipv4"] == ["10.0.11.2/30"]
    assert leaf["missing_data_ports"] == ["eth2", "eth3"]
    assert leaf["blackhole_routes"] == ["blackhole 10.10.2.0/24"]


def test_live_writes_use_config_context_and_lab_data_ports(monkeypatch):
    calls = fake_docker(monkeypatch, lambda *_: (0, "", ""))
    network = ContainerlabNetwork(use_wsl=False)
    assert network.apply_commands("leaf1", ["neighbor 10.0.11.1 remote-as 65000"])[0]
    assert calls[0][0][2:] == [
        "clab-safe-netops-leaf1", "vtysh", "-c", "configure terminal", "-c", "router bgp 65001",
        "-c", "neighbor 10.0.11.1 remote-as 65000", "-c", "exit",
    ]
    assert network.apply_commands("leaf1", ["no ip route 10.10.2.0/24 blackhole"])[0]
    assert calls[1][0][-2:] == ["-c", "no ip route 10.10.2.0/24 blackhole"]
    assert network.set_interface_state("host1", "eth1", True)[0]
    assert calls[2][0][2:] == ["clab-safe-netops-host1", "ip", "link", "set", "eth1", "up"]

    assert not network.apply_commands("outside", ["router bgp 65000"])[0]
    assert not network.apply_commands("leaf1", ["router bgp 65000"])[0]
    assert not network.set_interface_state("leaf1", "eth0", False)[0]
    assert not network.set_interface_state("leaf1", "eth1", "false")[0]
    assert len(calls) == 3


def test_guardrail_restores_running_config_and_interface(monkeypatch):
    baseline = "!\nrouter bgp 65001\nexit\n!\nend\n"
    changed = "!\nip route 10.10.2.0/24 blackhole\nrouter bgp 65001\nexit\n!\nend\n"
    state = {"config": baseline, "interface_up": True, "saved": None}

    def respond(node, args, input_text):
        if args[:1] == ["ping"]:
            if state["config"] == baseline:
                return 0, "3 packets transmitted, 3 received, 0% packet loss\n", ""
            return 1, "3 packets transmitted, 0 received, 100% packet loss\n", ""
        if args[-1] == "show ip bgp summary json":
            return 0, bgp_output("Established", "Established"), ""
        assert node == "clab-safe-netops-leaf1"
        if args == ["ip", "addr", "show"]:
            return 0, address_output(state["interface_up"]), ""
        if args[-1] == "show running-config":
            return 0, "Building configuration...\n\nCurrent configuration:\n" + state["config"], ""
        if args[-1] == "ip route 10.10.2.0/24 blackhole":
            state.update(config=changed, interface_up=False)
        elif args[0] == "mktemp":
            return 0, "/tmp/safenetops-rollback.ABC123\n", ""
        elif args[0] == "tee":
            state["saved"] = input_text
        elif args[0] == "/usr/lib/frr/frr-reload.py":
            assert args[1] == "--reload"
            state["config"] = state["saved"]
        elif args == ["ip", "link", "set", "eth1", "up"]:
            state["interface_up"] = True
        else:
            assert args == ["rm", "-f", "--", "/tmp/safenetops-rollback.ABC123"]
        return 0, "", ""

    calls = fake_docker(monkeypatch, respond)
    network = ContainerlabNetwork(use_wsl=False)
    network.settle_seconds = 0
    status, _ = safe_apply_commands(network, "leaf1", ["ip route 10.10.2.0/24 blackhole"])
    assert status == "ROLLED_BACK"
    assert state == {"config": baseline, "interface_up": True, "saved": baseline}
    assert any(command[2:5] == ["-i", "clab-safe-netops-leaf1", "tee"] for command, _ in calls)


def test_failed_snapshot_blocks_any_write(monkeypatch):
    calls = fake_docker(monkeypatch, lambda *_: (125, "", "Docker offline"))
    status, detail = safe_set_interface(ContainerlabNetwork(use_wsl=False), "leaf1", "eth1", True)
    assert status == "PREFLIGHT_FAILED" and "Docker offline" in detail
    assert len(calls) == 1


def test_rollback_failure_is_reported(monkeypatch):
    network = ContainerlabNetwork(use_wsl=False)
    network.settle_seconds = 0
    monkeypatch.setattr(network, "capture_snapshot", lambda node: {node: {}})
    monkeypatch.setattr(network, "ping_host1_to_host2", lambda: (True, "ok"))
    monkeypatch.setattr(network, "get_bgp_established_count", lambda: 4)
    monkeypatch.setattr(network, "set_interface_state", lambda *args: (False, "write failed"))

    def restore(_):
        raise RuntimeError("restore failed")

    monkeypatch.setattr(network, "restore_snapshot", restore)
    status, detail = safe_set_interface(network, "leaf1", "eth1", True)
    assert status == "ROLLBACK_FAILED" and "restore failed" in detail


@pytest.mark.parametrize("mode", ["mock", "live"])
def test_agent_selects_backend_and_runs_same_tool_loop(monkeypatch, tmp_path, mode):
    class Lab:
        def get_status(self):
            return {"nodes": {}, "bgp_established": 4}

        def ping_host1_to_host2(self):
            return True, "ping ok"

        def get_bgp_established_count(self):
            return 4

        def apply_commands(self, node, commands):
            assert mode == "mock" and node == "leaf1"
            assert commands == ["ip route 10.10.2.0/24 blackhole"]

    replies = iter([
        {"role": "assistant", "tool_calls": [
            {"id": "read", "function": {"name": "get_network_status", "arguments": "{}"}},
        ]},
        {"role": "assistant", "content": "Done"},
    ])
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("LAB_MODE", mode)
    monkeypatch.setenv("AGENT_MAX_STEPS", "2")
    selected = "ContainerlabNetwork" if mode == "live" else "MockNetwork"
    monkeypatch.setattr(simple_agent, selected, Lab)
    monkeypatch.setattr(simple_agent, "call_llm", lambda messages: next(replies))
    simple_agent.run_agent("F09")
    [audit] = (tmp_path / "audit_logs").glob("*.json")
    run = json.loads(audit.read_text(encoding="utf-8"))
    assert run["lab_mode"] == mode and run["resolved"]
    assert run["steps"][0]["result"]["bgp_established"] == 4
