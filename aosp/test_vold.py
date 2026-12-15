"""Check the isolated vdc evidence without accessing an Android device."""

from pathlib import Path
import subprocess
import unittest


SCRIPT = Path(__file__).resolve().parent / "container17/diagnostic/vold.sh"
CALL = "CM17 maintenance uid=0 early=true allowed=true pid=25"
TA = "kmr_ta: early boot ended"
ACK = "Call to earlyBootEnded succeeded for security level TRUSTED_ENVIRONMENT"


class VoldTests(unittest.TestCase):
    def accepted(self, *lines):
        result = subprocess.run(
            ["bash", "-eu", "-c", 'source "$1"; check_vold_evidence 25', "test", str(SCRIPT)],
            text=True, input="\n".join(lines) + "\n", capture_output=True)
        self.assertIn(result.returncode, (0, 1), result.stderr)
        return result.returncode == 0

    def test_vold_caller_and_single_response(self):
        self.assertTrue(self.accepted(CALL, TA, ACK))
        for bad in ("pid=250", "pid=2", "pid=1", "pid=0", ""):
            with self.subTest(bad=bad):
                self.assertFalse(self.accepted(CALL.replace("pid=25", bad), TA, ACK))
        self.assertFalse(self.accepted(CALL.replace("uid=0", "uid=1000"), TA, ACK))
        self.assertFalse(self.accepted(CALL.replace("allowed=true", "allowed=false"), TA, ACK))

    def test_no_false_success(self):
        for records in [("vdc exit=0",), (CALL, ACK), (TA, ACK), (CALL, TA),
                        (CALL, ACK, TA), (CALL, CALL, TA, ACK), (CALL, TA, TA, ACK),
                        (CALL, TA, ACK, ACK), (CALL, TA, ACK, "E vold    : earlyBootEnded failed")]:
            with self.subTest(records=records):
                self.assertFalse(self.accepted(*records))
