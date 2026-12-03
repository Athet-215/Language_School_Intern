from odoo import fields, models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    employee_type = fields.Selection(
        [('student', 'Student'), ('teacher', 'Teacher')],
        string='Type', tracking=True)