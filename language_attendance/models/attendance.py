import pytz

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
        related='employee_id.school_type', string='Type', store=True)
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
    # Staff (not student / teacher): the status is worked out from Check In
    #   no Check In .......... Absent (or On Leave when an approved leave covers the date)
    #   Check In on time ..... Present
    #   Check In too late .... Late
    # It can still be changed by hand; it is recalculated when Check In / Date / Employee change.
    status = fields.Selection(
        [('late', 'Late'), ('present', 'Present'), ('absent', 'Absent'), ('leave', 'On Leave')],
        string='Status', required=True, tracking=True,
        compute='_compute_status', store=True, readonly=False)

    # ------------------------------------------------------------------ settings
    # System Parameters (Settings > Technical > System Parameters):
    #   language_attendance.work_start  work start time in hours, 9.0 = 09:00, 9.5 = 09:30
    #   language_attendance.late_allow  minutes allowed after the start time before Late
    #   language_attendance.work_days   working weekdays, 0 = Monday ... 6 = Sunday
    #   language_attendance.tz          time zone used when an employee has none
    @api.model
    def _get_settings(self):
        icp = self.env['ir.config_parameter'].sudo()

        def number(key, default):
            try:
                return float(icp.get_param(key, default))
            except (TypeError, ValueError):
                return float(default)

        days = {int(d) for d in (icp.get_param('language_attendance.work_days', '0,1,2,3,4,5') or '').split(',')
                if d.strip().isdigit()}
        return {
            'start': number('language_attendance.work_start', 9.0),
            'allow': number('language_attendance.late_allow', 15),
            'days': days,
            'tz': icp.get_param('language_attendance.tz') or 'Asia/Yangon',
        }

    def _is_on_leave(self):
        self.ensure_one()
        if not self.date or not self.employee_id:
            return False
        return bool(self.env['school.leave.form'].sudo().search_count([
            ('employee_id', '=', self.employee_id.id), ('state', '=', 'approved'),
            ('date_from', '<=', self.date), ('date_to', '>=', self.date)]))

    @api.depends('check_in', 'date', 'employee_id', 'employee_id.school_type')
    def _compute_status(self):
        cfg = self._get_settings()
        limit = cfg['start'] + cfg['allow'] / 60.0
        for rec in self:
            if rec.employee_id.school_type != 'staff':
                rec.status = rec.status or 'present'      # students / teachers: unchanged
            elif rec.check_in:
                tz = pytz.timezone(rec.employee_id.tz or cfg['tz'])
                local = pytz.utc.localize(rec.check_in).astimezone(tz)
                rec.status = 'late' if local.hour + local.minute / 60.0 > limit else 'present'
            else:
                rec.status = 'leave' if rec._is_on_leave() else 'absent'

    @api.model
    def _cron_create_daily_absent(self):
        """Scheduled action: every working day, one 'Absent' record for every Staff employee
        (students and teachers are not included). A record that already exists is kept."""
        cfg = self._get_settings()
        today = fields.Datetime.now().replace(tzinfo=pytz.utc).astimezone(
            pytz.timezone(cfg['tz'])).date()
        if today.weekday() not in cfg['days']:
            return
        staff = self.env['hr.employee'].sudo().search([('school_type', '=', 'staff')])
        done = self.sudo().search([('date', '=', today), ('employee_id', 'in', staff.ids)]).mapped('employee_id')
        vals = [{'employee_id': emp.id, 'date': today} for emp in staff - done]
        if vals:
            self.sudo().create(vals)

    def _get_people(self):
        """Return ({employee_id: student}, {employee_id: teacher}) for these records."""
        employee_ids = self.mapped('employee_id').ids
        partners = self.env['res.partner'].with_context(active_test=False).search(
            [('school_employee_id', 'in', employee_ids)])
        students = {p.school_employee_id.id: p for p in partners if p.is_student}
        teachers = {p.school_employee_id.id: p for p in partners if p.is_teacher}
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
                # Staff: the Employee ID of the employee record itself
                rec.employee_code = rec.employee_id.employee_code or False

    @api.depends('employee_id')
    def _compute_job_title(self):
        """Teacher: the language(s) he/she teaches. Staff: the job title. Students: none."""
        _students, teachers = self._get_people()
        for rec in self:
            teacher = teachers.get(rec.employee_id.id)
            if teacher:
                rec.job_title = ', '.join(teacher.teacher_language_ids.mapped('name'))
            elif rec.employee_id.school_type == 'staff':
                rec.job_title = rec.employee_id.job_title or False
            else:
                rec.job_title = False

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