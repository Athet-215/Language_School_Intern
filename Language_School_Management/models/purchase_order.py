from odoo import models, fields, api


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    use_custom_form = fields.Boolean(string='Custom Purchase Form', default=False)
    branch_id = fields.Many2one(
        'school.city',
        string='Branch',
        domain="[('is_branch', '=', True)]",
        copy=False)
    currency_id = fields.Many2one(default=lambda self: self._default_school_currency())

    @api.model
    def _default_school_currency(self):
        if self.env.context.get('default_use_custom_form'):
            mmk = self.env.ref('base.MMK', raise_if_not_found=False)
            if mmk:
                return mmk.id
        return self.env.company.currency_id.id

    @api.onchange('partner_id', 'company_id')
    def onchange_partner_id(self):
        res = super().onchange_partner_id()
        if self.use_custom_form:
            mmk = self.env.ref('base.MMK', raise_if_not_found=False)
            if mmk:
                self.currency_id = mmk
        return res

    @api.onchange('branch_id')
    def _onchange_branch_picking_type(self):
        if not self.use_custom_form or not self.branch_id:
            return
        city = {'YGN': 'Yangon', 'MDY': 'Mandalay'}.get(self.branch_id.code)
        if not city:
            return
        picking_type = self.env['stock.picking.type'].search([
            ('code', '=', 'incoming'),
            ('warehouse_id.company_id', '=', self.company_id.id),
            '|',
            ('warehouse_id.name', 'ilike', city),
            ('name', 'ilike', city),
        ], limit=1)
        if picking_type:
            self.picking_type_id = picking_type

    def _get_branch_sequence_name(self, branch, date):
        prefix = 'P-%s-%s-%02d-' % (branch.code, date.year, date.month)
        seq_code = 'purchase.order.branch.%s' % prefix
        Sequence = self.env['ir.sequence'].sudo()
        seq = Sequence.search([('code', '=', seq_code)], limit=1)
        if not seq:
            seq = Sequence.create({
                'name': 'Purchase %s' % prefix,
                'code': seq_code,
                'prefix': prefix,
                'padding': 4,
                'number_next': 1,
                'number_increment': 1,
                'company_id': False,
            })
        return seq.next_by_id()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('use_custom_form') and vals.get('branch_id') \
                    and vals.get('name', 'New') == 'New':
                branch = self.env['school.city'].browse(vals['branch_id'])
                date = fields.Date.context_today(self)
                if vals.get('date_order'):
                    date_order = fields.Datetime.to_datetime(vals['date_order'])
                    date = fields.Datetime.context_timestamp(self, date_order).date()
                vals['name'] = self._get_branch_sequence_name(branch, date)
        return super().create(vals_list)


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    @api.onchange('product_id')
    def onchange_product_id(self):
        res = super().onchange_product_id()
        for line in self:
            if line.order_id.use_custom_form:
                line.taxes_id = False
        return res