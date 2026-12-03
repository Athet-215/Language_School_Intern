from odoo import models, fields


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    note_text = fields.Char('Extra Note')