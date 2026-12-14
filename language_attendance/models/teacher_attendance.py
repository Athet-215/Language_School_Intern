from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from .student_attendance import MAX_DATES, _set_date_columns


class LanguageTeacherAttendance(models.Model):
    """One row per teacher of a class: the class teacher and every replacement teacher.
    The columns are the class dates; a tick means the teacher taught that day.

    On a date that has a Replacement the replacement teacher teaches, not the class
    teacher, so only that teacher's cell can be ticked."""
    _name = 'language.teacher.attendance'
    _description = 'Teacher Attendance'
    _order = 'class_id, id'

    name = fields.Char(string='Name', compute='_compute_name', store=True)
    class_id = fields.Many2one(
        'product.template', string='Class', required=True, index=True,
        domain=[('is_class', '=', True)])
    teacher_id = fields.Many2one(
        'res.partner', string='Teacher Name', required=True,
        domain=[('is_teacher', '=', True)])
    is_replacement = fields.Boolean(string='Replacement', default=False)
    present_percent = fields.Float(string='Present %', compute='_compute_percent')
    remark = fields.Char(string='Remark', compute='_compute_remark')
    present_count = fields.Integer(string='Present', compute='_compute_present', store=True)
    # last day (before today) already ticked automatically; empty = old row
    auto_date = fields.Date(string='Auto Ticked Until', readonly=True, copy=False)
    # kept for the old records; not used any more
    date = fields.Date(string='Created On', default=fields.Date.context_today, readonly=True)

    for _i in range(1, MAX_DATES + 1):
        locals()['d%d' % _i] = fields.Boolean(string='Date %d' % _i)
    del _i

    _sql_constraints = [
        ('class_teacher_unique', 'unique(class_id, teacher_id)',
         'This teacher is already in the attendance of this class.'),
    ]

    @api.depends('class_id', 'teacher_id')
    def _compute_name(self):
        for rec in self:
            rec.name = '%s - %s' % (
                rec.class_id.class_code or rec.class_id.name or '', rec.teacher_id.name or '')

    @api.depends(*['d%d' % i for i in range(1, MAX_DATES + 1)])
    def _compute_present(self):
        for rec in self:
            rec.present_count = sum(1 for i in range(1, MAX_DATES + 1) if rec['d%d' % i])

    @api.depends(*(['d%d' % i for i in range(1, MAX_DATES + 1)] + [
        'class_id.class_teacher_id', 'class_id.class_day_ids',
        'class_id.class_start_date', 'class_id.class_end_date', 'class_id.class_intake_id']))
    def _compute_percent(self):
        """Present % = days taught / days this teacher was on duty (the class days that
        are not covered by another teacher's Replacement)."""
        cache = {}
        for rec in self:
            cls = rec.class_id
            if cls.id not in cache:
                cache[cls.id] = (
                    cls._get_class_dates()[:MAX_DATES] if cls else [],
                    self._get_replacements(cls) if cls else {})
            dates, repls = cache[cls.id]
            duty = [i for i, day in enumerate(dates, 1)
                    if self._duty_teacher(cls, day, repls) == rec.teacher_id]
            present = sum(1 for i in duty if rec['d%d' % i])
            rec.present_percent = (present / len(duty)) if duty else 0.0

    # ------------------------------------------------------------------ duty
    @api.model
    def _get_replacements(self, cls):
        """{date: replacement teacher} of the class (cancelled replacements are ignored)."""
        repls = self.env['language.replacement'].sudo().search([
            ('class_id', '=', cls.id), ('state', '!=', 'cancelled')], order='date, id')
        return {r.date: r.replacement_teacher_id for r in repls}

    @api.model
    def _duty_teacher(self, cls, date, replacements=None):
        """Who teaches on this date: the replacement teacher, else the class teacher."""
        replacements = self._get_replacements(cls) if replacements is None else replacements
        return replacements.get(date) or cls.class_teacher_id

    @api.depends('class_id', 'teacher_id', 'class_id.class_teacher_id')
    def _compute_remark(self):
        for rec in self:
            cls, teacher = rec.class_id, rec.teacher_id
            repls = self._get_replacements(cls) if cls else {}
            dates = cls._get_class_dates() if cls else []
            fmt = lambda d: '%d.%d.%d' % (d.day, d.month, d.year)
            if teacher and teacher == cls.class_teacher_id:
                absent = [fmt(d) for d in dates if d in repls and repls[d] != teacher]
                rec.remark = _('Replaced on: %s') % ', '.join(absent) if absent else False
            else:
                days = [fmt(d) for d in dates if repls.get(d) == teacher]
                rec.remark = _('Replacement on: %s') % ', '.join(days) if days else False

    @api.constrains(*['d%d' % i for i in range(1, MAX_DATES + 1)])
    def _check_duty(self):
        for rec in self:
            dates = rec.class_id._get_class_dates()
            repls = self._get_replacements(rec.class_id)
            for i in range(1, MAX_DATES + 1):
                if not rec['d%d' % i]:
                    continue
                if i > len(dates):
                    raise ValidationError(_('There is no class date %d.') % i)
                day = dates[i - 1]
                duty = self._duty_teacher(rec.class_id, day, repls)
                if duty != rec.teacher_id:
                    raise ValidationError(_(
                        '%(teacher)s does not teach on %(date)s: %(duty)s teaches that day%(why)s.',
                        teacher=rec.teacher_id.name,
                        date='%d.%d.%d' % (day.day, day.month, day.year),
                        duty=duty.name or '-',
                        why=_(' (replacement)') if day in repls else ''))

    # -------------------------------------------------------------- sessions
    def _sync_sessions(self):
        """Keep one language.teacher.session per ticked date (the base of the payroll)."""
        Session = self.env['language.teacher.session'].sudo()
        for rec in self:
            dates = rec.class_id._get_class_dates()
            ticked = {dates[i - 1] for i in range(1, min(len(dates), MAX_DATES) + 1)
                      if rec['d%d' % i]}
            sessions = Session.search([
                ('class_id', '=', rec.class_id.id), ('teacher_id', '=', rec.teacher_id.id)])
            stale = sessions.filtered(lambda s: s.date not in ticked)
            keep = sessions - stale
            stale.unlink()
            have = set(keep.mapped('date'))
            repls = self._get_replacements(rec.class_id)
            vals = []
            for day in sorted(ticked - have):
                hours, text = Session._day_hours(rec.class_id, day)
                vals.append({
                    'class_id': rec.class_id.id, 'teacher_id': rec.teacher_id.id,
                    'date': day, 'hours': hours, 'period_text': text,
                    'is_replacement': repls.get(day) == rec.teacher_id,
                })
            if vals:
                Session.create(vals)

    @api.model_create_multi
    def create(self, vals_list):
        recs = super().create(vals_list)
        recs._sync_sessions()
        return recs

    def write(self, vals):
        res = super().write(vals)
        if any(k[0] == 'd' and k[1:].isdigit() for k in vals):
            self._sync_sessions()
        return res

    def unlink(self):
        self.env['language.teacher.session'].search([
            ('class_id', 'in', self.mapped('class_id').ids),
            ('teacher_id', 'in', self.mapped('teacher_id').ids)]).unlink()
        return super().unlink()

    # ----------------------------------------------------------------- rows
    @api.model
    def _sync_class(self, cls):
        """Make sure the class teacher and every replacement teacher have a row."""
        teachers = cls.class_teacher_id | self.env['res.partner'].browse(
            [t.id for t in self._get_replacements(cls).values()])
        existing = self.search([('class_id', '=', cls.id)]).mapped('teacher_id')
        for teacher in teachers - existing:
            self.sudo().create({
                'class_id': cls.id, 'teacher_id': teacher.id,
                'is_replacement': teacher != cls.class_teacher_id})

    # ------------------------------------------------------------- auto tick
    @api.model
    def _auto_tick_class(self, cls):
        """The teacher on duty is Present by default: every class day BEFORE today is
        ticked for the replacement teacher (if there is a Replacement that day), otherwise
        for the class teacher. The attendance person only unticks a day that was not taught.
        A day that was already handled is never ticked again."""
        dates = cls._get_class_dates()[:MAX_DATES]
        last = fields.Date.context_today(self) - timedelta(days=1)
        repls = self._get_replacements(cls)
        for row in self.sudo().search([('class_id', '=', cls.id)]):
            if row.auto_date and row.auto_date >= last:
                continue
            if not row.auto_date and any(row['d%d' % i] for i in range(1, MAX_DATES + 1)):
                continue                      # old row filled by hand: keep it
            vals = {}
            for i, day in enumerate(dates, 1):
                if day > last:
                    break
                if row.auto_date and day <= row.auto_date:
                    continue
                if self._duty_teacher(cls, day, repls) == row.teacher_id:
                    vals['d%d' % i] = True
            vals['auto_date'] = last
            row.write(vals)

    @api.model
    def _set_duty_tick(self, cls, date):
        """A Replacement was added, changed, cancelled or deleted for this date: the
        teacher on duty is ticked and the other teachers of the class are unticked."""
        dates = cls._get_class_dates()[:MAX_DATES]
        last = fields.Date.context_today(self) - timedelta(days=1)
        if date not in dates or date > last:
            return
        idx = dates.index(date) + 1
        self._sync_class(cls)
        duty = self._duty_teacher(cls, date)
        for row in self.sudo().search([('class_id', '=', cls.id)]):
            want = row.teacher_id == duty
            if bool(row['d%d' % idx]) != want:
                row.write({'d%d' % idx: want})

    @api.model
    def _cron_auto_tick(self):
        classes = self.env['product.template'].sudo().search([
            ('is_class', '=', True), ('class_teacher_id', '!=', False)])
        for cls in classes:
            if cls._get_class_dates():
                self._sync_class(cls)
                self._auto_tick_class(cls)

    @api.model
    def action_open_class(self, cls):
        if not cls._get_class_dates():
            raise UserError(_(
                'No class dates yet. Select the Class Date (days of the week) and the '
                'Intake / Start and End dates in the Class first.'))
        if not cls.class_teacher_id:
            raise UserError(_('Select the Teacher of the class first.'))
        self._sync_class(cls)
        self._auto_tick_class(cls)
        view = self.env.ref('language_attendance.view_language_teacher_attendance_grid')
        return {
            'type': 'ir.actions.act_window',
            'name': _('Teacher Attendance - %s') % (cls.class_code or cls.name),
            'res_model': 'language.teacher.attendance',
            'views': [(view.id, 'tree')],
            'domain': [('class_id', '=', cls.id)],
            'context': {'attendance_class_id': cls.id},
        }

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super().fields_view_get(
            view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        return _set_date_columns(self.env, res, view_type)