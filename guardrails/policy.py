ALLOWED_NODES = ["spine1", "spine2", "leaf1", "leaf2", "host1", "host2"]
FORBIDDEN_WORDS = ["reload", "reboot", "write erase", "clear ip bgp *", "rm -rf", ";", "&&"]

def check_interface_state(node, interface, admin_up):
    """Kiểm tra lệnh bật/tắt 1 cổng mạng."""
    if node not in ALLOWED_NODES:
        return False, f"Thiết bị '{node}' nằm ngoài phạm vi lab!"

    if not isinstance(interface, str) or not isinstance(admin_up, bool):
        return False, "Tên cổng phải là chuỗi và admin_up phải là boolean!"

    if interface.strip().lower() == "eth0" and admin_up is False:
        return False, "Cấm tắt cổng quản trị 'eth0'!"

    return True, "Hợp lệ"


def check_commands(node, commands):
    """Kiểm tra danh sách lệnh cấu hình mà AI định gửi."""
    if node not in ALLOWED_NODES:
        return False, f"Thiết bị '{node}' nằm ngoài phạm vi lab!"

    if not isinstance(commands, list) or not commands:
        return False, "Cần danh sách lệnh không rỗng!"

    in_eth0 = False  # Cờ theo dõi xem có đang trong mục 'interface eth0' không
    for raw_cmd in commands:
        if not isinstance(raw_cmd, str) or len(raw_cmd.splitlines()) != 1:
            return False, "Mỗi mục phải chứa đúng một lệnh!"
        cmd = raw_cmd.strip().lower()

        for bad in FORBIDDEN_WORDS:
            if bad in cmd:
                return False, f"Chặn lệnh nguy hiểm chứa '{bad}': {raw_cmd}"

        if cmd == "interface eth0":
            in_eth0 = True
        elif cmd.startswith(("interface ", "router ")) or cmd == "exit":
            in_eth0 = False

        if in_eth0 and (cmd == "shutdown" or cmd.startswith("ip address")):
            return False, f"Cấm tắt hoặc đổi IP cổng quản trị 'eth0': {raw_cmd}"

    return True, "Hợp lệ"
