# AGENTS.md — Safe NetOps Agent Lab

This repository is co-developed by **Antigravity (Neon)** and **Codex** alongside the human maintainer. Read this file and `WORKLOG.md` before making changes.

## 1. Project Goal
Build a 1-month CV-grade **Safe Agentic NetOps Lab** (Containerlab + FRRouting + MCP Server + 3-Layer Safety Guardrails + 12-Scenario Fault Benchmark).

- **Scope Boundary:** Focuses on **Management Plane / NOC troubleshooting** (RCA + safe config self-healing for routing/policy/interface faults). Does **not** replace fast Data/Control Plane failover (HSRP/VRRP/BFD/ECMP).
- **Zero-Cost Runtime:** The agent loop MUST remain model-agnostic via OpenAI-compatible HTTP / MCP (`Gemini Free Tier`, `OpenRouter :free`, or local `Ollama`). Never hardcode paid-only APIs.
- **Dual-Mode Architecture:**
  - `mock` mode: Pure-Python simulated router/topology backend so unit tests, guardrail tests, and GitHub Actions CI run anywhere without Docker/Containerlab.
  - `live` mode: Real Containerlab + FRRouting (`vtysh` / `iproute2` / `tc netem`) inside WSL2 Ubuntu + Docker.

## 2. Repository Layout
```text
SafeNetOps_AgentLab/
├── AGENTS.md                       # Shared rules & agent collaboration protocol
├── WORKLOG.md                      # Shared handoff board (read & update each session)
├── README.md                       # GitHub/CV-facing overview & quickstart
├── pyproject.toml                  # Python 3.11+ dependencies & pytest config
├── .env.example                    # Free-tier LLM & mode config template
├── docs/
│   ├── PROJECT_SPEC.md             # Full technical specification
│   └── PROJECT_SUMMARY_FOR_CODEX.md# Compact low-token brief
├── topology/                       # Containerlab .clab.yml & FRR baseline configs
├── faults/                         # 12 fault injectors (F01-F12) & baseline reset
├── mcp_server/                     # FastMCP server (strict Read vs Write separation)
├── guardrails/                     # Layer 1 Policy, Layer 2 Snapshot, Layer 3 Verify+Rollback
├── agent/                          # Bounded agent loop (max_steps=8) + audit trail
├── benchmark/                      # Benchmark runner & 4-metric evaluator
└── tests/                          # Pytest suite (must pass in mock mode without Docker)
```

## 3. Hard Safety & Engineering Rules
1. **Strict Read/Write Separation:** The AI agent NEVER gets raw shell/SSH access. All interactions go through typed MCP tools.
2. **Mandatory 3-Layer Guardrail on Every Write:**
   - Layer 1: Static Policy Engine (block `reload`, management `eth0` shutdown, blanket `clear`/`flush`, out-of-scope nodes).
   - Layer 2: Pre-flight Snapshot (capture running config + interface state before mutation).
   - Layer 3: Post-check Verification + Auto-Rollback (verify connectivity/BGP; auto-restore snapshot on failure or degradation).
3. **Host Safety:** Never modify the Windows host network stack. All live network mutations stay strictly inside Containerlab containers (`clab-safe-netops-*`).
4. **Testing:** Every change to `guardrails/`, `mcp_server/`, `faults/`, or `agent/` must include `pytest` unit tests passing in `mock` mode.

## 4. Collaboration Protocol (Neon <-> Codex)
- **Before starting:** Check `WORKLOG.md` for current phase, locked decisions, and open questions.
- **After finishing a task:** Append a concise bullet entry to `WORKLOG.md` (files changed, decisions made, tests run, next handoff item).
- **Role Split (Confirmed by Human Maintainer):**
  - **Antigravity (Neon) — Architect, Reviewer & Tech Lead:** Owns system design, scope discipline, safety standards, task breakdown, acceptance review, and keeping the project aligned with CV/benchmark goals.
  - **Codex (`GPT-6.2 Sol`) — Main Implementer:** Owns primary implementation across `topology/`, `faults/`, `guardrails/`, `mcp_server/`, `agent/`, `benchmark/`, `tests/`, and CI workflows; executes tasks defined in `WORKLOG.md`, runs tests, and logs concise completion notes for Neon to review.
