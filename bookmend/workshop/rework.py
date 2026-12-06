"""Check whether a single guard can be wet-released on its own in this trial."""

from tkinter import ttk

from bookmend.fitting.rework import protection, release_check
from bookmend.handoff.reports import save_report
from bookmend.handoff.rework import rework_sheet
from bookmend.workshop.panes import Pane


class ReworkPane(Pane):
    def __init__(self, owner, fit, notes):
        super().__init__(owner, "Rework release check",
                         "Choose one guard to lift on its own. Surface hidden under retained parts does not "
                         "count as wetted, and the release is stopped if moisture would reach the original.")
        self.fit = fit
        self.notes = notes
        row = self.row()
        guards = [part.key for part in fit.parts if part.role == "guard"]
        self.target, picker = self.selection(row, "Guard to release", guards)
        picker.bind("<<ComboboxSelected>>", lambda event: self.evaluate())
        self.export = self.button(row, "Save rework sheet", self.save, "Export.TButton")
        ttk.Label(self.surface, text="Hidden under retained parts — not wetted",
                  style="Field.TLabel").pack(anchor="w")
        self.masked = self.tree(self.surface, (
            ("Start mm", 80), ("End mm", 80), ("Hidden by", 220),
        ), 3)
        ttk.Label(self.surface, text="Original the moisture would reach — protect these",
                  style="Field.TLabel").pack(anchor="w")
        self.exposed = self.tree(self.surface, (
            ("Start mm", 80), ("End mm", 80), ("Part to protect", 220),
        ), 3)
        ttk.Label(self.surface, text="Actual contact zone of this rework",
                  style="Field.TLabel").pack(anchor="w")
        self.contacts = self.tree(self.surface, (
            ("Start mm", 80), ("End mm", 80), ("Layer touched", 160), ("Layer state", 180),
        ), 3)
        self.evaluate()

    def evaluate(self):
        try:
            self.plan = release_check(self.fit, self.target.get())
        except ValueError as error:
            self.plan = None
            for tree in (self.masked, self.exposed, self.contacts):
                self.paint_rows(tree, [])
            self.export.state(["disabled"])
            self.notice.set(str(error))
            return
        plan = self.plan
        self.paint_rows(self.masked, [
            (f"{cover.start}-{cover.end}", (cover.start, cover.end, ", ".join(cover.by)))
            for cover in plan.masked
        ])
        self.paint_rows(self.exposed, [
            (f"{span.start}-{span.end}", (span.start, span.end, protection(self.fit, plan, span)))
            for span in plan.exposures
        ])
        self.paint_rows(self.contacts, [
            (f"{touch.start}-{touch.end}",
             (touch.start, touch.end, touch.rests_on, "Retained · stays bonded"))
            for touch in plan.contacts
        ])
        account = (f"Release surface {plan.surface_mm} mm · wetted {plan.wetted_mm} mm · "
                   f"masked {plan.surface_mm - plan.wetted_mm} mm. ")
        if not plan.peelable:
            covers = "; ".join(f"{cover.start}–{cover.end} mm under {', '.join(cover.by)}"
                               for cover in plan.masked)
            verdict = (f"{plan.target} cannot be released on its own — {covers}. "
                       "Masked surface does not count as wetted.")
        elif plan.exposures:
            spans = "; ".join(f"{span.start}–{span.end} mm ({protection(self.fit, plan, span)})"
                              for span in plan.exposures)
            verdict = (f"Stop — {plan.target} could be released, but moisture would reach the "
                       f"original at {spans}. Protect that part first.")
        else:
            zone = f"{plan.contacts[0].start}–{plan.contacts[-1].end} mm"
            kept = ", ".join(sorted({touch.rests_on for touch in plan.contacts}))
            verdict = f"{plan.target} can be released on its own. Wet only {zone}; {kept} stay bonded."
        if not self.fit.ready:
            verdict += " The trial is blocked, so the rework sheet stays locked."
        self.export.state(["!disabled"] if plan.passed and self.fit.ready else ["disabled"])
        self.notice.set(account + verdict)

    def save(self):
        if self.plan is None or not self.plan.passed or not self.fit.ready:
            raise ValueError("The release check does not pass for the current trial.")
        path = self.save_file("bookmend-rework.html", ".html", "Printable rework sheet")
        if path is not None:
            save_report(path, rework_sheet(self.fit, self.plan, self.notes))
            self.notice.set(f"Rework sheet saved to {path.name}.")
