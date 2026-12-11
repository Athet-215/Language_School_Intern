from odoo import models


class ResPartnerBank(models.Model):
    _inherit = 'res.partner.bank'

    def name_get(self):
        if self.env.context.get('school_bank_name_only'):
            return [(acc.id, acc.bank_id.name or acc.acc_number) for acc in self]
        return super().name_get()