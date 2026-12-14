import calendar

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class ResPartner(models.Model):
    _inherit = 'res.partner'

    teacher_hourly_rate = fields.Float(
        string='Hourly Rate', help='Part Time teacher: amount paid for one taught hour.')
    teacher_monthly_salary = fields.Float(
        string='Monthly Salary', help='Full Time teacher: fixed salary of one month.')


class LanguageTeacherPayroll(models.Model):
    """Monthly pay of a teacher, built from the taught sessions (Teacher Hours).
    Part Time = taught hours x hourly rate. Full Time = fixed monthly salary."""
    _name = 'language.teacher.payroll'
    _description = 'Teacher Payroll'
    _inherit = ['mail.thread']
    _order = 'month desc, teacher_id'

    name = fields.Char(compute='_compute_name', store=True)
    month = fields.Date(string='Month', required=True, tracking=True,
                        help='First day of the month.')
    teacher_id = fields.Many2one(
        'res.partner', string='Teacher', required=True, tracking=True,
        domain=[('is_teacher', '=', True)])
    employment_type = fields.Selection(
        related='teacher_id.teacher_employment_type', string='Employment Type', store=True)
    days = fields.Integer(string='Days Taught', readonly=True)
    hours = fields.Float(string='Hours Taught', readonly=True)
    replacement_hours = fields.Float(string='Replacement Hours', readonly=True)
    hourly_rate = fields.Float(string='Hourly Rate', readonly=True)
    monthly_salary = fields.Float(string='Monthly Salary', readonly=True)
    amount = fields.Float(string='Amount', readonly=True, tracking=True)
    state = fields.Selection(
        [('draft', 'Draft'), ('confirmed', 'Confirmed')], default='draft', tracking=True)

    _sql_constraints = [
        ('teacher_month_unique', 'unique(teacher_id, month)',
         'The payroll of this teacher for this month already exists.'),
    ]

    @api.depends('teacher_id', 'month')
    def _compute_name(self):
        for rec in self:
            rec.name = '%s - %s' % (
                rec.teacher_id.name or '', rec.month.strftime('%B %Y') if rec.month else '')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('month'):
                vals['month'] = fields.Date.to_date(vals['month']).replace(day=1)
        recs = super().create(vals_list)
        recs._fill()
        return recs

    def _fill(self):
        for rec in self.filtered(lambda r: r.state == 'draft'):
            end = rec.month.replace(day=calendar.monthrange(rec.month.year, rec.month.month)[1])
            sessions = self.env['language.teacher.session'].search([
                ('teacher_id', '=', rec.teacher_id.id),
                ('date', '>=', rec.month), ('date', '<=', end)])
            hours = sum(sessions.mapped('hours'))
            rate = rec.teacher_id.teacher_hourly_rate
            salary = rec.teacher_id.teacher_monthly_salary
            if rec.teacher_id.teacher_employment_type == 'part_time':
                amount = hours * rate
            else:
                amount = salary
            rec.write({
                'days': len(sessions), 'hours': hours,
                'replacement_hours': sum(sessions.filtered('is_replacement').mapped('hours')),
                'hourly_rate': rate, 'monthly_salary': salary, 'amount': amount,
            })

    def action_recompute(self):
        self._fill()

    def action_confirm(self):
        self.write({'state': 'confirmed'})

    def action_draft(self):
        self.write({'state': 'draft'})

    @api.model
    def generate(self, date):
        """Payroll of the month of `date` for every teacher who taught (or is Full Time)."""
        month = date.replace(day=1)
        end = month.replace(day=calendar.monthrange(month.year, month.month)[1])
        sessions = self.env['language.teacher.session'].search([
            ('date', '>=', month), ('date', '<=', end)])
        teachers = sessions.mapped('teacher_id') | self.env['res.partner'].search([
            ('is_teacher', '=', True), ('teacher_employment_type', '=', 'full_time')])
        existing = self.search([('month', '=', month)])
        for teacher in teachers - existing.mapped('teacher_id'):
            self.create({'month': month, 'teacher_id': teacher.id})
        existing._fill()
        return self.search([('month', '=', month)])


def _year_selection(self):
    year = fields.Date.context_today(self).year
    return [(str(y), str(y)) for y in range(year - 3, year + 2)]


class LanguageTeacherPayrollWizard(models.TransientModel):
    _name = 'language.teacher.payroll.wizard'
    _description = 'Generate Teacher Payroll'

    month = fields.Selection(
        [(str(i), calendar.month_name[i]) for i in range(1, 13)], string='Month', required=True,
        default=lambda self: str(fields.Date.context_today(self).month))
    year = fields.Selection(
        _year_selection, string='Year', required=True,
        default=lambda self: str(fields.Date.context_today(self).year))
    date_from = fields.Date(string='From', compute='_compute_period')
    date_to = fields.Date(string='To', compute='_compute_period')
    warning = fields.Char(compute='_compute_period')

    @api.depends('month', 'year')
    def _compute_period(self):
        today = fields.Date.context_today(self)
        for rec in self:
            rec.date_from = rec.date_to = rec.warning = False
            if rec.month and rec.year:
                first = fields.Date.to_date('%s-%02d-01' % (rec.year, int(rec.month)))
                last = first.replace(day=calendar.monthrange(first.year, first.month)[1])
                rec.date_from, rec.date_to = first, last
                if first > today:
                    rec.warning = _('This month has not started yet. There are no teacher hours.')
                elif last >= today:
                    rec.warning = _(
                        'This month is not finished yet. Only the hours up to today are counted. '
                        'Generate again at the end of the month (Draft payroll is recalculated).')

    def action_generate(self):
        self.ensure_one()
        recs = self.env['language.teacher.payroll'].generate(self.date_from)
        if not recs:
            raise UserError(_('No teacher hours or Full Time teachers for this month.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Teacher Payroll'),
            'res_model': 'language.teacher.payroll',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', recs.ids)],
        }