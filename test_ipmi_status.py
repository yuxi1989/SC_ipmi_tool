"""IPMI 离线回归测试，所有外部命令均由模拟实现接管。"""
import os
import subprocess
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from models import ipmi
from models.power_control import IPMIPowerController


class StatusTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(ipmi.Config, "get_ipmitool_path", return_value="ipmitool"))

    def test_exact_power_field(self):
        for expected in ("ON", "OFF"):
            with self.subTest(expected=expected):
                state = {}
                ipmi.parse_chassis_status(
                    f"System Power : {expected.lower()}\r\nPower Restore Policy : always-on", state
                )
                self.assertEqual(state["power_state"], expected)

    def test_unknown_is_never_a_power_reading(self):
        for output in ("", "Command timed out", "System Power : unknown",
                       "System Power : off\nSystem Power : on"):
            with self.subTest(output=output), self.assertRaises(ipmi.NetworkError):
                ipmi.parse_chassis_status(output, {})

    def test_timeout_and_nonzero_exit_report_failure(self):
        for error in (subprocess.TimeoutExpired("ipmitool", 30),
                      subprocess.CalledProcessError(1, "ipmitool")):
            with self.subTest(error=type(error)), patch.object(ipmi.Config, "IPMI_RETRIES", 0), \
                    patch("models.ipmi.subprocess.check_output", side_effect=error):
                result = ipmi.get_ipmi_status("a", 623, "user", "dummy", 1, "test")
                self.assertIn("error", result)
                self.assertEqual(result["power_state"], "查询失败")

    def test_two_simultaneous_queries_keep_separate_credentials(self):
        credentials = {"host-a": "fixture-a", "host-b": "fixture-b"}
        barrier = threading.Barrier(2)
        calls = []

        def invoke(argv, *, env, stderr, timeout):
            host = argv[argv.index("-H") + 1]
            barrier.wait(timeout=5)
            self.assertEqual(env["IPMI_PASSWORD"], credentials[host])
            self.assertEqual(os.environ["IPMI_PASSWORD"], "parent-only")
            self.assertEqual(argv[0], "/path with spaces/ipmitool")
            self.assertEqual(argv[argv.index("-U") + 1], "test user")
            self.assertNotIn(credentials[host], argv)
            calls.append(host)
            return b"System Power : off\nPower Restore Policy : always-on" if "chassis" in argv else b""

        with patch.dict(os.environ, IPMI_PASSWORD="parent-only"), \
                patch.object(ipmi.Config, "get_ipmitool_path", return_value="/path with spaces/ipmitool"), \
                patch("models.ipmi.subprocess.check_output", side_effect=invoke), \
                ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(ipmi.get_ipmi_status, host, 623, "test user", secret, i, host)
                       for i, (host, secret) in enumerate(credentials.items(), 1)]
            for future in futures:
                self.assertEqual(future.result()["power_state"], "OFF")
            for host in credentials:
                self.assertEqual(calls.count(host), 5)

    def test_power_timeout_does_not_log_credentials(self):
        controller = IPMIPowerController()
        with self.assertLogs("SC_IPMI_TOOL", "ERROR") as logs, \
                patch("models.power_control.subprocess.run",
                      side_effect=subprocess.TimeoutExpired("ipmitool", 30)) as run:
            ok, _ = controller.get_power_status("host", 623, "user", "fixture-timeout")
        self.assertFalse(ok)
        self.assertNotIn("fixture-timeout", str(logs.output))
        self.assertNotIn("fixture-timeout", run.call_args.args[0])
        self.assertEqual(run.call_args.kwargs["env"]["IPMI_PASSWORD"], "fixture-timeout")

    def test_invalid_power_response_blocks_action(self):
        controller = IPMIPowerController()
        with patch.object(controller, "_execute_command", return_value=(True, "connection restored", "")) as run:
            ok, _ = controller.control_power("host", 623, "user", "fixture", "on")
        self.assertFalse(ok)
        run.assert_called_once()

    def test_fan_commands_keep_password_out_of_arguments(self):
        from controllers.fan_control import set_fan_speed_via_ipmi

        with patch("controllers.fan_control.subprocess.run",
                   return_value=subprocess.CompletedProcess([], 0, "", "")) as run, \
                patch("controllers.fan_control.QtWidgets.QMessageBox.information"), patch("builtins.print") as output:
            set_fan_speed_via_ipmi(None, "host", 623, "user", "fan-fixture", 30)
        self.assertEqual(run.call_count, 2)
        for call in run.call_args_list:
            self.assertNotIn("fan-fixture", call.args[0])
            self.assertEqual(call.kwargs["env"]["IPMI_PASSWORD"], "fan-fixture")
        self.assertNotIn("fan-fixture", str(output.call_args_list))


class ToolLocationTests(unittest.TestCase):
    def test_explicit_path_can_contain_spaces(self):
        import tempfile
        from pathlib import Path
        from models.ipmitool_path import get_ipmitool_path

        with tempfile.TemporaryDirectory(prefix="ipmi test ") as folder:
            tool = Path(folder, "ipmitool.exe")
            tool.touch(mode=0o700)
            with patch.dict(os.environ, SC_IPMITOOL_PATH=str(tool)):
                self.assertEqual(get_ipmitool_path(), str(tool))

    def test_path_lookup_and_missing_installation(self):
        from models.ipmitool_path import get_ipmitool_path

        with patch.dict(os.environ, SC_IPMITOOL_PATH=""), patch("shutil.which") as which:
            which.return_value = "/example/bin/ipmitool"
            self.assertEqual(get_ipmitool_path(), which.return_value)
            which.return_value = None
            with self.assertRaisesRegex(FileNotFoundError, "SC_IPMITOOL_PATH"):
                get_ipmitool_path()

    def test_invalid_override_is_reported(self):
        from models.ipmitool_path import get_ipmitool_path

        with patch.dict(os.environ, SC_IPMITOOL_PATH="relative/file"):
            with self.assertRaisesRegex(FileNotFoundError, "绝对路径"):
                get_ipmitool_path()
