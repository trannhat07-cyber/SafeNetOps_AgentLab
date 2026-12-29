"""Live network adapter for the six nodes in topology/lab.clab.yml."""

import json
import os
import subprocess

from guardrails.policy import ALLOWED_NODES, check_interface_state

ROUTER_ASNS = {"spine1": 65000, "spine2": 65000, "leaf1": 65001, "leaf2": 65002}
BGP_PEERS = {
    "spine1": ("10.0.11.2", "10.0.21.2"),
    "spine2": ("10.0.12.2", "10.0.22.2"),
    "leaf1": ("10.0.11.1", "10.0.12.1"),
    "leaf2": ("10.0.21.1", "10.0.22.1"),
}
HOST_PREFIXES = ("10.10.1.0/24", "10.10.2.0/24")
DATA_PORTS = {
    "spine1": ("eth1", "eth2"), "spine2": ("eth1", "eth2"),
    "leaf1": ("eth1", "eth2", "eth3"), "leaf2": ("eth1", "eth2", "eth3"),
    "host1": ("eth1",), "host2": ("eth1",),
}


class ContainerlabNetwork:
    """Use Docker directly on Linux and through WSL on Windows."""

    settle_seconds = 3

    def __init__(self, use_wsl=None):
        if use_wsl is None:
            use_wsl = os.name == "nt"
        self.docker = ["docker"]
        if use_wsl:
            self.docker = ["wsl.exe", "--exec", "docker"]

    def _exec(self, node, args, input_text=None, allowed_codes=(0,)):
        if node not in ALLOWED_NODES:
            raise ValueError(f"Node outside the lab: {node}")
        command = [*self.docker, "exec"]
        if input_text is not None:
            command.append("-i")
        command.extend([f"clab-safe-netops-{node}", *args])
        try:
            result = subprocess.run(
                command, input=input_text, capture_output=True, text=True,
                encoding="utf-8", timeout=20, check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError(f"{node}: {args[0]} could not run: {exc}") from exc
        if result.returncode not in allowed_codes:
            detail = result.stderr.strip() or result.stdout.strip()
            raise RuntimeError(f"{node}: {args[0]} exited {result.returncode}: {detail}")
        return result

    def ping_host1_to_host2(self):
        result = self._exec(
            "host1", ["ping", "-c", "3", "-W", "1", "10.10.2.10"],
            allowed_codes=(0, 1),
        )
        for line in result.stdout.splitlines():
            if "packets transmitted" in line and "packet loss" in line:
                return result.returncode == 0, line.strip()
        raise RuntimeError(f"host1: ping returned no packet statistics: {result.stderr.strip()}")

    def _bgp_peers(self, node):
        result = self._exec(node, ["vtysh", "-c", "show ip bgp summary json"])
        try:
            summary = json.loads(result.stdout)
            peers = summary.get("ipv4Unicast", {}).get("peers", {})
            if isinstance(peers, dict) and all(isinstance(peer, dict) for peer in peers.values()):
                return peers
        except (ValueError, AttributeError) as exc:
            raise RuntimeError(f"{node}: invalid BGP summary JSON") from exc
        raise RuntimeError(f"{node}: invalid BGP peer data")

    def get_bgp_established_count(self):
        count = 0
        for node in ("leaf1", "leaf2"):
            for peer in self._bgp_peers(node).values():
                if peer.get("state") == "Established":
                    count += 1
        return count

    def _interfaces(self, node):
        interfaces = {}
        output = self._exec(node, ["ip", "addr", "show"]).stdout
        for line in output.splitlines():
            if line and line[0].isdigit() and "<" in line and ">" in line:
                name = line.split(": ", 2)[1].split("@", 1)[0]
                flags = line.split("<", 1)[1].split(">", 1)[0].split(",")
                interfaces[name] = {
                    "admin_up": "UP" in flags,
                    "carrier_up": "LOWER_UP" in flags,
                    "ipv4": [],
                }
            elif line.lstrip().startswith("inet ") and interfaces:
                interfaces[name]["ipv4"].append(line.split()[1])
        if not interfaces:
            raise RuntimeError(f"{node}: ip addr show returned no interfaces")
        return interfaces

    def get_status(self):
        nodes = {}
        bgp_count = 0
        for node in ALLOWED_NODES:
            interfaces = self._interfaces(node)
            routes = self._exec(node, ["ip", "route", "show"]).stdout.splitlines()
            peers = self._bgp_peers(node) if node in ROUTER_ASNS else {}
            if node in ("leaf1", "leaf2"):
                bgp_count += sum(peer.get("state") == "Established" for peer in peers.values())
            nodes[node] = {
                "interfaces": interfaces,
                "missing_data_ports": [port for port in DATA_PORTS[node] if port not in interfaces],
                "bgp_peers": peers,
                "routes": routes,
                "blackhole_routes": [route for route in routes if route.startswith("blackhole ")],
            }
        return {"nodes": nodes, "bgp_established": bgp_count}

    def apply_commands(self, node, commands):
        """Translate the V1 BGP and blackhole operations into scoped FRR commands."""
        if node not in ROUTER_ASNS:
            return False, f"FRR configuration is unavailable on {node}"
        if not isinstance(commands, list) or not commands:
            return False, "Expected a nonempty list of FRR commands"

        config = ["vtysh", "-c", "configure terminal"]
        bgp_context = f"router bgp {ROUTER_ASNS[node]}"
        for command in commands:
            if not isinstance(command, str) or len(command.splitlines()) != 1:
                return False, "Expected one FRR command per list entry"
            words = command.lower().split()
            if words == bgp_context.split():
                continue
            if (len(words) == 4 and words[0] == "neighbor" and words[1] in BGP_PEERS[node]
                    and words[2] == "remote-as" and words[3].isascii() and words[3].isdigit()
                    and len(words[3]) <= 10 and 1 <= int(words[3]) <= 4294967295):
                config.extend(["-c", bgp_context, "-c", " ".join(words), "-c", "exit"])
                continue
            route = words[1:] if words[:1] == ["no"] else words
            if (len(route) == 4 and route[:2] == ["ip", "route"]
                    and route[2] in HOST_PREFIXES and route[3] == "blackhole"):
                config.extend(["-c", " ".join(words)])
                continue
            return False, f"Unsupported FRR command for this lab node: {command}"

        if len(config) == 3:
            return False, "No configuration changes requested"
        try:
            result = self._exec(node, config)
        except RuntimeError as exc:
            return False, str(exc)
        for line in (result.stdout + "\n" + result.stderr).splitlines():
            if line.lstrip().startswith("%"):
                return False, line.strip()
        return True, f"FRR configuration applied on {node}"

    def set_interface_state(self, node, interface, admin_up):
        allowed, reason = check_interface_state(node, interface, admin_up)
        if not allowed:
            return False, reason
        interface = interface.strip().lower()
        if interface not in DATA_PORTS[node]:
            return False, f"Interface outside the lab data ports: {node}:{interface}"
        state = "up" if admin_up else "down"
        try:
            self._exec(node, ["ip", "link", "set", interface, state])
        except RuntimeError as exc:
            return False, str(exc)
        return True, f"Set {node}:{interface} {state}"

    def _running_config(self, node):
        output = self._exec(node, ["vtysh", "-c", "show running-config"]).stdout
        _, _, config = output.partition("Current configuration:")
        if not config.rstrip().endswith("\nend"):
            raise RuntimeError(f"{node}: incomplete FRR running config")
        return config.strip() + "\n"

    def capture_snapshot(self, node=None):
        snapshot = {}
        for name in ALLOWED_NODES if node is None else [node]:
            interfaces = self._interfaces(name)
            snapshot[name] = {
                "running_config": self._running_config(name) if name in ROUTER_ASNS else None,
                "interfaces": {
                    port: interfaces[port]["admin_up"]
                    for port in DATA_PORTS[name] if port in interfaces
                },
            }
        return snapshot

    def _restore_config(self, node, config):
        if self._running_config(node) == config:
            return
        path = self._exec(node, ["mktemp", "/tmp/safenetops-rollback.XXXXXX"]).stdout.strip()
        try:
            self._exec(node, ["tee", path], input_text=config)
            self._exec(node, ["/usr/lib/frr/frr-reload.py", "--reload", path])
            if self._running_config(node) != config:
                raise RuntimeError(f"{node}: FRR running config differs from snapshot after reload")
        finally:
            self._exec(node, ["rm", "-f", "--", path])

    def restore_snapshot(self, snapshot):
        errors = []
        for node, saved in snapshot.items():
            if node not in ALLOWED_NODES:
                errors.append(f"Node outside the lab: {node}")
                continue
            if node in ROUTER_ASNS:
                try:
                    self._restore_config(node, saved["running_config"])
                except RuntimeError as exc:
                    errors.append(str(exc))
            try:
                current = self._interfaces(node)
                for port, admin_up in saved["interfaces"].items():
                    if current.get(port, {}).get("admin_up") != admin_up:
                        ok, message = self.set_interface_state(node, port, admin_up)
                        if not ok:
                            errors.append(message)
                restored = self._interfaces(node)
                for port, admin_up in saved["interfaces"].items():
                    if restored.get(port, {}).get("admin_up") != admin_up:
                        errors.append(f"{node}:{port} still differs from snapshot")
            except RuntimeError as exc:
                errors.append(str(exc))
        if errors:
            raise RuntimeError("; ".join(errors))
