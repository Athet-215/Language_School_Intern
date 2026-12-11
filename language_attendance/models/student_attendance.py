from lxml import etree

from odoo import _, api, fields, models
from odoo.exceptions import UserError

MAX_DATES = 40


def _set_date_columns(env, res, view_type):
    """Name each date column d1..dN after the class dates (e.g. 4.7.2027) and drop the
    unused ones. The class comes from the action context (attendance_class_id)."""
    if view_type != 'tree':
        return res
    doc = etree.XML(res['arch'])
    nodes = [n for n in doc.xpath("//field[starts-with(@name, 'd')]")
             if n.get('name')[1:].isdigit()]
    if not nodes:
        return res
    class_id = env.context.get('attendance_class_id')
    dates = env['product.template'].browse(class_id)._get_class_dates() if class_id else []
    for node in nodes:
        idx = int(node.get('name')[1:])
        if idx <= len(dates):
            day = dates[idx - 1]
            node.set('string', '%d.%d.%d' % (day.day, day.month, day.year))
        else:
            node.getparent().remove(node)
    res['arch'] = etree.tostring(doc, encoding='unicode')
    return res


class LanguageStudentAttendance(models.Model):
    """One attendance book per class. Its dates are generated from the class days
    (e.g. every Monday and Tuesday) between the intake start and end dates."""
    _name = 'language.student.attendance'
    _description = 'Student Attendance'
    _inherit = ['mail.thread']
    _order = 'id desc'

    name = fields.Char(string='Name', compute='_compute_name', store=True)
    class_id = fields.Many2one(
        'product.template', string='Class', required=True, index=True,
        domain=[('is_class', '=', True)], tracking=True)
    class_teacher_id = fields.Many2one(
        related='class_id.class_teacher_id', string='Teacher', store=True)
    class_day_ids = fields.Many2many(
        related='class_id.class_day_ids', string='Class Date', readonly=True)
    class_intake_id = fields.Many2one(
        related='class_id.class_intake_id', string='Intake', readonly=True)
    date = fields.Date(
        string='Created On', default=fields.Date.context_today, readonly=True)
    # One person only: the Student Service of the Class. Change it in the Class and every
    # Student Attendance of that class follows.
    student_service_id = fields.Many2one(
        related='class_id.class_student_service_id', string='Student Service',
        store=True, readonly=True)
    # "Filled By" is that same Student Service's login (the creator only if the class has none).
    user_id = fields.Many2one(
        'res.users', string='Filled By', compute='_compute_user_id', store=True, readonly=True)
    state = fields.Selection(
        [('draft', 'Draft'), ('done', 'Done')], default='draft', tracking=True)
    line_ids = fields.One2many(
        'language.student.attendance.line', 'sheet_id', string='Students')
    student_count = fields.Integer(compute='_compute_counts')
    date_count = fields.Integer(string='Class Days', compute='_compute_counts')

    @api.depends('student_service_id', 'student_service_id.user_id')
    def _compute_user_id(self):
        for rec in self:
            rec.user_id = rec.student_service_id.user_id or rec.user_id or self.env.user

    @api.depends('class_id')
    def _compute_name(self):
        for rec in self:
            rec.name = rec.class_id.class_code or rec.class_id.name or False

    @api.depends('line_ids', 'class_id', 'class_id.class_day_ids',
                 'class_id.class_start_date', 'class_id.class_end_date')
    def _compute_counts(self):
        for rec in self:
            rec.student_count = len(rec.line_ids)
            rec.date_count = len(rec.class_id._get_class_dates()) if rec.class_id else 0

    def _sync_students(self):
        """Add every enrolled student of the class that is not in the book yet."""
        for rec in self:
            enrollments = self.env['language.enrollment'].search([
                ('class_id', '=', rec.class_id.id), ('state', '=', 'enrolled')])
            existing = rec.line_ids.mapped('student_id')
            vals = [{'sheet_id': rec.id, 'student_id': e.student_id.id}
                    for e in enrollments if e.student_id not in existing]
            if vals:
                self.env['language.student.attendance.line'].sudo().create(vals)

    @api.model_create_multi
    def create(self, vals_list):
        recs = super().create(vals_list)
        recs._sync_students()
        return recs

    @api.model
    def _get_or_create_for_class(self, cls):
        sheet = self.search([('class_id', '=', cls.id)], limit=1)
        if not sheet:
            sheet = self.sudo().create({'class_id': cls.id})
        return sheet

    def action_load_students(self):
        self._sync_students()

    def action_open_attendance(self):
        """The grid: Student Name + one column per class date, tick = attended."""
        self.ensure_one()
        cls = self.class_id
        if not cls._get_class_dates():
            raise UserError(_(
                'No class dates yet. Select the Class Date (days of the week) and the '
                'Intake / Start and End dates in the Class first.'))
        self._sync_students()
        view = self.env.ref('language_attendance.view_language_student_attendance_line_grid')
        return {
            'type': 'ir.actions.act_window',
            'name': _('Student Attendance - %s %s') % (
                cls.class_code or cls.name, cls.class_time or ''),
            'res_model': 'language.student.attendance.line',
            'views': [(view.id, 'tree')],
            'domain': [('sheet_id', '=', self.id)],
            'context': {'attendance_class_id': cls.id},
        }

    def action_done(self):
        self.write({'state': 'done'})

    def action_draft(self):
        self.write({'state': 'draft'})


class LanguageStudentAttendanceLine(models.Model):
    _name = 'language.student.attendance.line'
    _description = 'Student Attendance Line'
    _order = 'student_code, id'

    sheet_id = fields.Many2one(
        'language.student.attendance', required=True, ondelete='cascade', index=True)
    class_id = fields.Many2one(
        related='sheet_id.class_id', string='Class', store=True, index=True)
    student_id = fields.Many2one(
        'res.partner', string='Student Name', required=True, domain=[('is_student', '=', True)])
    student_code = fields.Char(related='student_id.student_code', string='Student ID', store=True)
    present_count = fields.Integer(string='Present', compute='_compute_present', store=True)

    # d1 ... dN: one tick per class date; the column title is the date itself
    # (set in fields_view_get from the class)
    for _i in range(1, MAX_DATES + 1):
        locals()['d%d' % _i] = fields.Boolean(string='Date %d' % _i)
    del _i

    _sql_constraints = [
        ('sheet_student_unique', 'unique(sheet_id, student_id)',
         'This student is already in the attendance.'),
    ]

    @api.depends(*['d%d' % i for i in range(1, MAX_DATES + 1)])
    def _compute_present(self):
        for rec in self:
            rec.present_count = sum(1 for i in range(1, MAX_DATES + 1) if rec['d%d' % i])

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super().fields_view_get(
            view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        return _set_date_columns(self.env, res, view_type)