import re

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    student_id = fields.Many2one('language.student', string='Student Name', copy=False)
    

    student_code = fields.Char(related='student_id.student_code', string='Student ID', readonly=True)
    student_email = fields.Char(related='student_id.email', string='Student Email', readonly=True)
    student_phone = fields.Char(related='student_id.phone', string='Student Phone', readonly=True)

    customer_email = fields.Char(related='partner_id.email', string='Customer Email', readonly=False)
    customer_phone = fields.Char(related='partner_id.phone', string='Customer Phone', readonly=False)

    branch_id = fields.Many2one(
        'school.city',
        string='Branch',
        domain="[('is_branch', '=', True)]",
        copy=False)

    use_custom_form = fields.Boolean(string='Custom Form', default=True)

    
    order_currency_id = fields.Many2one(
        'res.currency', string='Currency',
        compute='_compute_order_currency_id',
        inverse='_inverse_order_currency_id',
        readonly=False)

    @api.depends('pricelist_id.currency_id')
    def _compute_order_currency_id(self):
        for order in self:
            order.order_currency_id = order.pricelist_id.currency_id

    def _get_pricelist_for_currency(self, currency):
        self.ensure_one()
        return self.env['product.pricelist'].sudo().search([
            ('currency_id', '=', currency.id),
            ('company_id', 'in', [False, self.company_id.id]),
        ], limit=1)

    def _inverse_order_currency_id(self):
        for order in self:
            currency = order.order_currency_id
            if not currency or currency == order.pricelist_id.currency_id:
                continue
            pricelist = order._get_pricelist_for_currency(currency)
            if not pricelist:
                raise UserError(_(
                    'No pricelist found for currency %s. Please create a pricelist '
                    'with this currency first (Sales > Configuration > Pricelists).'
                ) % currency.name)
            order.pricelist_id = pricelist

    @api.onchange('order_currency_id')
    def _onchange_order_currency_id(self):
        for order in self:
            currency = order.order_currency_id
            if not currency or currency == order.pricelist_id.currency_id:
                continue
            pricelist = order._get_pricelist_for_currency(currency)
            if pricelist:
                order.pricelist_id = pricelist
            else:
                return {'warning': {
                    'title': _('No pricelist'),
                    'message': _(
                        'No pricelist found for currency %s. Please create a '
                        'pricelist with this currency first.') % currency.name,
                }}

    def _next_branch_name(self, branch, dt):
        """S-<Branch>-<year>-<month>-0001 (လအလိုက် branch တစ်ခုစီ 0001 ကပြန်စ)
        Branch code field ရှိရင် code ကိုသုံး၊ မရှိ/ဗလာဆိုရင် Branch name ကိုသုံး။"""
        code = 'BR'
        for value in (getattr(branch, 'code', False), branch.name):
            clean = re.sub(r'[^A-Za-z0-9]', '', value or '').upper()
            if clean:
                code = clean
                break
        year, month = dt.strftime('%Y'), dt.strftime('%m')
        seq_code = 'sale.order.branch.%s.%s-%s' % (code, year, month)
        seq = self.env['ir.sequence'].sudo()
        if not seq.search([('code', '=', seq_code)], limit=1):
            seq.create({
                'name': 'Sale Order %s %s-%s' % (code, year, month),
                'code': seq_code,
                'prefix': 'S-%s-%s-%s-' % (code, year, month),
                'padding': 4,
                'number_next': 1,
                'number_increment': 1,
                'company_id': False,
            })
        return seq.next_by_code(seq_code)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New') and vals.get('branch_id'):
                branch = self.env['school.city'].browse(vals['branch_id'])
                date_order = vals.get('date_order')
                utc_dt = (fields.Datetime.to_datetime(date_order)
                          if date_order else fields.Datetime.now())
                dt = fields.Datetime.context_timestamp(self, utc_dt)
                vals['name'] = self._next_branch_name(branch, dt) or _('New')
        return super().create(vals_list)