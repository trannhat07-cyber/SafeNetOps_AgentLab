"""Các khuôn dữ liệu (Pydantic models) dùng chung cho toàn bộ bài lab."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class InterfaceState(BaseModel):
    """1. Khuôn lưu trạng thái 1 cổng mạng (vd: eth0, eth1)."""

    name: str
    ip_cidr: str | None = None
    admin_up: bool = True
    oper_up: bool = True
    loss_pct: float = 0.0
    delay_ms: float = 0.0


class BgpNeighborState(BaseModel):
    """2. Khuôn lưu trạng thái 1 phiên hàng xóm BGP."""

    neighbor_ip: str
    remote_as: int
    local_as: int
    state: Literal["Established", "Active", "Idle"]
    prefixes_received: int = 0


class RouteEntry(BaseModel):
    """3. Khuôn lưu 1 dòng trong bảng định tuyến (Routing Table)."""

    prefix: str
    protocol: Literal["connected", "bgp", "static", "blackhole", "default"]
    next_hops: list[str] = Field(default_factory=list)
    interfaces: list[str] = Field(default_factory=list)


class PingResult(BaseModel):
    """4. Khuôn lưu kết quả ping giữa 2 thiết bị."""

    source: str
    target_ip: str
    transmitted: int = 4
    received: int = 0
    loss_pct: float = 100.0
    avg_rtt_ms: float | None = None
    reachable: bool = False
    detail: str = ""


class ConfigApplyResult(BaseModel):
    """5. Khuôn lưu kết quả sau khi áp lệnh cấu hình vào thiết bị."""

    success: bool
    node: str
    message: str = ""
    applied_commands: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class NodeSnapshot(BaseModel):
    """6. Khuôn lưu bản chụp cấu hình trước khi sửa (Guardrail Lớp 2)."""

    snapshot_id: str
    node: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    running_config: str
    interfaces: list[InterfaceState] = Field(default_factory=list)
    backend_state: dict[str, Any] = Field(default_factory=dict)
