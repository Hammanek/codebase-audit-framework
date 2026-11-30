import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from scripts import install_opencode as installer


@unittest.skipUnless(os.name == "nt", "Windows handle cleanup contract")
class WindowsHandleCleanupTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="caf-installer-unit-")
        self.root = Path(self.temporary.name)
        self.target = self.root / "target.bin"
        self.target.write_bytes(b"expected")
        self.plan = installer.Plan(self.root, self.root, {}, None)
        self.transaction = installer.Transaction(self.plan, mock.Mock())

    def tearDown(self):
        self.temporary.cleanup()

    def guarded_handles(self):
        opened = []
        original = self.transaction._open_guarded_target

        def capture(target):
            handle = original(target)
            opened.append(handle)
            return handle

        return opened, mock.patch.object(self.transaction, "_open_guarded_target", side_effect=capture)

    def test_unlock_failure_does_not_mask_primary_error_and_closes_handle(self):
        import msvcrt

        def fail_unlock(_descriptor, command, _length):
            if command == msvcrt.LK_UNLCK:
                raise OSError("injected unlock failure")

        opened, capture = self.guarded_handles()
        with capture, mock.patch("msvcrt.locking", side_effect=fail_unlock):
            with self.assertRaisesRegex(ValueError, "primary verification failure"):
                with self.transaction._locked_target(self.target, b"expected"):
                    raise ValueError("primary verification failure")
        self.assertTrue(opened[0].closed)

    def test_unlock_failure_after_success_closes_handle_and_fails(self):
        import msvcrt

        def fail_unlock(_descriptor, command, _length):
            if command == msvcrt.LK_UNLCK:
                raise OSError("injected unlock failure")

        opened, capture = self.guarded_handles()
        with capture, mock.patch("msvcrt.locking", side_effect=fail_unlock):
            with self.assertRaisesRegex(OSError, "injected unlock failure"):
                with self.transaction._locked_target(self.target, b"expected"):
                    pass
        self.assertTrue(opened[0].closed)

    def test_fdopen_failure_closes_the_transferred_descriptor(self):
        real_close = os.close
        closed = []

        def record_close(descriptor):
            closed.append(descriptor)
            real_close(descriptor)

        with mock.patch.object(installer.os, "fdopen", side_effect=OSError("injected fdopen failure")), \
                mock.patch.object(installer.os, "close", side_effect=record_close):
            with self.assertRaisesRegex(OSError, "injected fdopen failure"):
                self.transaction._open_guarded_target(self.target)
        self.assertEqual(len(closed), 1)


if __name__ == "__main__":
    unittest.main()
