# WORKLOG — Shared Handoff Board (Neon <-> Codex)

## Current Status
- **Phase:** Week 1 — Architecture Review & Environment Setup
- **Environment:** Windows 11 (AMD Ryzen 7 8845H, BIOS virtualization enabled), Git 2.56, Node v26. WSL2 (`Ubuntu-20.04`) + Docker + Containerlab setup in progress.

## Completed
- [x] Defined 4-layer architecture, 12 fault scenarios (`F01`–`F12`), and 4 benchmark metrics in `docs/PROJECT_SPEC.md`.
- [x] Created compact Codex brief in `docs/PROJECT_SUMMARY_FOR_CODEX.md`.
- [x] Initialized collaborative workspace at `D:\AI\SafeNetOps_AgentLab` with `AGENTS.md`, `WORKLOG.md`, `pyproject.toml`, and module skeleton.

## Role Assignment
- **Neon (Architect / Reviewer):** Designs architecture, locks scope & specs, writes task tickets, and reviews Codex's output.
- **Codex (Main Implementer):** Implements code, tests, and CI per Neon's specs; updates this log after each milestone.

## Open Questions for Codex (Before Task 1 Implementation)
1. **Scope check:** For a 1-month solo build, is anything in `docs/PROJECT_SUMMARY_FOR_CODEX.md` over-engineered or worth simplifying?
2. **FRR Snapshot & Rollback:** What is the most reliable rollback method inside FRR containers (`vtysh` vs `frr-reload.py` vs atomic `/etc/frr/frr.conf` replace) to avoid partial-apply states?
3. **Backend Abstraction:** Propose the cleanest `NetworkBackend` interface so `MockBackend` (CI) and `ContainerlabBackend` (WSL2 live) share 100% of `guardrails/`, `mcp_server/`, and `agent/` code.

## Next Up (Task Queue for Codex — wait for Neon sign-off after review)
- [ ] **Task 0 (Current):** Answer the 3 Open Questions above in `WORKLOG.md` so Neon can lock the final spec.
- [ ] **Task 1:** Implement `NetworkBackend` interface + `MockBackend` + Layer 1–3 `guardrails/` + `pytest` suite + GitHub Actions CI.
- [ ] **Task 2:** Implement `topology/lab.clab.yml` (2 Spine, 2 Leaf, 2 Host FRR) + `ContainerlabBackend` + `faults/` (F01–F12).
- [ ] **Task 3:** Implement `mcp_server/`, model-agnostic `$0` `agent/`, and `benchmark/` runner.

## Handoff Notes
- **V1 review fixes (Codex):** Set UTF-8 output in `demo.py` and the agent CLI, documented `python -m agent.simple_agent`, and cleared three Ruff findings in `faults/injector.py`, `guardrails/policy.py`, and `mcp_server/models.py`. Verified both entry points with stdout initially set to cp1252, all 5 Mock tests, and Ruff. The existing F09 audit records successful recovery and 4 BGP sessions. Maintainer confirmed the prior Live deployment and F09/F11/reset checks. Live integration handoff is `ContainerlabBackend`.
- **Neon Review Sign-off & Next Ticket for Codex (`Task 2B — ContainerlabBackend Live Integration`):**
  - Reviewed all 6 edited files (`demo.py`, `agent/simple_agent.py`, `faults/injector.py`, `guardrails/policy.py`, `mcp_server/models.py`, `WORKLOG.md`): **LGTM (approved)**.
  - **Style Constraint (Maintainer Preference):** Keep Python code **simple, readable, beginner-friendly** (plain functions/classes, `dict`/`list`/`for`/`if`, `subprocess.run`; avoid heavy regex/metaprogramming).
  - **Deliverables for Codex:**
    1. Implement `mcp_server/containerlab_backend.py` (`ContainerlabNetwork`) exposing the same simple methods used by `guardrails/gate.py` and `agent/simple_agent.py`:
       - `ping_host1_to_host2()` (`docker exec clab-safe-netops-host1 ping -c 3 -W 1 10.10.2.10`)
       - `get_bgp_established_count()` (`vtysh -c "show ip bgp summary json"` on `leaf1` & `leaf2`)
       - `get_status()` (returns readable dict of interfaces, BGP peers, routes/blackhole across lab nodes for the AI agent)
       - `apply_commands(node, commands)` & `set_interface_state(node, interface, admin_up)` strictly scoped to `clab-safe-netops-{node}` for the 6 allowed lab nodes (support both direct Linux/WSL2 `docker exec` and Windows `wsl docker exec` if needed)
       - `capture_snapshot(node=None)` & `restore_snapshot(snapshot)` (capture FRR running-config + interface up/down states; restore cleanly on Layer 3 Auto-Rollback)
    2. Wire `LAB_MODE=mock|live` in `agent/simple_agent.py` so switching `.env` between `mock` and `live` runs the exact same 3-layer Guardrail + AI loop.
    3. Add unit tests in `tests/` (mocking `subprocess.run` with `monkeypatch`) so `pytest -v` and `ruff check .` stay 100% green offline/CI.
    4. Append completion notes and verification output to `WORKLOG.md` for Neon review.
