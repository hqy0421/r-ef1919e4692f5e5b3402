import unittest

from bookmend.case.documents import CaseNotes
from bookmend.casework import load_bench
from bookmend.fitting.rework import protection, release_check
from bookmend.handoff.rework import rework_sheet
from bookmend.job import Job


class ReworkTests(unittest.TestCase):
    def setUp(self):
        catalog, surveys = load_bench()
        self.job = Job(surveys[0], catalog)
        self.notes = CaseNotes("Archive 203", "Bench worker", "2026-12-04", "")

    def plan(self, target):
        return release_check(self.job.preview(), target)

    def test_masked_surface_does_not_count_as_wetted(self):
        plan = self.plan("G06")
        self.assertFalse(plan.peelable)
        self.assertFalse(plan.passed)
        self.assertEqual(plan.surface_mm, 34)
        self.assertEqual(plan.wetted_mm, 27)
        self.assertEqual([(span.start, span.end) for span in plan.wetted], [(40, 67)])
        self.assertEqual([(cover.start, cover.end, cover.by) for cover in plan.masked],
                         [(67, 74, ("G19",))])

    def test_middle_guard_passes_and_sheet_marks_actual_contact_zone(self):
        fit = self.job.preview()
        plan = release_check(fit, "G19")
        self.assertTrue(plan.peelable)
        self.assertTrue(plan.passed)
        self.assertEqual([(span.start, span.end) for span in plan.wetted], [(67, 103)])
        self.assertEqual([(touch.start, touch.end, touch.rests_on) for touch in plan.contacts],
                         [(67, 74, "G06"), (74, 103, "lining")])
        sheet = rework_sheet(fit, plan, self.notes)
        for marker in ("G19", "Leaf 19", "67–74", "74–103", "G06", "lining", "20 mm"):
            self.assertIn(marker, sheet)

    def test_peelable_but_wetting_original_is_blocked_and_named(self):
        self.job.configure("board", "normal", True)
        fit = self.job.preview()
        self.assertFalse(fit.ready)
        plan = release_check(fit, "G19")
        self.assertTrue(plan.peelable)
        self.assertFalse(plan.passed)
        self.assertEqual([(span.start, span.end) for span in plan.exposures], [(74, 103)])
        self.assertEqual(protection(fit, plan, plan.exposures[0]), "Leaf 19")
        with self.assertRaises(ValueError):
            rework_sheet(fit, plan, self.notes)

    def test_rejected_or_unknown_target_is_refused(self):
        with self.assertRaises(ValueError):
            self.plan("lining")
        with self.assertRaises(ValueError):
            self.plan("G99")
        self.job.change_guard("G06", 45, 69, 3, "cross", 5)
        with self.assertRaises(ValueError):
            self.plan("G06")

    def test_sheet_waits_for_a_ready_trial(self):
        self.job.change_guard("G06", 45, 69, 3, "strong", 5)
        fit = self.job.preview()
        self.assertFalse(fit.ready)
        plan = release_check(fit, "G19")
        self.assertTrue(plan.passed)
        with self.assertRaisesRegex(ValueError, "trial conflicts"):
            rework_sheet(fit, plan, self.notes)


if __name__ == "__main__":
    unittest.main()
