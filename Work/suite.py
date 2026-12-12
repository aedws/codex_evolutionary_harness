"""Portable suite. Only the targeted, explicitly named test modules participate."""
import sys
from pathlib import Path
import unittest
sys.path[:0]=[str(Path.cwd()/"scripts"),str(Path.cwd()/"tests")]
from kit import TESTS
from check_contracts import check

check()
suite=unittest.defaultTestLoader.loadTestsFromNames(["test_"+s for s in TESTS])
out=unittest.TextTestRunner(stream=sys.stdout).run(suite)
if not out.wasSuccessful() or out.testsRun!=213 or out.skipped:
    raise SystemExit(1)
print("HARNESS_SUITE_OK",out.testsRun)
