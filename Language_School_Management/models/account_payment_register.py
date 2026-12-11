from odoo import api, fields, models


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    received_by_id = fields.Many2one(
        'res.users', string='Received By', tracking=True,
        domain="[('share', '=', False)]")


class AccountPaymentRegister(models.TransientModel):
    _inherit = 'account.payment.register'

    journal_type = fields.Selection(related='journal_id.type')

    received_by_id = fields.Many2one(
        'res.users', string='Received By',
        default=lambda self: self.env.user,
        domain="[('share', '=', False)]")

    @api.onchange('journal_id')
    def _onchange_journal_clear_bank(self):
        if self.journal_id.type != 'bank':
            self.partner_bank_id = False

    def _create_payment_vals_from_wizard(self):
        vals = super()._create_payment_vals_from_wizard()
        vals['received_by_id'] = self.received_by_id.id
        return vals

    def _create_payment_vals_from_batch(self, batch_result):
        vals = super()._create_payment_vals_from_batch(batch_result)
        vals['received_by_id'] = self.received_by_id.id
        return vals