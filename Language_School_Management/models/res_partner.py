# -*- coding: utf-8 -*-
from odoo import models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    def _student_invoice_domain(self):
        self.ensure_one()
        return [
            ('move_type', 'in', ('out_invoice', 'out_refund')),
            ('state', '=', 'posted'),
            '|',
            ('partner_id', '=', self.id),
            ('invoice_line_ids.sale_line_ids.order_id.student_id', '=', self.id),
        ]

    def _invoice_total(self):
        super()._invoice_total()
        for rec in self.filtered(lambda p: p.is_student and p.id):
            moves = self.env['account.move'].sudo().search(
                rec._student_invoice_domain())
            # ပေးပြီးသား ငွေ = Total - ကျန်ငွေ
            rec.total_invoiced = sum(
                m.amount_total_signed - m.amount_residual_signed for m in moves)

    def action_view_partner_invoices(self):
        action = super().action_view_partner_invoices()
        if self.is_student:
            action['domain'] = self._student_invoice_domain()
        return action