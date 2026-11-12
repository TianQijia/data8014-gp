"""CPU-only real Linux lock/intent checks; no GPU or network access."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest


TOOLS = Path(__file__).resolve().parents[1] / "submissions/experiments/tools"
sys.path.insert(0, str(TOOLS))


@unittest.skipUnless(os.name == "posix", "real Linux flock required")
class LinuxGuards(unittest.TestCase):
    def test_real_lease_survives_daemon_fd_close_and_intent_precedes_launch(self):
        import fcntl
        import run_fixed_moment_batch as controller
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "control").mkdir()
            (root / "code").mkdir()
            lock = root / "gpu.lock"
            fd = os.open(lock, os.O_CREAT | os.O_RDWR, 0o600)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            status = root / "control/status.json"
            job = "narrow__102"
            state = {"jobs": {job: {"status": "running", "attempt": 1}}}
            # Child independently reads the durable intent and retains the lease.
            marker = root / "ready"
            check = ("import json,sys,pathlib,time; x=json.load(open(sys.argv[1])); "
                     "assert x['jobs']['narrow__102']['status']=='running'; "
                     "pathlib.Path(sys.argv[2]).write_text('ready'); time.sleep(1.5)")
            process = controller.launch(root, state, status, job, dict(os.environ),
                                        [sys.executable, "-c", check, str(status), str(marker)], (fd,))
            os.close(fd)
            try:
                deadline = time.monotonic() + 5
                while not marker.exists() and process.poll() is None and time.monotonic() < deadline:
                    time.sleep(.02)
                self.assertTrue(marker.exists())
                probe_fd = os.open(lock, os.O_RDWR)
                try:
                    with self.assertRaises(BlockingIOError):
                        fcntl.flock(probe_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    self.assertEqual(process.wait(timeout=5), 0)
                    fcntl.flock(probe_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                finally:
                    os.close(probe_fd)
            finally:
                if process.poll() is None:
                    controller.stop_group(process)

    def test_stop_forbids_start_and_missing_checkpoint_forbids_restart(self):
        import run_fixed_moment_batch as controller
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "control").mkdir()
            (root / "jobs").mkdir()
            controller.persistent_stop(root / "control/STOP")
            with self.assertRaisesRegex(ValueError, "STOP"):
                controller.run(root, {"jobs": []}, "unused", 1)
            training = root / "jobs/narrow__102/training"
            training.mkdir(parents=True)
            (training / "status.json").write_text(json.dumps({"status": "interrupted", "step": 1}))
            self.assertIsNone(controller.recovery(root, "narrow__102"))
            (training / "last.pt").write_bytes(b"original checkpoint")
            self.assertEqual(controller.recovery(root, "narrow__102")["action"], "resume")

    def test_grandchild_retains_inherited_lease_after_parent_exits(self):
        import fcntl
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            lock, marker, release = root / "gpu.lock", root / "ready", root / "release"
            fd = os.open(lock, os.O_CREAT | os.O_RDWR, 0o600)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            grandchild = ("import pathlib,sys,time; pathlib.Path(sys.argv[1]).write_text('ready'); "
                          "p=pathlib.Path(sys.argv[2]); "
                          "exec('while not p.exists():\\n time.sleep(.02)')")
            intermediate = ("import subprocess,sys; "
                            "subprocess.Popen([sys.executable,'-c',sys.argv[1],sys.argv[2],sys.argv[3]], "
                            "pass_fds=(int(sys.argv[4]),),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)")
            process = subprocess.Popen([sys.executable, "-c", intermediate, grandchild, str(marker), str(release), str(fd)],
                                       pass_fds=(fd,))
            os.close(fd)
            try:
                self.assertEqual(process.wait(timeout=5), 0)
                deadline = time.monotonic() + 5
                while not marker.exists() and time.monotonic() < deadline:
                    time.sleep(.02)
                self.assertTrue(marker.exists())
                probe = os.open(lock, os.O_RDWR)
                try:
                    with self.assertRaises(BlockingIOError):
                        fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    release.touch()
                    deadline = time.monotonic() + 5
                    while True:
                        try:
                            fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
                            break
                        except BlockingIOError:
                            if time.monotonic() >= deadline:
                                self.fail("grandchild did not release inherited lease")
                            time.sleep(.02)
                finally:
                    os.close(probe)
            finally:
                release.touch()


if __name__ == "__main__":
    unittest.main()
