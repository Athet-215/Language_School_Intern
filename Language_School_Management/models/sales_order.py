from odoo import api, fields, models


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
        string='Currency'
    )

    # ------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------
    def _is_school_form(self):
        return bool(self.env.context.get('school_sale_form'))

    def _apply_currency_pricelist(self):
        if not self.order_currency_id:
            return
        pricelist = self.env['product.pricelist'].search([
            ('currency_id', '=', self.order_currency_id.id),
            ('company_id', 'in', (False, self.company_id.id)),
        ], limit=1)
        if pricelist:
            self.pricelist_id = pricelist

    def _get_branch_sequence_name(self, branch, date):
        prefix = 'S-%s-%s-%02d-' % (branch.code, date.year, date.month)
        seq_code = 'sale.order.branch.%s' % prefix
        Sequence = self.env['ir.sequence'].sudo()
        seq = Sequence.search([('code', '=', seq_code)], limit=1)
        if not seq:
            seq = Sequence.create({
                'name': 'Sale %s' % prefix,
                'code': seq_code,
                'prefix': prefix,
                'padding': 4,
                'number_next': 1,
                'number_increment': 1,
                'company_id': False,
            })
        return seq.next_by_id()

    # ------------------------------------------------------------
    # Defaults: MMK currency + MMK pricelist
    # ------------------------------------------------------------
    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        if self._is_school_form():
            mmk = self.env['res.currency'].search([('name', '=', 'MMK')], limit=1)
            if mmk:
                res['order_currency_id'] = mmk.id
                pricelist = self.env['product.pricelist'].search([
                    ('currency_id', '=', mmk.id),
                    ('company_id', 'in', (False, self.env.company.id)),
                ], limit=1)
                if pricelist:
                    res['pricelist_id'] = pricelist.id
        return res

    # ------------------------------------------------------------
    # Onchanges
    # ------------------------------------------------------------
    @api.onchange('order_currency_id')
    def _onchange_order_currency_id(self):
        if self._is_school_form():
            self._apply_currency_pricelist()

    @api.onchange('partner_id')
    def onchange_partner_id(self):
        res = super().onchange_partner_id()
        if self._is_school_form():
            self._apply_currency_pricelist()
        return res

    @api.onchange('branch_id')
    def _onchange_branch_id_warehouse(self):
        if self.branch_id:
            warehouse = self.env['stock.warehouse'].search([
                ('branch_id', '=', self.branch_id.id),
                ('company_id', '=', self.company_id.id),
            ], limit=1)
            if warehouse:
                self.warehouse_id = warehouse

    
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('use_custom_form', True) and vals.get('branch_id') \
                    and vals.get('name', 'New') in ('New', False):
                branch = self.env['school.city'].browse(vals['branch_id'])
                date = fields.Date.context_today(self)
                if vals.get('date_order'):
                    date = fields.Datetime.to_datetime(vals['date_order']).date()
                vals['name'] = self._get_branch_sequence_name(branch, date)
        return super().create(vals_list)