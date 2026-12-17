from lxml import etree

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

MAX_DATES = 40


def _set_date_columns(env, res, view_type, readonly=False):
    """Name each date column d1..dN after the class dates (e.g. 4.7.2027) and drop the
    unused ones. The class comes from the action context (attendance_class_id).
    readonly=True makes every date cell read-only (view only)."""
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
            if readonly:
                node.set('readonly', '1')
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
    student_service_id = fields.Many2one(
        'hr.employee', string='Student Service', tracking=True)
    user_id = fields.Many2one(
        'res.users', string='Filled By', default=lambda self: self.env.user, readonly=True)
    state = fields.Selection(
        [('draft', 'Draft'), ('done', 'Done')], default='draft', tracking=True)
    line_ids = fields.One2many(
        'language.student.attendance.line', 'sheet_id', string='Students')
    student_count = fields.Integer(compute='_compute_counts')
    date_count = fields.Integer(string='Class Days', compute='_compute_counts')
    start_date = fields.Date(string='Start Date', compute='_compute_counts')
    end_date = fields.Date(string='End Date', compute='_compute_counts')

    @api.depends('class_id')
    def _compute_name(self):
        for rec in self:
            rec.name = rec.class_id.class_code or rec.class_id.name or False

    @api.depends('line_ids', 'class_id', 'class_id.class_day_ids',
                 'class_id.class_start_date', 'class_id.class_end_date')
    def _compute_counts(self):
        for rec in self:
            rec.student_count = len(rec.line_ids)
            dates = rec.class_id._get_class_dates() if rec.class_id else []
            rec.date_count = len(dates)
            rec.start_date = dates[0] if dates else False
            rec.end_date = dates[-1] if dates else False

    def _sync_students(self):
        """Add every enrolled student of the class that is not in the book yet."""
        for rec in self:
            enrollments = self.env['language.enrollment'].search([
                ('class_id', '=', rec.class_id.id), ('state', '=', 'enrolled')])
            existing = rec.line_ids.mapped('student_id')
            vals = [{'sheet_id': rec.id, 'student_id': e.student_id.id}
                    for e in enrollments if e.student_id not in existing]
            if vals:
                new_lines = self.env['language.student.attendance.line'].sudo().create(vals)
                new_lines._auto_tick(force=True)
            # students already in the book: tick the class days that have come since
            rec.line_ids._auto_tick()

    @api.model_create_multi
    def create(self, vals_list):
        recs = super().create(vals_list)
        recs._sync_students()
        return recs

    @api.model
    def _get_or_create_for_class(self, cls):
        sheet = self.search([('class_id', '=', cls.id)], limit=1)
        if not sheet:
            sheet = self.sudo().create({
                'class_id': cls.id,
                'student_service_id': cls.class_student_service_id.id,
            })
        return sheet

    @api.model
    def _cron_auto_tick(self):
        self.search([('state', '=', 'draft')])._sync_students()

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
            'context': {'attendance_class_id': cls.id,
                        'attendance_locked': self.state == 'done'},
        }

    def write(self, vals):
        if vals.get('state') == 'draft' and not self._can_set_draft():
            if any(rec.state == 'done' for rec in self):
                raise AccessError(_(
                    'Only a School Manager can set a Done attendance back to Draft.'))
        return super().write(vals)

    def _can_set_draft(self):
        user = self.env.user
        return self.env.su or user.has_group('Language_School_Management.group_school_manager') \
            or user.has_group('base.group_system')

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
    absent_count = fields.Integer(string='Absent', compute='_compute_percent')
    total_days = fields.Integer(string='Class Days', compute='_compute_percent')
    present_percent = fields.Float(string='Present %', compute='_compute_percent')
    # last day up to which the automatic tick was done (empty = old line, never auto-ticked)
    auto_date = fields.Date(string='Auto Ticked Until', readonly=True, copy=False)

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

    @api.depends(*(['d%d' % i for i in range(1, MAX_DATES + 1)] + [
        'sheet_id.class_id.class_day_ids', 'sheet_id.class_id.class_start_date',
        'sheet_id.class_id.class_end_date', 'sheet_id.class_id.class_intake_id']))
    def _compute_percent(self):
        """Present % = present days / all class days of the class.
        Absent = class days that have already passed and were not ticked."""
        today = fields.Date.context_today(self)
        cache = {}
        for rec in self:
            cls = rec.sheet_id.class_id
            if cls.id not in cache:
                cache[cls.id] = cls._get_class_dates()[:MAX_DATES] if cls else []
            dates = cache[cls.id]
            total = len(dates)
            present = sum(1 for i in range(1, total + 1) if rec['d%d' % i])
            held = sum(1 for d in dates if d <= today)
            rec.total_days = total
            rec.present_percent = (present / total) if total else 0.0
            rec.absent_count = max(held - present, 0)

    def write(self, vals):
        """Done attendance is locked: nobody can change a tick until a School Manager sets
        the sheet back to Draft (system tasks that run with sudo, e.g. the portal, are not blocked)."""
        if not self.env.su and any(rec.sheet_id.state == 'done' for rec in self):
            raise UserError(_(
                'This attendance is Done. A School Manager has to set it to Draft '
                'before the ticks can be changed.'))
        return super().write(vals)

    def _auto_tick(self, force=False):
        """Every enrolled student is Present by default: tick each class day up to today.
        The attendance person only unticks
        the students who were absent. Days that were already handled are never re-ticked,
        so an unticked (absent) day stays absent."""
        # Settings > Technical > System Parameters: language_attendance.auto_tick = True (default: off)
        # turns the automatic tick ON; by default students tick their own attendance in the portal
        if self.env['ir.config_parameter'].sudo().get_param('language_attendance.auto_tick', 'False') != 'True':
            return
        today = fields.Date.context_today(self)
        for line in self.sudo():
            if not force and not line.auto_date:
                # old line: keep what was filled by hand, but a line with no tick at all
                # was never filled, so it is treated like a new one
                if any(line['d%d' % i] for i in range(1, MAX_DATES + 1)):
                    continue
            if not force and line.auto_date and line.auto_date >= today:
                continue
            dates = line.sheet_id.class_id._get_class_dates()[:MAX_DATES]
            vals = {}
            for i, day in enumerate(dates, 1):
                if day > today:
                    break
                if line.auto_date and day <= line.auto_date:
                    continue
                vals['d%d' % i] = True
            vals['auto_date'] = today
            line.write(vals)

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super().fields_view_get(
            view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        return _set_date_columns(
            self.env, res, view_type, readonly=bool(self.env.context.get('attendance_locked')))