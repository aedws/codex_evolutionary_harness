"""Portable suite. Only the targeted, explicitly named test modules participate."""
import sys
from pathlib import Path
import unittest
import hashlib, json
sys.path[:0]=[str(Path.cwd()/"scripts"),str(Path.cwd()/"tests")]
from kit import TESTS
from check_contracts import check

check()
suite=unittest.defaultTestLoader.loadTestsFromNames(["test_"+s for s in TESTS])
class Receipt(unittest.TextTestResult):
    def startTest(self,case):
        super().startTest(case)
        seen.append(case.id())

seen=[]
out=unittest.TextTestRunner(stream=sys.stdout,resultclass=Receipt).run(suite)
pin=hashlib.sha256(json.dumps(sorted(seen),sort_keys=True).encode()).hexdigest()
if len(set(seen))!=236 or pin!="687ee52e605469cf81f979f595bdfeb626d1883173120b451542fa8482713c93":
    raise SystemExit("Public suite identity mismatch")
print("Test ID digest",pin)
if not out.wasSuccessful() or out.testsRun!=236 or out.skipped or out.expectedFailures or out.unexpectedSuccesses:
    raise SystemExit(1)
print("HARNESS_SUITE_OK",out.testsRun)
