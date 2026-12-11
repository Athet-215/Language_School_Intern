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

    intake_id = fields.Many2one(
        'school.intake', string='Intake', copy=False,
        domain="[('is_available', '=', True), ('branch_ids', 'in', branch_id)]")

    user_id = fields.Many2one(tracking=True)

    # Order line မှာ ရွေးလို့ရမယ့် class + အဲ့ class ရဲ့ စာအုပ်များ
    allowed_product_ids = fields.Many2many(
        'product.product', compute='_compute_allowed_product_ids')
# trp
    @api.depends('intake_id', 'branch_id')
    def _compute_allowed_product_ids(self):
        Product = self.env['product.product']
        # Uniform တွေက အမြဲ ရွေးလို့ရ
        uniforms = Product.search([
            ('sale_ok', '=', True),
            ('product_tmpl_id.is_class', '=', False),
            ('categ_id.name', 'ilike', 'Uniform'),
        ])
        for order in self:
            classes = Product
            books = Product
            if order.intake_id and order.branch_id:
                classes = Product.search([
                    ('product_tmpl_id.is_class', '=', True),
                    ('product_tmpl_id.class_intake_id', '=', order.intake_id.id),
                    ('product_tmpl_id.class_city_id', '=', order.branch_id.id),
                ])
                books = classes.mapped('product_tmpl_id.class_book_ids')
            order.allowed_product_ids = uniforms | classes | books

    @api.onchange('branch_id', 'intake_id')
    def _onchange_branch_intake_clear_lines(self):
        for line in self.order_line.filtered(lambda l: l.product_id.product_tmpl_id.is_class):
            tmpl = line.product_id.product_tmpl_id
            if tmpl.class_city_id != self.branch_id or tmpl.class_intake_id != self.intake_id:
                self.order_line -= line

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
            # login ဝင်သူရဲ့ Employee Branch ကို default ထည့်
            employee = self.env['hr.employee'].sudo().search(
                [('user_id', '=', self.env.uid)], limit=1)
            if employee.branch_city_id:
                res['branch_id'] = employee.branch_city_id.id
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

    def _get_branch_warehouse(self):
        self.ensure_one()
        if not self.branch_id:
            return self.env['stock.warehouse']
        return self.env['stock.warehouse'].search([
            ('branch_id', '=', self.branch_id.id),
            ('company_id', '=', self.company_id.id),
        ], limit=1)

    

    @api.onchange('branch_id')
    def _onchange_branch_salesperson(self):
        if self.branch_id and self.user_id and \
                self.branch_id not in self.user_id.employee_ids.mapped('branch_city_id'):
            self.user_id = False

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

    @api.onchange('branch_id')
    def _onchange_branch_id_warehouse(self):
        warehouse = self._get_branch_warehouse()
        if warehouse:
            self.warehouse_id = warehouse

    @api.onchange('user_id')
    def onchange_user_id(self):
        # sale_stock က salesperson ရဲ့ warehouse နဲ့ ပြန်ရေးပြီးမှ branch ရဲ့ warehouse နဲ့ ပြန်ထား
        res = super().onchange_user_id()
        if self.state in ('draft', 'sent'):
            warehouse = self._get_branch_warehouse()
            if warehouse:
                self.warehouse_id = warehouse
        return res