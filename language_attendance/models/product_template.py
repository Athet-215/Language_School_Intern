from odoo import _, fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    class_attendance_count = fields.Integer(compute='_compute_class_attendance_count')

    def _compute_class_attendance_count(self):
        for rec in self:
            rec.class_attendance_count = len(rec._get_class_dates()) if rec.is_class else 0

    def action_view_class_attendance(self):
        """Student Attendance button: the enrolled students and one column per class date."""
        self.ensure_one()
        sheet = self.env['language.student.attendance']._get_or_create_for_class(self)
        return sheet.action_open_attendance()

    teacher_attendance_count = fields.Integer(compute='_compute_teacher_attendance_count')

    def _compute_teacher_attendance_count(self):
        for rec in self:
            rec.teacher_attendance_count = len(rec._get_class_dates()) if rec.is_class else 0

    def action_view_teacher_attendance(self):
        """Teacher Attendance button: the teacher (and replacement teachers) and one
        column per class date."""
        self.ensure_one()
        return self.env['language.teacher.attendance'].action_open_class(self)


class LanguageReplacement(models.Model):
    _inherit = 'language.replacement'

    def action_view_teacher_attendance(self):
        self.ensure_one()
        return self.class_id.action_view_teacher_attendance()