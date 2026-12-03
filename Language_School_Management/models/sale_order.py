
from odoo import models, fields

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # Sale Form Toggle
    use_custom_form = fields.Boolean(
        string='Sale Form',
        default=True
    )

    # Customer Information
    customer_email = fields.Char(
        string='Customer Email',
        related='partner_id.email',
        readonly=False
    )

    customer_phone = fields.Char(
        string='Customer Phone',
        related='partner_id.phone',
        readonly=False
    )

    branch_id = fields.Many2one(
        'school.city',
        string='Branch',
        domain="[('is_branch', '=', True)]"
    )

    # Student Information
    student_id = fields.Many2one(
        'language.student',
        string='Student Name'
    )

    student_email = fields.Char(
        string='Student Email',
        related='student_id.email',
        readonly=True
    )

    student_phone = fields.Char(
        string='Student Phone',
        related='student_id.phone',
        readonly=True
    )