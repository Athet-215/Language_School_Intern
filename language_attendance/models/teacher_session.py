from odoo import api, fields, models


class LanguageTeacherSession(models.Model):
    """One taught day: teacher + class + date + hours. Created from the ticks of the
    Teacher Attendance grid, so a replacement teacher is counted for the hours he/she
    really taught. This is the base for the teacher payroll (per month, per teacher)."""
    _name = 'language.teacher.session'
    _description = 'Teacher Session'
    _order = 'date desc, id desc'

    class_id = fields.Many2one(
        'product.template', string='Class', required=True, index=True, ondelete='cascade')
    teacher_id = fields.Many2one(
        'res.partner', string='Teacher', required=True, index=True, ondelete='cascade')
    date = fields.Date(string='Date', required=True, index=True)
    hours = fields.Float(string='Hours')
    period_text = fields.Char(string='Class Time')
    is_replacement = fields.Boolean(string='Replacement')
    employment_type = fields.Selection(
        related='teacher_id.teacher_employment_type', string='Employment Type', store=True)
    branch_city_id = fields.Many2one(
        related='class_id.class_city_id', string='Branch (City)', store=True)
    session_count = fields.Integer(string='Days', default=1)

    _sql_constraints = [
        ('class_teacher_date_unique', 'unique(class_id, teacher_id, date)',
         'This teacher already has a session for this class on this date.'),
    ]

    @api.model
    def _day_hours(self, cls, date):
        """(hours, text) of the class times of the weekday of `date`."""
        for day in cls.class_day_ids:
            if int(day.weekday) == date.weekday():
                times = day.time_ids.sorted('time_from')
                hours = sum(t.time_to - t.time_from for t in times)
                return hours, ' | '.join(times.mapped('name'))
        return 0.0, False