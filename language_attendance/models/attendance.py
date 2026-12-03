from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class LanguageAttendance(models.Model):
    _name = 'language.attendance'
    _description = 'Attendance'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'
    _rec_name = 'employee_id'

    employee_id = fields.Many2one(
        'hr.employee', string='Employee Name', required=True, index=True, tracking=True)
    employee_type = fields.Selection(
        related='employee_id.employee_type', string='Type', store=True)
    employee_code = fields.Char(
        string='Employee ID', compute='_compute_employee_code', store=True)
    job_title = fields.Char(string='Job Title', compute='_compute_job_title')
    department_id = fields.Many2one(
        'hr.department', string='Department',
        related='employee_id.department_id', store=True)
    branch_city_id = fields.Many2one(
        'school.city', string='Branch (City)',
        compute='_compute_branch_city', store=True, readonly=False,
        domain=[('is_branch', '=', True)], tracking=True)
    station = fields.Char(string='Station')
    date = fields.Date(
        string='Date', required=True, default=fields.Date.context_today, tracking=True)
    check_in = fields.Datetime(string='Check In', tracking=True)
    check_out = fields.Datetime(string='Check Out', tracking=True)
    status = fields.Selection(
        [('late', 'Late'), ('present', 'Present'), ('absent', 'Absent')],
        string='Status', required=True, default='present', tracking=True)

    def _get_people(self):
        """Return ({employee_id: student}, {employee_id: teacher}) for these records."""
        employee_ids = self.mapped('employee_id').ids
        students = {
            s.employee_id.id: s for s in self.env['language.student'].search(
                [('employee_id', 'in', employee_ids)])
        }
        teachers = {
            t.employee_id.id: t for t in self.env['language.teacher'].with_context(
                active_test=False).search([('employee_id', 'in', employee_ids)])
        }
        return students, teachers

    @api.depends('employee_id')
    def _compute_employee_code(self):
        students, teachers = self._get_people()
        for rec in self:
            emp = rec.employee_id.id
            if emp in students:
                rec.employee_code = students[emp].student_code
            elif emp in teachers:
                rec.employee_code = teachers[emp].teacher_code
            else:
                rec.employee_code = False

    @api.depends('employee_id')
    def _compute_job_title(self):
        """Teacher: the language(s) he/she teaches. Students have no job title."""
        _students, teachers = self._get_people()
        for rec in self:
            teacher = teachers.get(rec.employee_id.id)
            rec.job_title = ', '.join(teacher.language_ids.mapped('name')) if teacher else False

    @api.depends('employee_id')
    def _compute_branch_city(self):
        for rec in self:
            city = rec.employee_id.department_id.branch_city_id
            rec.branch_city_id = city if city and city.is_branch else False

    @api.onchange('check_in')
    def _onchange_check_in(self):
        if self.check_in:
            self.date = fields.Datetime.context_timestamp(self, self.check_in).date()

    @api.constrains('check_in', 'check_out')
    def _check_in_out(self):
        for rec in self:
            if rec.check_in and rec.check_out and rec.check_out < rec.check_in:
                raise ValidationError(_('Check Out cannot be earlier than Check In.'))