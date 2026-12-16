import calendar

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from .teacher_payroll import _year_selection

SALARY_GROUPS = ('Language_School_Management.group_school_manager,'
                 'Language_School_Management.group_school_finance,'
                 'base.group_system')


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    staff_monthly_salary = fields.Float(
        string='Monthly Salary', groups=SALARY_GROUPS,
        help='Fixed salary of one month. Staff are paid this amount whatever the '
             'Absent / Late status of Employee Attendance is.')


class LanguageStaffPayroll(models.Model):
    """Monthly pay of a Staff employee (not student / teacher).
    Fixed monthly salary: Employee Attendance (Absent / Late) is NOT used."""
    _name = 'language.staff.payroll'
    _description = 'Staff Payroll'
    _inherit = ['mail.thread']
    _order = 'month desc, employee_id'

    name = fields.Char(compute='_compute_name', store=True)
    month = fields.Date(string='Month', required=True, tracking=True,
                        help='First day of the month.')
    employee_id = fields.Many2one(
        'hr.employee', string='Employee', required=True, tracking=True,
        domain=[('school_type', '=', 'staff')])
    employee_code = fields.Char(related='employee_id.employee_code', string='Employee ID', store=True)
    department_id = fields.Many2one(
        related='employee_id.department_id', string='Department', store=True)
    monthly_salary = fields.Float(string='Monthly Salary', readonly=True)
    amount = fields.Float(string='Amount', readonly=True, tracking=True)
    state = fields.Selection(
        [('draft', 'Draft'), ('confirmed', 'Confirmed')], default='draft', tracking=True)

    _sql_constraints = [
        ('employee_month_unique', 'unique(employee_id, month)',
         'The payroll of this employee for this month already exists.'),
    ]

    @api.depends('employee_id', 'month')
    def _compute_name(self):
        for rec in self:
            rec.name = '%s - %s' % (
                rec.employee_id.name or '', rec.month.strftime('%B %Y') if rec.month else '')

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
            salary = rec.employee_id.sudo().staff_monthly_salary
            rec.write({'monthly_salary': salary, 'amount': salary})

    def action_recompute(self):
        self._fill()

    def action_confirm(self):
        self.write({'state': 'confirmed'})

    def action_draft(self):
        self.write({'state': 'draft'})

    @api.model
    def generate(self, date):
        """Payroll of the month of `date` for every Staff employee."""
        month = date.replace(day=1)
        staff = self.env['hr.employee'].sudo().search([('school_type', '=', 'staff')])
        existing = self.search([('month', '=', month)])
        for emp in staff - existing.mapped('employee_id'):
            self.create({'month': month, 'employee_id': emp.id})
        existing._fill()
        return self.search([('month', '=', month)])


class LanguageStaffPayrollWizard(models.TransientModel):
    _name = 'language.staff.payroll.wizard'
    _description = 'Generate Staff Payroll'

    month = fields.Selection(
        [(str(i), calendar.month_name[i]) for i in range(1, 13)], string='Month', required=True,
        default=lambda self: str(fields.Date.context_today(self).month))
    year = fields.Selection(
        _year_selection, string='Year', required=True,
        default=lambda self: str(fields.Date.context_today(self).year))

    def action_generate(self):
        self.ensure_one()
        date = fields.Date.to_date('%s-%02d-01' % (self.year, int(self.month)))
        recs = self.env['language.staff.payroll'].generate(date)
        if not recs:
            raise UserError(_('There is no Staff employee.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Staff Payroll'),
            'res_model': 'language.staff.payroll',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', recs.ids)],
        }