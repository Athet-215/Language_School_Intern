from odoo import fields, models


class HrDepartment(models.Model):
    _inherit = 'hr.department'

    department_code = fields.Char(string='Department Code')
    branch_city_id = fields.Many2one(
        'school.city', string='Branch (City)',
        domain=[('is_branch', '=', True)])