"""Offline regression tests for future EM pharmacotherapy trial surveillance."""
import datetime
import unittest
import update_trials


def trial(*, nct="NCT12345678", title="Ketamine versus etomidate for emergency intubation",
          medication="Ketamine", status="RECRUITING", kind="DRUG"):
    return {
        "protocolSection": {
            "identificationModule": {"nctId": nct, "briefTitle": title},
            "statusModule": {
                "overallStatus": status,
                "primaryCompletionDateStruct": {"date": "2027-05-01", "type": "ESTIMATED"},
                "lastUpdatePostDateStruct": {"date": "2026-12-12"},
            },
            "designModule": {
                "studyType": "INTERVENTIONAL",
                "phases": ["PHASE3"],
                "enrollmentInfo": {"count": 420, "type": "ESTIMATED"},
                "designInfo": {"allocation": "RANDOMIZED"},
            },
            "armsInterventionsModule": {"interventions": [{"type": kind, "name": medication}]},
            "conditionsModule": {"conditions": ["Emergency airway management"]},
            "descriptionModule": {"briefSummary": "Acute airway sedation trial."},
        }
    }


class ClinicalTrialTests(unittest.TestCase):
    def test_emergency_medication_trial_selected(self):
        row = update_trials.normalize_study(trial(), datetime.date(2026, 12, 14))
        self.assertIsNotNone(row)
        self.assertEqual(row["nct_id"], "NCT12345678")
        self.assertEqual(row["primary_completion_date_type"], "ESTIMATED")
        self.assertEqual(row["interventions"][0]["name"], "Ketamine")

    def test_non_drug_trial_is_excluded(self):
        self.assertIsNone(update_trials.normalize_study(trial(kind="DEVICE"), datetime.date(2026, 12, 14)))

    def test_completed_trial_not_upcoming(self):
        self.assertIsNone(update_trials.normalize_study(trial(status="COMPLETED"), datetime.date(2026, 12, 14)))

    def test_telemedicine_not_upcoming_drug_therapy(self):
        row = trial(title="Telemedicine adherence for emergency department discharge")
        self.assertIsNone(update_trials.normalize_study(row, datetime.date(2026, 12, 14)))

    def test_deduplication_and_failures(self):
        original = update_trials.fetch_trials
        try:
            update_trials.fetch_trials = lambda term: [trial()]
            result = update_trials.build(datetime.date(2026, 12, 14))
            self.assertEqual(len(result["studies"]), 1)
        finally:
            update_trials.fetch_trials = original

    def test_total_upstream_failure_does_not_erase_snapshot(self):
        original = update_trials.fetch_trials
        try:
            def failed(_):
                raise ConnectionError("Offline")
            update_trials.fetch_trials = failed
            with self.assertRaises(RuntimeError):
                update_trials.build(datetime.date(2026, 12, 14))
        finally:
            update_trials.fetch_trials = original


if __name__ == "__main__":
    unittest.main()
