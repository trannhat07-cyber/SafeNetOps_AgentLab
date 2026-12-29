"""Giao diện chuẩn NetworkBackend dùng chung cho MockBackend (CI) và ContainerlabBackend (Live)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from mcp_server.models import (
    BgpNeighborState,
    ConfigApplyResult,
    InterfaceState,
    NodeSnapshot,
    PingResult,
    RouteEntry,
)


class NetworkBackend(ABC):
    """Bản hợp đồng chung: cả Mock Mode và Live Mode đều phải có đủ 12 hàm này."""

    # --- NHÓM 1: CHỈ ĐỌC (Read-only — AI gọi thoải mái để khám bệnh) ---
    @abstractmethod
    def list_nodes(self) -> list[str]:
        """Trả về danh sách tên các thiết bị trong lab."""

    @abstractmethod
    def get_interfaces(self, node: str) -> list[InterfaceState]:
        """Xem danh sách cổng mạng (eth0, eth1...) của 1 thiết bị."""

    @abstractmethod
    def get_bgp_summary(self, node: str) -> list[BgpNeighborState]:
        """Xem trạng thái các phiên BGP của 1 router."""

    @abstractmethod
    def get_routing_table(self, node: str) -> list[RouteEntry]:
        """Xem bảng định tuyến của 1 thiết bị."""

    @abstractmethod
    def get_running_config(self, node: str) -> str:
        """Xem toàn bộ cấu hình hiện tại của 1 thiết bị."""

    @abstractmethod
    def ping_check(self, source: str, target_ip: str, count: int = 4) -> PingResult:
        """Kiểm tra ping từ máy source tới địa chỉ target_ip."""

    @abstractmethod
    def get_logs(self, node: str, lines: int = 50) -> list[str]:
        """Xem log gần nhất của 1 thiết bị."""

    # --- NHÓM 2: SỬA ĐỔI (Write — chỉ được gọi thông qua Guardrail 3 lớp) ---
    @abstractmethod
    def apply_frr_config(self, node: str, commands: list[str]) -> ConfigApplyResult:
        """Áp danh sách lệnh cấu hình vào 1 thiết bị."""

    @abstractmethod
    def set_interface_state(
        self, node: str, interface: str, admin_up: bool
    ) -> ConfigApplyResult:
        """Bật (True) hoặc tắt (False) 1 cổng mạng."""

    # --- NHÓM 3: SNAPSHOT & RESET (Phục vụ Guardrail Lớp 2-3 & Reset bài lab) ---
    @abstractmethod
    def capture_snapshot(self, node: str) -> NodeSnapshot:
        """Chụp lưu nguyên trạng cấu hình thiết bị trước khi sửa."""

    @abstractmethod
    def restore_snapshot(self, snapshot: NodeSnapshot) -> ConfigApplyResult:
        """Khôi phục lại cấu hình từ bản Snapshot (Auto-Rollback)."""

    @abstractmethod
    def reset_baseline(self) -> None:
        """Đưa toàn bộ 6 thiết bị về trạng thái khỏe mạnh ban đầu."""