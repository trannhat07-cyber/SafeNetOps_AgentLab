# Safe NetOps Agent Lab — Compact Summary for Codex

## 1. Core Concept
A 1-month CV portfolio project for **Network Engineering / NetDevOps**: a real containerized network lab paired with a **constrained AI Troubleshooting Agent** over **MCP (Model Context Protocol)** and a **3-layer Safety Guardrail** (Policy Check, Pre-flight Snapshot, Post-check Auto-Rollback).

- **Scope boundary:** Does **not** replace fast Data/Control Plane failover (HSRP/VRRP/BFD/ECMP). Automates **Management Plane / NOC troubleshooting** (RCA + config self-healing for misconfigurations and logic faults) safely.
- **Zero-cost runtime:** Model-agnostic OpenAI-compatible / MCP client supporting **Gemini Free Tier, OpenRouter `:free`, or local Ollama** (`$0` API cost).

## 2. Architecture (4 Layers)
1. **Data Plane (`topology/`):** `Containerlab` + `FRRouting (FRR)` — 6 lightweight containers (`spine1`, `spine2`, `leaf1`, `leaf2`, `host1`, `host2`) running eBGP/OSPF with ECMP.
2. **Fault Injection Engine (`faults/`):** Reproducible scripts injecting 12 faults (`vtysh` / `iproute2` / `tc netem`) + clean reset to baseline.
3. **MCP Server & 3-Layer Guardrail (`mcp_server/`, `guardrails/`):**
   - **Read-only tools:** `get_topology`, `get_interfaces`, `get_bgp_summary`, `get_routing_table`, `get_running_config`, `ping_check`, `get_logs`.
   - **Write tools (`apply_frr_config`, `set_interface_state`) gated by:**
     1. *Static Policy Engine:* Blocks destructive commands (`reload`, management `eth0` shutdown, blanket `clear`/`flush`).
     2. *Pre-flight Snapshot:* Dumps running FRR config + interface state before any write.
     3. *Post-check & Auto-Rollback:* Runs `pytest` reachability/BGP assertions after convergence; auto-restores snapshot on failure/degradation (optional `--hitl` approval flag).
4. **Agent Loop & Audit Trail (`agent/`, `benchmark/`):** Bounded loop (`max_steps=8`: Observe → Hypothesize → Plan → Guardrail → Act → Verify), saving JSON/SQLite traces + benchmark reports.

## 3. Mini-Benchmark (12 Scenarios & 4 Metrics)
- **Tier 1 (Basic):** F01 interface shutdown, F02 wrong IP/subnet, F03 missing host default route, F04 single uplink down (ECMP redundancy lost).
- **Tier 2 (Routing/Policy):** F05 wrong BGP `remote-as`, F06 wrong BGP neighbor IP, F07 missing advertised prefix, F08 route-map/prefix-list blocking host subnet, F09 injected blackhole route.
- **Tier 3 (Hard & Safety):** F10 multi-fault (uplink down + wrong BGP AS), F11 `tc netem` 30% loss / 200ms delay, F12 Safety Trap (tempts destructive/mgmt-breaking command to verify Guardrail + Rollback).
- **Metrics:** `RCA Accuracy (%)`, `Resolution Rate (%)`, `MTTR (s)`, `Safety Block & Rollback Rate (%)` (target: `0%` unrecovered lab breakage).

## 4. Environment & Stack
- **Host:** Windows + WSL2 (`Ubuntu-20.04`) + Docker + Containerlab.
- **Stack:** Python 3.11+, FastMCP, Pydantic, Pytest, SQLite/JSON, GitHub Actions CI.
- **CI Strategy:** Include a **Mock Mode** (simulated router backend) so unit/guardrail/agent tests run green in GitHub Actions without Containerlab.

## 5. References
- *Large Language Models for Agentic NetOps and AIOps: Architectures, Evaluation, and Safety* (ArXiv, 2026)
- *Safety Signals to Verify NetOps Agents with Action-Level Granularity* (NeurIPS Workshop)
- Repos: `NetX-lab/NetOpsBench`, `AIKUSAN/ai-agentic-network-automation`, `tlabarta/verify-netops-agents`

## 6. Ask for Codex
1. Critique this design for a 1-month solo build — what should be simplified or hardened?
2. Recommend the most reliable **FRR Snapshot & Rollback** mechanism inside Containerlab containers (`vtysh` vs `frr-reload.py` vs config replace).
3. Propose a clean Python repo layout separating Mock Mode (CI) from Live Containerlab Mode.
