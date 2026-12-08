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
        'res.partner',
        string='Student Name',
        domain=[('is_student', '=', True)]
    )

    student_code = fields.Char(
        string='Student ID',
        related='student_id.student_code',
        readonly=True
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

    # Currency shown on the custom sale form
    order_currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        default=lambda self: self.env.company.currency_id
    )