"""使用模拟 SSH 输出验证 iDRAC 状态，不连接设备。"""
import unittest
from unittest.mock import patch

from models.idrac import get_idrac_status


class IdracTests(unittest.TestCase):
    def test_reads_explicit_power_status(self):
        with patch("models.idrac.execute_ssh_command", side_effect=["Power Status = OFF", "", ""]):
            status = get_idrac_status("host", 22, "user", "fixture", 3, "test")
        self.assertEqual(status["power_state"], "OFF")

    def test_failure_identifies_server(self):
        with patch("models.idrac.execute_ssh_command", side_effect=OSError("offline")):
            status = get_idrac_status("host", 22, "user", "fixture", 3, "test")
        self.assertEqual(status, {"server_id": 3, "error": "offline"})
