from odoo import api, models


class LanguageEnrollment(models.Model):
    _inherit = 'language.enrollment'

    def _sync_attendance(self):
        """A student who joins a class goes straight into the class's Student Attendance,
        ticked Present on every class day so far. The attendance person only unticks
        the students who did not come."""
        Attendance = self.env['language.student.attendance'].sudo()
        for cls in self.filtered(lambda e: e.state == 'enrolled').mapped('class_id'):
            Attendance._get_or_create_for_class(cls)._sync_students()

    @api.model_create_multi
    def create(self, vals_list):
        recs = super().create(vals_list)
        recs._sync_attendance()
        return recs

    def write(self, vals):
        res = super().write(vals)
        if 'state' in vals or 'class_id' in vals or 'student_id' in vals:
            self._sync_attendance()
        return res