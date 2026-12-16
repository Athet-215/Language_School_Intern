# -*- coding: utf-8 -*-
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class SchoolLeaveType(models.Model):
    _name = 'school.leave.type'
    _description = 'Leave Type'
    _order = 'sequence, id'

    name = fields.Char(string='Leave Type', required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    probation_days = fields.Float(
        string='Probation Days / Month', help='Maximum days per month for Probation employees')
    confirmation_days = fields.Float(
        string='Confirmation Days / Month', help='Maximum days per month for Confirmation employees')

    _sql_constraints = [
        ('name_uniq', 'unique(name)', 'This Leave Type already exists.'),
    ]


class SchoolLeaveForm(models.Model):
    _name = 'school.leave.form'
    _description = 'Leave Form'
    _inherit = ['mail.thread']
    _order = 'date_from desc, id desc'

    employee_id = fields.Many2one(
        'hr.employee', string='Employee Name', required=True, tracking=True)
    employee_code = fields.Char(string='Employee ID', compute='_compute_employee_info')
    branch_city_id = fields.Many2one(
        'school.city', string='Branch (City)', compute='_compute_employee_info')
    department_id = fields.Many2one(
        'hr.department', string='Department', compute='_compute_employee_info')
    date_from = fields.Date(string='Date From', required=True, tracking=True,
                            default=fields.Date.context_today)
    date_to = fields.Date(string='Date To', required=True, tracking=True,
                          default=fields.Date.context_today)
    duration = fields.Float(string='Duration (Days)', compute='_compute_duration', store=True)
    # Teacher leave uses the Leave Type; Student leave uses the Reason selection below
    leave_type_id = fields.Many2one(
        'school.leave.type', string='Leave Type', tracking=True)
    reason_type = fields.Selection(
        [('sick', 'Sick Leave'),
         ('emergency', 'Emergency')],
        string='Reason', tracking=True)
    report_to_id = fields.Many2one(
        'hr.employee', string='Report To', compute='_compute_employee_info',
        store=True, readonly=False)
    reason = fields.Text(string='Reason')
    state = fields.Selection(
        [('draft', 'Draft'), ('submitted', 'Submitted'),
         ('approved', 'Approved'), ('rejected', 'Rejected')],
        string='Status', default='draft', tracking=True)

    @api.depends('employee_id')
    def _compute_employee_info(self):
        # employee_code / branch_city_id / report_to_id come from Language School Management
        # module, so they are read safely (the field may not exist yet at load time).
        for rec in self:
            emp = rec.employee_id
            rec.employee_code = emp._fields.get('employee_code') and emp.employee_code or False
            rec.branch_city_id = (
                emp._fields.get('branch_city_id') and emp.branch_city_id) or False
            rec.department_id = emp.department_id
            if emp._fields.get('report_to_id'):
                rec.report_to_id = emp.report_to_id or emp.parent_id
            else:
                rec.report_to_id = emp.parent_id

    @api.depends('date_from', 'date_to')
    def _compute_duration(self):
        for rec in self:
            if rec.date_from and rec.date_to and rec.date_to >= rec.date_from:
                rec.duration = (rec.date_to - rec.date_from).days + 1
            else:
                rec.duration = 0.0

    @api.constrains('leave_type_id', 'reason_type')
    def _check_leave_kind(self):
        for rec in self:
            if not rec.leave_type_id and not rec.reason_type:
                raise ValidationError('Please choose a Leave Type (teacher) or a Reason (student).')

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for rec in self:
            if rec.date_from and rec.date_to and rec.date_to < rec.date_from:
                raise ValidationError('Date To must be on or after Date From.')

    @api.constrains('employee_id', 'leave_type_id', 'date_from', 'duration', 'state')
    def _check_leave_limit(self):
        for rec in self:
            emp = rec.employee_id
            status = emp._fields.get('employee_status') and emp.employee_status
            if status not in ('probation', 'confirmation') or rec.state == 'rejected':
                continue
            limit = (rec.leave_type_id.probation_days if status == 'probation'
                     else rec.leave_type_id.confirmation_days)
            if not limit or not rec.date_from:
                continue
            first = rec.date_from.replace(day=1)
            last = first + relativedelta(months=1, days=-1)
            others = self.search([
                ('id', '!=', rec.id), ('employee_id', '=', emp.id),
                ('leave_type_id', '=', rec.leave_type_id.id),
                ('state', 'in', ('draft', 'submitted', 'approved')),
                ('date_from', '>=', first),
                ('date_from', '<=', last)])
            used = sum(others.mapped('duration'))
            if used + rec.duration > limit:
                raise ValidationError(
                    '%s (%s) can take only %g day(s) of %s leave per month.\n'
                    'Already taken/requested: %g day(s). This request: %g day(s).' % (
                        emp.name, status.title(), limit, rec.leave_type_id.name,
                        used, rec.duration))

    def action_submit(self):
        self.write({'state': 'submitted'})

    def action_approve(self):
        self.write({'state': 'approved'})

    def action_reject(self):
        self.write({'state': 'rejected'})

    def action_draft(self):
        self.write({'state': 'draft'})