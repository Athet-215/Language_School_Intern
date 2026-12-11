from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools.misc import format_date


def _to_float_time(value, ampm):
    """'8:30' + 'PM' -> 20.5"""
    hour, minute = value.split(':')
    hour = int(hour) % 12
    if ampm == 'PM':
        hour += 12
    return hour + int(minute) / 60.0


class LanguageReplacement(models.Model):
    _name = 'language.replacement'
    _description = 'Teacher Replacement'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'

    name = fields.Char(string='Replacement ID', default='New', copy=False, readonly=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('done', 'Done'),
        ('cancelled', 'Cancelled'),
    ], string='Status', default='draft', required=True, tracking=True, copy=False)

    class_id = fields.Many2one(
        'product.template', string='Class', required=True, tracking=True,
        domain=[('is_class', '=', True)])
    class_language_id = fields.Many2one(
        related='class_id.class_language_id', string='Language', store=True)
    class_level_id = fields.Many2one(
        related='class_id.class_level_id', string='Level', store=True)
    branch_city_id = fields.Many2one(
        related='class_id.class_city_id', string='Branch (City)', store=True)

    class_start_date = fields.Date(related='class_id.class_start_date', string='Class Start Date')
    class_end_date = fields.Date(related='class_id.class_end_date', string='Class End Date')

    date = fields.Date(string='Date', required=True, default=fields.Date.context_today, tracking=True)
    time_from = fields.Float(string='From')
    time_to = fields.Float(string='To')
    hours = fields.Float(string='Hours', compute='_compute_hours', store=True)

    original_teacher_id = fields.Many2one(
        'res.partner', string='Absent Teacher', required=True, tracking=True,
        domain=[('is_teacher', '=', True)])
    replacement_teacher_id = fields.Many2one(
        'res.partner', string='Replacement Teacher', required=True, tracking=True,
        domain=[('is_teacher', '=', True)])
    employment_type = fields.Selection(
        related='replacement_teacher_id.teacher_employment_type',
        string='Employment Type', store=True)

    reason = fields.Selection([
        ('sick', 'Sick Leave'),
        ('personal', 'Personal Leave'),
        ('emergency', 'Emergency'),
        ('training', 'Training'),
        ('other', 'Other'),
    ], string='Reason', required=True, default='sick')
    note = fields.Text(string='Note')

    @api.depends('time_from', 'time_to')
    def _compute_hours(self):
        for rec in self:
            rec.hours = max((rec.time_to or 0.0) - (rec.time_from or 0.0), 0.0)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') in (False, 'New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('language.replacement') or 'New'
        return super().create(vals_list)

    @api.onchange('class_id')
    def _onchange_class_id(self):
        cls = self.class_id
        if not cls:
            return
        self.original_teacher_id = cls.class_teacher_id
        periods = cls._get_class_periods()
        if periods:
            self.time_from = min(periods.mapped('time_from'))
            self.time_to = max(periods.mapped('time_to'))
        if self.replacement_teacher_id == self.original_teacher_id:
            self.replacement_teacher_id = False
        # keep the Date inside the class period
        self.date = self._clamp_to_class_period(self.date, cls)

    @api.model
    def _clamp_to_class_period(self, date, cls):
        """Return `date` moved to the nearest day of the class period when it is outside."""
        if not date or not cls:
            return date
        if cls.class_start_date and date < cls.class_start_date:
            return cls.class_start_date
        if cls.class_end_date and date > cls.class_end_date:
            return cls.class_end_date
        return date

    def _class_period_error(self, cls):
        return _('The Date must be within the class period (%(start)s to %(end)s).') % {
            'start': format_date(self.env, cls.class_start_date) if cls.class_start_date else '...',
            'end': format_date(self.env, cls.class_end_date) if cls.class_end_date else '...',
        }

    @api.onchange('date')
    def _onchange_date(self):
        cls = self.class_id
        if cls and self.date and self._clamp_to_class_period(self.date, cls) != self.date:
            message = self._class_period_error(cls)
            self.date = self._clamp_to_class_period(self.date, cls)
            return {'warning': {'title': _('Invalid Date'), 'message': message}}

    @api.constrains('date', 'class_id')
    def _check_date_in_class_period(self):
        for rec in self:
            if rec.class_id and rec.date and \
                    self._clamp_to_class_period(rec.date, rec.class_id) != rec.date:
                raise ValidationError(self._class_period_error(rec.class_id))

    @api.constrains('original_teacher_id', 'replacement_teacher_id')
    def _check_teachers(self):
        for rec in self:
            if rec.original_teacher_id and rec.original_teacher_id == rec.replacement_teacher_id:
                raise ValidationError(_('The replacement teacher must be a different teacher.'))

    @api.constrains('time_from', 'time_to')
    def _check_times(self):
        for rec in self:
            if rec.time_to and rec.time_to <= rec.time_from:
                raise ValidationError(_('"To" time must be later than "From" time.'))

    def action_confirm(self):
        self.write({'state': 'confirmed'})

    def action_done(self):
        self.write({'state': 'done'})

    def action_cancel(self):
        self.write({'state': 'cancelled'})

    def action_draft(self):
        self.write({'state': 'draft'})