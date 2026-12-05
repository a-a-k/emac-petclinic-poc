import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import review_live


class ReviewLiveTests(unittest.TestCase):
    def test_full_schedule_writes_the_reference_aggregate_for_the_recorded_pairs(self):
        recorded = review_live.ROOT / "results/confirmatory"
        calls = []

        def replay_measure(directory, phase, ordinal):
            calls.append((phase, ordinal))
            if phase == "confirmatory":
                name = f"pair-{ordinal:02d}"
                record = review_live.read_json(recorded / "pairs/confirmatory" / name / "pair-result.json")
                review_live.write_json(directory / "run/confirmatory" / name / "pair-result.json", record)

        with tempfile.TemporaryDirectory() as tmp, patch.object(review_live, "measure", replay_measure):
            with contextlib.redirect_stdout(io.StringIO()):
                review_live.run("full", Path(tmp))
            result = review_live.read_json(next(Path(tmp).glob("*/aggregate/report.json")))
        self.assertEqual(calls, [("pilot", 1)] + [("confirmatory", n) for n in range(1, 21)])
        self.assertEqual(result, review_live.read_json(recorded / "aggregate/report.json"))

    def test_missing_primary_does_not_replace_itself_or_block_remaining_pairs(self):
        reference = (review_live.ROOT / "results/confirmatory/pairs/confirmatory/"
                     "pair-01/pair-result.json").read_bytes()
        calls = []

        def fake_measure(directory, phase, ordinal):
            calls.append((phase, ordinal))
            if phase == "pilot":
                return
            if ordinal == 2:
                raise subprocess.CalledProcessError(1, "measure")
            pair = json.loads(reference)
            pair.update(pairId=f"confirmatory-pair-{ordinal:02d}", valid=(ordinal != 3))
            review_live.write_json(directory / "run/confirmatory" / f"pair-{ordinal:02d}" /
                                   "pair-result.json", pair)

        with tempfile.TemporaryDirectory() as tmp, patch.object(review_live, "measure", fake_measure):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    review_live.run("full", Path(tmp))
            report = json.loads(next(Path(tmp).glob("*/aggregate/report.json")).read_bytes())
        self.assertEqual(calls, [("pilot", 1)] + [("confirmatory", n) for n in range(1, 22)])
        self.assertEqual(report["missingPrimaryPairIds"], ["confirmatory-pair-02"])
        self.assertEqual(report["validAttemptsAvailable"], 19)
        self.assertFalse(report["complete"])

    def test_failed_pilot_stops_before_confirmatory_measurements(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(review_live, "measure") as measure:
            measure.side_effect = subprocess.CalledProcessError(1, "pilot")
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(subprocess.CalledProcessError):
                review_live.run("full", Path(tmp))
            self.assertEqual(measure.call_count, 1)
