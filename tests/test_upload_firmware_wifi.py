import contextlib
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError


SCRIPT = Path(__file__).parents[1] / "scripts" / "upload-firmware-wifi.py"
SPEC = importlib.util.spec_from_file_location("upload_firmware_wifi", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class FakeResponse:
    def __init__(self, status=200, body=b""):
        self.status = status
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.body


class UploadFirmwareTests(unittest.TestCase):
    def test_staged_files_put_code_last(self):
        with tempfile.TemporaryDirectory() as directory:
            stage = Path(directory)
            (stage / "z.py").write_text("z")
            (stage / "code.py").write_text("code")
            (stage / "a.pem").write_text("pem")
            self.assertEqual([p.name for p in MODULE.staged_files(stage)], ["a.pem", "z.py", "code.py"])

    def test_manifest_digest_is_stable_and_tracks_names_and_contents(self):
        with tempfile.TemporaryDirectory() as directory:
            stage = Path(directory)
            first = stage / "a.py"
            second = stage / "b.py"
            first.write_bytes(b"a")
            second.write_bytes(b"b")
            expected = MODULE.manifest_digest([second, first])
            self.assertEqual(expected, MODULE.manifest_digest([first, second]))
            first.write_bytes(b"changed")
            self.assertNotEqual(expected, MODULE.manifest_digest([first, second]))

    def test_staged_runtime_identity_reads_generated_commit_and_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            stage = Path(directory)
            (stage / "build_identity.py").write_text(
                "MATRIX_BUILD_COMMIT = 'abc123'\n"
                "MATRIX_BUILD_TREE_DIRTY = False\n"
                "MATRIX_BUILD_SOURCE_MANIFEST_SHA256 = 'def456'\n"
            )
            self.assertEqual(
                MODULE.staged_runtime_identity(stage), ("abc123", "def456")
            )

    def test_resume_rejects_runtime_identity_mismatch(self):
        class Serial:
            def __init__(self, host, password):
                del host, password

            def send_text(self, value):
                del value

            def read_text(self, timeout):
                del timeout
                return [
                    "MATRIX BUILD ID commit=abc123 dirty=False "
                    "source_manifest_sha256=def456 bit_depth=2"
                ]

            def close(self):
                pass

        with patch.object(MODULE, "WebWorkflowSerial", Serial):
            with self.assertRaisesRegex(RuntimeError, "did not match"):
                MODULE.resume_application(
                    "http://board.local", "secret", capture_seconds=0,
                    expected_identity=("abc123", "wrong"),
                )

    def test_resume_accepts_runtime_identity_after_terminal_control_prefix(self):
        class Serial:
            def __init__(self, host, password):
                del host, password

            def send_text(self, value):
                del value

            def read_text(self, timeout):
                del timeout
                return [
                    "\x1b[2K\x1b[0G\nMATRIX BUILD ID commit=abc123 dirty=False "
                    "source_manifest_sha256=def456 bit_depth=2"
                ]

            def close(self):
                pass

        with patch.object(MODULE, "WebWorkflowSerial", Serial):
            MODULE.resume_application(
                "http://board.local", "secret", capture_seconds=0,
                expected_identity=("abc123", "def456"),
            )

    def test_upload_and_readback_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            stage = Path(directory)
            (stage / "a.py").write_bytes(b"same")
            calls = []

            def opener(request, timeout):
                calls.append((request.method, request.full_url, request.data))
                if request.method == "PUT":
                    return FakeResponse(201)
                return FakeResponse(200, b"same")

            client = MODULE.WebWorkflowClient("http://board.local", "secret", opener)
            self.assertEqual(MODULE.upload(stage, client), ["a.py"])
            self.assertEqual([call[0] for call in calls], ["PUT", "GET"])
            self.assertNotIn("secret", calls[0][1])
            self.assertNotIn("secret", client.auth)

    def test_pause_and_resume_use_authenticated_serial_controls(self):
        instances = []

        class Serial:
            def __init__(self, host, password):
                self.host = host
                self.password = password
                self.sent = []
                self.closed = False
                instances.append(self)

            def send_text(self, value):
                self.sent.append(value)

            def read_text(self, timeout):
                return ["KeyboardInterrupt\n>>> "] if self.sent == [b"\x03"] else ["booted"]

            def close(self):
                self.closed = True

        with patch.object(MODULE, "WebWorkflowSerial", Serial):
            MODULE.pause_application("http://board.local", "secret")
            MODULE.resume_application("http://board.local", "secret", capture_seconds=0)
        self.assertEqual([item.sent for item in instances], [[b"\x03"], [b"\x04"]])
        self.assertTrue(all(item.closed for item in instances))

    def test_pause_refuses_to_upload_without_repl_confirmation(self):
        class Serial:
            def __init__(self, host, password):
                pass

            def send_text(self, value):
                pass

            def read_text(self, timeout):
                return ["still running"]

            def close(self):
                pass

        with patch.object(MODULE, "WebWorkflowSerial", Serial):
            with self.assertRaisesRegex(RuntimeError, "did not reach"):
                MODULE.pause_application("http://board.local", "secret", timeout=0.2)

    def test_pause_reconnects_if_ctrl_c_closes_the_first_serial_session(self):
        instances = []

        class Serial:
            def __init__(self, host, password):
                self.first = not instances
                instances.append(self)

            def send_text(self, value):
                self.sent = value

            def read_text(self, timeout):
                if self.first:
                    raise ConnectionError("console reconnected after interrupt")
                return ["KeyboardInterrupt\n>>> "]

            def close(self):
                pass

        with patch.object(MODULE, "WebWorkflowSerial", Serial):
            MODULE.pause_application("http://board.local", "secret", timeout=2)
        self.assertEqual(len(instances), 2)
        self.assertEqual(instances[0].sent, b"\x03")
        self.assertEqual(instances[1].sent, b"\x03")

    def test_empty_stage_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                MODULE.staged_files(Path(directory))

    def test_auth_failure_is_safe_and_does_not_expose_password(self):
        password = "super-secret-password"
        error = HTTPError("http://board.local/fs/code.py", 401, "Unauthorized", None, None)
        stderr = io.StringIO()
        with (
            patch.object(MODULE.getpass, "getpass", return_value=password),
            patch.object(MODULE, "stage_application"),
            patch.object(MODULE, "upload", side_effect=error),
            contextlib.redirect_stderr(stderr),
        ):
            self.assertEqual(MODULE.main(["--host", "http://board.local"]), 1)
        output = stderr.getvalue()
        self.assertIn("check the Web Workflow password", output)
        self.assertIn("Leave the board paused and retry", output)
        self.assertNotIn(password, output)

    def test_password_stdin_supports_firmware_upload_without_prompting(self):
        password = "super-secret-password"
        error = HTTPError("http://board.local/fs/code.py", 401, "Unauthorized", None, None)
        stderr = io.StringIO()
        with (
            patch.object(MODULE.getpass, "getpass", side_effect=AssertionError("unexpected prompt")),
            patch.object(MODULE.sys, "stdin", io.StringIO(password + "\n")),
            patch.object(MODULE, "stage_application"),
            patch.object(MODULE, "upload", side_effect=error),
            contextlib.redirect_stderr(stderr),
        ):
            self.assertEqual(
                MODULE.main(["--host", "http://board.local", "--password-stdin"]), 1
            )
        self.assertNotIn(password, stderr.getvalue())

    def test_usb_conflict_returns_eject_guidance(self):
        error = HTTPError("http://board.local/fs/code.py", 409, "Conflict", None, None)
        primary, recovery = MODULE.failure_messages(error)
        error.close()
        self.assertIn("CIRCUITPY is not writable", primary)
        self.assertIn("Eject the USB volume and retry", primary)
        self.assertIn("temporary boot.py USB-mass-storage workaround", primary)
        self.assertIn("Leave the board paused and retry", recovery)

    def test_remove_temporary_boot_py_deletes_and_verifies_file(self):
        calls = []

        class CleanupClient:
            def __init__(self):
                self.present = True

            def request(self, method, path):
                calls.append((method, path))
                self.present = False
                return FakeResponse(204)

            def download(self, path):
                calls.append(("GET", path))
                if self.present:
                    return MODULE.TEMPORARY_BOOT_PY
                raise HTTPError("http://board.local/fs/boot.py", 404, "Not Found", None, None)

        MODULE.remove_temporary_boot_py(CleanupClient())
        self.assertEqual(calls, [("GET", "boot.py"), ("DELETE", "boot.py"), ("GET", "boot.py")])

    def test_remove_temporary_boot_py_refuses_unexpected_file(self):
        calls = []

        class CleanupClient:
            def request(self, method, path):
                calls.append((method, path))
                return FakeResponse(204)

            def download(self, path):
                return b"print('my startup script')\n"

        with self.assertRaisesRegex(RuntimeError, "refusing to remove it"):
            MODULE.remove_temporary_boot_py(CleanupClient())
        self.assertEqual(calls, [])

    def test_remove_temporary_boot_py_fails_if_file_remains_after_delete(self):
        class CleanupClient:
            def request(self, method, path):
                return FakeResponse(204)

            def download(self, path):
                return MODULE.TEMPORARY_BOOT_PY

        with self.assertRaisesRegex(RuntimeError, "still exists after removal"):
            MODULE.remove_temporary_boot_py(CleanupClient())

    def test_interrupted_upload_can_be_retried_from_start(self):
        with tempfile.TemporaryDirectory() as directory:
            stage = Path(directory)
            (stage / "a.py").write_bytes(b"a")
            (stage / "code.py").write_bytes(b"code")

            class RetryClient:
                def __init__(self):
                    self.fail_once = True
                    self.remote = {}
                    self.puts = []

                def upload(self, relative_path, data):
                    self.puts.append(relative_path)
                    if relative_path == "code.py" and self.fail_once:
                        self.fail_once = False
                        raise RuntimeError("simulated interruption")
                    self.remote[relative_path] = data

                def download(self, relative_path):
                    return self.remote[relative_path]

            client = RetryClient()
            with self.assertRaisesRegex(RuntimeError, "simulated interruption"):
                MODULE.upload(stage, client)

            self.assertEqual(MODULE.upload(stage, client), ["a.py", "code.py"])
            self.assertEqual(client.remote, {"a.py": b"a", "code.py": b"code"})
            self.assertEqual(client.puts, ["a.py", "code.py", "a.py", "code.py"])


if __name__ == "__main__":
    unittest.main()
