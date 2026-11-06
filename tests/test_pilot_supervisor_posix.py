"""POSIX integration tests use dummy processes, never a GPU or cloud service."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

RUNNER = Path(__file__).resolve().parents[1] / "scripts/run_pilot.py"
CONTROLLER = r'''
import importlib.util, sys, time
spec = importlib.util.spec_from_file_location("runner", sys.argv[1])
runner = importlib.util.module_from_spec(spec); spec.loader.exec_module(runner)
sys.exit(runner.supervise([sys.executable, sys.argv[2], sys.argv[3], sys.argv[4]],
                          int(sys.argv[5]), 1, time.monotonic()))
'''
WORKER = r'''
import os, signal, subprocess, sys, time
signal.signal(signal.SIGTERM, signal.SIG_IGN)
child = subprocess.Popen([sys.executable, "-c", "import signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); time.sleep(60)"])
with open(sys.argv[1], "w") as f:
    f.write(str(os.getpid()) + " " + str(child.pid)); f.flush()
if sys.argv[2] == "fail": sys.exit(7)
time.sleep(60)
'''


def alive(pid):
    try:
        # A reparented zombie is already dead even if init has not reaped it.
        stat = Path(f"/proc/{pid}/stat")
        if stat.exists() and stat.read_text().split()[2] == "Z":
            return False
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


@unittest.skipUnless(os.name == "posix" and Path("/proc").is_dir(), "requires Linux process groups")
class SupervisorIntegrationTests(unittest.TestCase):
    def check_scenario(self, mode):
        with tempfile.TemporaryDirectory() as directory:
            worker, pids = Path(directory) / "worker.py", Path(directory) / "pids"
            worker.write_text(WORKER, encoding="utf-8")
            budget = "30" if mode == "signal" else "3"
            process = subprocess.Popen([sys.executable, "-c", CONTROLLER, str(RUNNER), str(worker), str(pids),
                                        "fail" if mode == "fail" else "wait", budget],
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            deadline = time.monotonic() + 5
            while not pids.exists() and time.monotonic() < deadline:
                if process.poll() is not None:
                    break
                time.sleep(.02)
            self.assertTrue(pids.exists(), "dummy worker failed to start")
            pid_values = [int(p) for p in pids.read_text().split()]
            if mode == "signal":
                process.terminate()
            stdout, stderr = process.communicate(timeout=8)
            expected = 7 if mode == "fail" else 124
            self.assertEqual(process.returncode, expected, (stdout, stderr))
            deadline = time.monotonic() + 3
            while any(alive(pid) for pid in pid_values) and time.monotonic() < deadline:
                time.sleep(.02)
            self.assertFalse(any(alive(pid) for pid in pid_values), f"orphaned processes: {pid_values}")

    def test_timeout_kills_entire_process_group(self):
        self.check_scenario("timeout")

    def test_external_termination_kills_entire_process_group(self):
        self.check_scenario("signal")

    def test_worker_error_cleans_orphan_and_preserves_exit_code(self):
        self.check_scenario("fail")


if __name__ == "__main__":
    unittest.main()
