from odoo import fields, models


class AccountMove(models.Model):
    _inherit = 'account.move'

    branch_id = fields.Many2one('school.city', string='Branch', copy=False)
    intake_id = fields.Many2one('school.intake', string='Intake', copy=False)
    student_id = fields.Many2one('res.partner', string='Student', copy=False)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _prepare_invoice(self):
        vals = super()._prepare_invoice()
        vals.update({
            'branch_id': self.branch_id.id,
            'intake_id': self.intake_id.id,
            'student_id': self.student_id.id,
        })
        return vals