"""临时 SQLite、模拟系统凭据库以及 Qt / Excel 正常入口的离线测试。"""
import os
import sqlite3
from contextlib import closing
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import openpyxl
from PyQt5 import QtWidgets
from controllers.main_window import MainWindow
from models.repository import ServerRepository
from utils.exceptions import DatabaseError


class MemoryVault:
    def __init__(self):
        self.entries = {}

    def set_password(self, service, account, value):
        self.entries[service, account] = value

    def get_password(self, service, account):
        return self.entries.get((service, account))


class CredentialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        self.directory = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(self.directory, "servers.db")
        self.vault = MemoryVault()
        self.enterContext(patch("models.credentials.system_vault", return_value=self.vault))
        self.repo = ServerRepository(self.path)
        self.enterContext(patch("models.database.get_repository", return_value=self.repo))
        self.server = dict(hostname="fixture", ip_address="host", username="user", password="secret-fixture",
                           ssh_port="22", ipmi_port="623", power_state="OFF", status_update_time="old")

    def test_encrypted_add_update_reopen_and_masked_list(self):
        server_id = self.repo.add_server(self.server)
        self.assertNotIn(b"secret-fixture", self.path.read_bytes())
        self.assertIsNone(self.repo.get_all_servers()[0][6])
        self.repo.update_server_field(server_id, "password", "new-fixture")
        self.assertNotIn(b"new-fixture", self.path.read_bytes())
        self.assertEqual(ServerRepository(self.path).get_server_by_id(server_id)[6], "new-fixture")
        self.vault.entries.clear()
        with self.assertRaisesRegex(RuntimeError, "缺少"):
            self.repo.get_server_by_id(server_id)
        self.assertFalse(self.vault.entries)

    def test_legacy_migration_rolls_back_then_retries(self):
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("INSERT INTO servers(hostname,ip_address,username,password) VALUES(?,?,?,?)",
                         ("legacy", "host", "user", "legacy-fixture"))
        with patch.object(self.vault, "set_password", side_effect=RuntimeError("locked")), \
                self.assertRaises(DatabaseError):
            ServerRepository(self.path)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            self.assertEqual(conn.execute("SELECT password FROM servers").fetchone()[0], "legacy-fixture")
        for _ in range(2):
            self.assertEqual(ServerRepository(self.path).get_server_by_id(1)[6], "legacy-fixture")
        self.assertNotIn(b"legacy-fixture", self.path.read_bytes())
        self.assertEqual(len(self.vault.entries), 1)

    def test_failed_refresh_preserves_display_database_and_timestamp(self):
        server_id = self.repo.add_server(self.server)
        window = MainWindow()
        self.addCleanup(window.hide)
        window.update_ui_with_status({"server_id": server_id, "error": "timeout", "power_state": "查询失败"})
        table = window.ui.server_table
        window.update_ui_with_status({"server_id": server_id, "error": "timeout"})
        self.assertEqual(table.item(0, 17).text(), "查询失败（上次：OFF）")
        self.assertIn("timeout", table.item(0, 17).toolTip())
        self.assertEqual(table.item(0, 9).text(), "old")
        row = self.repo.get_server_by_id(server_id)
        self.assertEqual((row[17], row[9]), ("OFF", "old"))
        window.update_ui_with_status({"server_id": server_id, "power_state": "ON"})
        self.assertEqual(self.repo.get_server_by_id(server_id)[17], "ON")
        self.assertNotEqual(table.item(0, 9).text(), "old")

    def test_excel_round_trip_excludes_credentials(self):
        self.repo.add_server(self.server)
        window = MainWindow()
        self.addCleanup(window.hide)
        self.assertNotIn("secret-fixture", window.ui.server_table.item(0, 6).text())
        self.assertEqual(window.server_password(0), "secret-fixture")
        path = Path(self.directory, "servers.xlsx")
        with patch.object(QtWidgets.QMessageBox, "information"):
            window.process_export_file(path)
            workbook = openpyxl.load_workbook(path)
            rows = list(workbook.active.values)
            workbook.close()
            self.assertNotIn("密码", rows[0])
            self.assertNotIn("secret-fixture", rows[1])
            window.process_import_file(path)
        self.assertEqual(len(self.repo.get_all_servers()), 1)
        imported = self.repo.get_server_by_id(1)
        self.assertEqual((imported[1], imported[6], imported[17]), ("fixture", "secret-fixture", "OFF"))

    def test_import_preserves_secret_unless_supplied(self):
        self.repo.add_server(self.server)
        window = MainWindow()
        self.addCleanup(window.hide)
        path = Path(self.directory, "servers.xlsx")
        with patch.object(QtWidgets.QMessageBox, "information"):
            window.handle_export(path)
            window.handle_import(path)
            self.assertEqual(self.repo.get_server_by_id(1)[6], "secret-fixture")
            workbook = openpyxl.load_workbook(path)
            sheet = workbook.active
            sheet.insert_cols(7)
            sheet.cell(1, 7, "密码")
            sheet.cell(2, 7, "legacy-sheet-fixture")
            workbook.save(path)
            workbook.close()
            window.handle_import(path)
        self.assertEqual(len(self.repo.get_all_servers()), 1)
        self.assertEqual(self.repo.get_server_by_id(1)[6], "legacy-sheet-fixture")
        self.assertNotIn(b"legacy-sheet-fixture", self.path.read_bytes())

    def test_script_receives_secret_only_in_child_environment(self):
        from subprocess import CompletedProcess

        window = MainWindow()
        self.addCleanup(window.hide)
        window.stored_parameters = dict(ip="host", ssh_port="22", ssh_username="user",
                                        ssh_password="script-fixture")
        with patch("controllers.main_window.subprocess.run",
                   return_value=CompletedProcess([], 0, "script-fixture", "")) as run:
            window.run_script_with_command("huawei_server_set_FAN_level.py")
        self.assertNotIn("script-fixture", run.call_args.args[0])
        self.assertEqual(run.call_args.kwargs["env"]["SC_SERVER_PASSWORD"], "script-fixture")
        self.assertNotIn("script-fixture", window.ui.log_view.toPlainText())

    def test_import_button_counts_rows_and_retries_without_duplicates(self):
        from models.constants import TABLE_HEADERS

        self.repo.add_server(self.server)
        window = MainWindow()
        self.addCleanup(window.hide)
        book = openpyxl.Workbook()
        sheet = book.active
        headers = [column for column in TABLE_HEADERS if column != "密码"]
        sheet.append(headers)

        def append(fields):
            sheet.append([fields.get(column) for column in headers])

        # 外部工作簿的 ID 与本库碰撞，地址仍能区分这两台服务器。
        new = {"ID": 1, "主机名": "second", "IP 地址": "other", "用户名": "user"}
        append(new)
        append({"主机名": "renamed", "IP 地址": "HOST", "IPMI 端口": 623, "用户名": "user"})
        append(new)
        append({"主机名": "missing-address"})
        append({})
        append({"主机名": "bad-port", "IP 地址": "bad", "IPMI 端口": 65536, "用户名": "user"})
        path = Path(self.directory, "mixed.xlsx")
        book.save(path)
        book.close()
        with patch.object(QtWidgets.QFileDialog, "getOpenFileName", return_value=(str(path), "")), \
                patch.object(QtWidgets.QMessageBox, "warning") as report:
            window.ui.import_button.click()
            self.assertEqual(report.call_args.args[2], "新增 1，更新 1，跳过 2，失败 2\n失败行号：5、7")
            window.ui.import_button.click()
            self.assertEqual(report.call_args.args[2], "新增 0，更新 0，跳过 4，失败 2\n失败行号：5、7")
        self.assertEqual(len(self.repo.get_all_servers()), 2)
        self.assertEqual(self.repo.get_server_by_id(1)[6], "secret-fixture")
        self.assertEqual(self.repo.get_server_by_id(2)[1], "second")

    def test_same_address_different_ports_and_ambiguous_legacy_rows(self):
        self.repo.add_server(self.server)
        fields = dict(self.server, ipmi_port="624")
        self.assertEqual(self.repo.import_server(fields), "新增")
        self.assertEqual(self.repo.import_server(fields), "跳过")
        self.repo.add_server(dict(self.server, ipmi_port=""))
        with self.assertRaisesRegex(DatabaseError, "多条记录"):
            self.repo.import_server(dict(self.server, hostname="ambiguous", ipmi_port="623"))
        self.assertEqual([row[1] for row in self.repo.get_all_servers()], ["fixture"] * 3)

    def test_concurrent_import_of_same_row_inserts_once(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        barrier = Barrier(2)

        def run():
            barrier.wait(timeout=5)
            return self.repo.import_server(self.server)

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(run) for _ in range(2)]
            self.assertCountEqual([future.result() for future in futures], ["新增", "跳过"])
        self.assertEqual(len(self.repo.get_all_servers()), 1)

    def test_add_dialog_default_and_custom_ports(self):
        from controllers.add_server import AddServerDialog

        dialog = AddServerDialog()
        self.assertEqual(dialog.ssh_port_edit.text(), "22")
        self.assertEqual(dialog.ipmi_port_edit.text(), "623")
        dialog.hostname_edit.setText("fixture")
        dialog.ip_edit.setText("host")
        dialog.username_edit.setText("user")
        dialog.password_edit.setText("fixture")
        dialog.ssh_port_edit.setText("2222")
        dialog.ipmi_port_edit.setText("6623")
        with patch.object(QtWidgets.QMessageBox, "information"):
            dialog.save_server()
        self.assertEqual(self.repo.get_server_by_id(1)[3:5], ("2222", "6623"))

    def test_slow_save_keeps_qt_event_loop_responsive(self):
        from threading import Event
        from PyQt5 import QtCore
        from gui.background import run_task

        window = QtWidgets.QWidget()
        tick = Event()
        QtCore.QTimer.singleShot(20, tick.set)
        self.assertTrue(run_task(window, "保存测试", lambda: tick.wait(3)))
