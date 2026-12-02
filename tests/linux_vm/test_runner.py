"""Fast host-only checks for the Linux VM exit-code and poweroff protocol."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

RUN = Path(__file__).with_name("run.py")
spec = importlib.util.spec_from_file_location("qi_linux_vm_runner", RUN)
assert spec and spec.loader
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class VMResultProtocolTests(unittest.TestCase):
    def setUp(self):
        self.token = "specific-run-token"
        self.work = tempfile.TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.logfile = Path(self.work.name) / "serial.log"

    def read(self, log, host_returncode=0):
        return runner.parse_guest_status(log.encode(), self.token, host_returncode, self.logfile)

    def test_valid_success(self):
        self.assertEqual(self.read("QI_VM_RESULT:specific-run-token:0\nreboot: Power down\n"), 0)

    def test_real_nonzero_exit_is_preserved(self):
        self.assertEqual(self.read("QI_VM_RESULT:specific-run-token:7\nreboot: Power down\n"), 7)

    def test_wrong_tag_cannot_fake_success(self):
        with self.assertRaisesRegex(runner.VMError, "one tagged guest exit code"):
            self.read("QI_VM_RESULT:other-run:0\nreboot: Power down\n")

    def test_duplicate_tag_is_rejected(self):
        with self.assertRaises(runner.VMError):
            self.read("QI_VM_RESULT:specific-run-token:0\n" * 2 + "reboot: Power down\n")

    def test_vm_crash_rejected_even_with_success_marker(self):
        with self.assertRaisesRegex(runner.VMError, "kernel panicked"):
            self.read("QI_VM_RESULT:specific-run-token:0\nKernel panic\n")

    def test_failed_shutdown_rejected(self):
        with self.assertRaisesRegex(runner.VMError, "poweroff syscall failed"):
            self.read("QI_VM_RESULT:specific-run-token:0\n"
                      "QI_VM_POWER_OFF_FAILED:specific-run-token:-1\n"
                      "reboot: Power down\n")

    def test_absent_poweroff_rejected(self):
        with self.assertRaisesRegex(runner.VMError, "No clean Linux poweroff"):
            self.read("QI_VM_RESULT:specific-run-token:0\n")

    def test_qemu_host_failure_rejected(self):
        with self.assertRaisesRegex(runner.VMError, "QEMU exited with status 2"):
            self.read("QI_VM_RESULT:specific-run-token:0\nreboot: Power down\n", 2)


if __name__ == "__main__":
    unittest.main()
