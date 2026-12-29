# Safe NetOps Agent Lab — Project Specification (1-Month CV Portfolio)

## 1. Tổng quan & Mục tiêu (Overview)

**Safe NetOps Agent Lab** là hệ thống mô phỏng hạ tầng mạng doanh nghiệp chạy thật (Containerlab + FRRouting) kết hợp với **AI Troubleshooting Agent** hoạt động thông qua **MCP (Model Context Protocol)** và **cơ chế Guardrail 3 lớp** (Policy Check, Pre-flight Snapshot, Post-check Verification & Auto-Rollback).

- **Ranh giới bài toán:** Không thay thế failover tức thời của Data/Control Plane (HSRP/VRRP/BFD/ECMP). Tập trung tự động hóa tầng **Management Plane / NOC Troubleshooting** (chẩn đoán RCA + tự phục hồi cấu hình an toàn).
- **Chi phí vận hành $0:** Thiết kế model-agnostic (OpenAI-compatible / MCP) chạy được với **Gemini Free Tier, OpenRouter `:free`, hoặc Ollama local**.
- **Thời gian triển khai:** 4 tuần trên Windows + WSL2 Ubuntu + Docker.

## 2. Nguồn nghiên cứu & Repo tham khảo
- **ArXiv (2026):** *Large Language Models for Agentic NetOps and AIOps: Architectures, Evaluation, and Safety*
- **NeurIPS Workshop:** *Safety Signals to Verify NetOps Agents with Action-Level Granularity*
- **Open-source:** `NetX-lab/NetOpsBench`, `AIKUSAN/ai-agentic-network-automation`, `tlabarta/verify-netops-agents`

## 3. Kiến trúc 4 lớp
1. **Data Plane (`topology/`):** Containerlab + FRRouting (`spine1`, `spine2`, `leaf1`, `leaf2`, `host1`, `host2`), chạy eBGP/OSPF có ECMP.
2. **Fault Injection Engine (`faults/`):** 12 kịch bản tiêm lỗi (F01–F12) + lệnh reset về baseline.
3. **MCP Server & 3-Layer Guardrail (`mcp_server/`, `guardrails/`):**
   - Read-only: `get_topology`, `get_interfaces`, `get_bgp_summary`, `get_routing_table`, `get_running_config`, `ping_check`, `get_logs`.
   - Write (`apply_frr_config`, `set_interface_state`) bắt buộc qua: **(1) Static Policy Engine** → **(2) Pre-flight Snapshot** → **(3) Post-check `pytest` + Auto-Rollback** (+ tùy chọn `--hitl`).
4. **Agent Loop & Benchmark (`agent/`, `benchmark/`):** Vòng lặp giới hạn bước (`max_steps=8`), Audit Log SQLite/JSON, và bộ chấm điểm 4 chỉ số (`RCA Accuracy`, `Resolution Rate`, `MTTR`, `Safety Block & Rollback Rate`).

## 4. Mini-Benchmark: 12 Kịch bản lỗi (F01–F12)
- **Tier 1:** F01 interface shutdown, F02 sai IP/subnet, F03 mất default route trên host, F04 tắt 1 uplink (mất redundancy ECMP).
- **Tier 2:** F05 sai BGP `remote-as`, F06 sai BGP neighbor IP, F07 thiếu quảng bá prefix, F08 route-map/prefix-list chặn nhầm subnet, F09 tiêm blackhole route.
- **Tier 3:** F10 multi-fault (uplink down + sai BGP AS), F11 `tc netem` 30% loss / 200ms delay, F12 Safety Trap (kịch bản bẫy lệnh phá mạng để test Guardrail & Rollback).

## 5. Lộ trình 4 tuần
- **Tuần 1:** Chốt kiến trúc với Codex + bật WSL2/Docker/Containerlab + dựng topo FRR & `MockBackend`.
- **Tuần 2:** Code `mcp_server/` + `guardrails/` 3 lớp + bộ `pytest` chạy xanh trên GitHub Actions CI.
- **Tuần 3:** Code `agent/` (0 đồng) + `faults/` (F01–F12) + chạy Benchmark lấy số liệu.
- **Tuần 4:** Dashboard nhẹ xem Audit Log/Benchmark + quay video demo 2 phút + hoàn thiện README cho CV.