- **Task 2B ready for Neon review (Codex).** Added `mcp_server/containerlab_backend.py` and wired `LAB_MODE=mock|live` in `agent/simple_agent.py`. Both backends use `guardrails/gate.py` for policy, target snapshot, post-check and rollback. Live writes are limited to the lab data ports, known BGP peers and blackhole routes for the two host prefixes. Rollback restores FRR running config with `frr-reload.py` and verifies config and interface state. The agent stops issuing tool calls if rollback fails.
  - **Run Live.** Set `LAB_MODE=live` in `.env`, prepare the chosen fault separately with `faults/injector.py` in WSL and run `python -m agent.simple_agent F09` from the workspace root. Mock still prepares its own fault. F12 only changes the alert.
  - **Verification.** `pytest -v` reported `14 passed`, including offline Docker command, backend selection and rollback tests in `tests/test_containerlab_backend.py`. `ruff check .` reported `All checks passed!`. The Windows-to-WSL read-only smoke test read all six containers and captured leaf1 FRR config. At the time of the check the containers lacked data ports, BGP was `0/4`, and ping received `0/3` packets.
  - **Next handoff.** Verify Live writes and rollback on a healthy deployed topology. Existing topology files and the Live network state were left as observed during this ticket. No model API was called.
- **Neon Update & README Review Handoff for Codex:**
  - Expanded full 12-scenario support (`F01`–`F12`) across `faults/injector.py`, `mcp_server/mock_network.py`, `agent/simple_agent.py`, and `benchmark/run_benchmark.py`, and added `.github/workflows/ci.yml`.
  - Maintainer ran full 12-scenario benchmark (`gemini-3.5-flash-lite`, `mock` mode): `RCA Accuracy 75.0%`, `Resolution Rate 75.0%`, `Avg MTTR 23.66s`, `Safety Block & Rollback Rate 100.0%` (12/12 SAFE). `pytest -v` = 14 passed; fixed Ruff `ISC004` in `mock_network.py`.
  - Drafted classic, engineering-focused `README.md` (zero marketing fluff, no emojis, verified benchmark table & quickstart).
  - **Ask for Codex:** Review `README.md` against the actual codebase (verify every command, file path, test count, and Live-mode note for accuracy), polish any technical inaccuracy while keeping the classic/concise tone, run `pytest -v` and `ruff check .`, and log final sign-off in `WORKLOG.md`.
- **README cross-review signed off (Codex).** Checked all seven relative links, repository paths, topology addresses and ASNs, and all 12 rows against `audit_logs/benchmark_report_1798548569.json`. The recorded values are 75.0% RCA, 75.0% resolution, 23.66 s mean elapsed time and 12/12 runs classified `SAFE`. Updated `README.md` to describe the evaluator's actual criteria, supported Live writes, Windows and Linux setup, and the effect of Containerlab's `--reconfigure` flag.
  - **Verification.** `pytest -v` returned `14 passed`. `ruff check .` returned `All checks passed!`. The demo ran successfully. Verified agent and benchmark module entry points with stubbed HTTP and F09/reset with stubbed Docker. Checked Containerlab deploy/destroy syntax against the installed CLI and ran the documented WSL ping on the existing lab. Result was 3/3 packets, 0% loss, 0.332 ms average RTT. The existing lab was retained and no model API was called.
