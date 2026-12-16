import base64
import io

from odoo import fields, models, _
from odoo.exceptions import UserError


class StockBranchReportWizard(models.TransientModel):
    _name = 'stock.branch.report.wizard'
    _description = 'Branch Warehouse Stock Report Wizard'

    branch_id = fields.Many2one(
        'school.city', string='Branch',
        domain=[('is_branch', '=', True)],
        help='Leave empty to include all branches.')
    file_data = fields.Binary(readonly=True)
    file_name = fields.Char(readonly=True)

    # ------------------------------------------------------------------
    def get_report_data(self):
        """One dict per warehouse: branch, warehouse, lines[product, qty...]."""
        self.ensure_one()
        stationery = self.env['product.category'].search([('name', '=', 'Stationery')])
        if not stationery:
            raise UserError(_('Product category "Stationery" was not found.'))
        wh_domain = []
        if self.branch_id:
            wh_domain.append(('branch_id', '=', self.branch_id.id))
        warehouses = self.env['stock.warehouse'].search(wh_domain)
        warehouses = warehouses.sorted(
            key=lambda w: (w.branch_id.display_name or '', w.name))
        Quant = self.env['stock.quant']
        data = []
        for wh in warehouses:
            domain = [
                ('location_id', 'child_of', wh.view_location_id.id),
                ('location_id.usage', '=', 'internal'),
            ]
            domain.append(('product_id.categ_id', 'child_of', stationery.ids))
            groups = Quant.read_group(
                domain, ['product_id', 'quantity:sum'], ['product_id'], lazy=False)
            qty_by_product = {
                g['product_id'][0]: g['quantity']
                for g in groups if g['product_id'] and g['quantity'] > 0}
            products = self.env['product.product'].browse(list(qty_by_product))
            lines = [{
                'product': p.display_name,
                'category': p.categ_id.display_name,
                'uom': p.uom_id.name,
                'qty': qty_by_product[p.id],
            } for p in products.sorted(key=lambda p: p.display_name)]
            data.append({
                'branch': wh.branch_id.display_name or '',
                'warehouse': wh.name,
                'lines': lines,
            })
        return data

    def _as_of(self):
        return fields.Datetime.context_timestamp(
            self, fields.Datetime.now()).strftime('%Y-%m-%d %H:%M')

    # ------------------------------------------------------------------
    def action_print_pdf(self):
        self.ensure_one()
        return self.env.ref(
            'Language_School_Management.action_report_stock_branch'
        ).report_action(self)

    def action_export_excel(self):
        self.ensure_one()
        try:
            import xlsxwriter
        except ImportError:
            raise UserError(_('Python package xlsxwriter is required (pip install xlsxwriter).'))
        data = self.get_report_data()

        out = io.BytesIO()
        wb = xlsxwriter.Workbook(out, {'in_memory': True})
        ws = wb.add_worksheet('Stationery Stock')
        title = wb.add_format({'bold': True, 'font_size': 14})
        head = wb.add_format({'bold': True, 'bg_color': '#D9E1F2', 'border': 1, 'align': 'center'})
        cell = wb.add_format({'border': 1})
        num = wb.add_format({'border': 1, 'num_format': '#,##0.00'})

        ws.write(0, 0, 'Stationery Stock Report', title)
        ws.write(1, 0, self.env.company.name)
        ws.write(2, 0, 'Branch: %s    Category: Stationery    As of: %s' % (
            self.branch_id.display_name or 'All Branches',
            self._as_of()))
        headers = ['Branch', 'Warehouse', 'Product', 'Category', 'UoM', 'On Hand']
        for c, h in enumerate(headers):
            ws.write(3, c, h, head)
        r = 4
        for wh in data:
            for l in wh['lines']:
                ws.write(r, 0, wh['branch'], cell)
                ws.write(r, 1, wh['warehouse'], cell)
                ws.write(r, 2, l['product'], cell)
                ws.write(r, 3, l['category'], cell)
                ws.write(r, 4, l['uom'], cell)
                ws.write_number(r, 5, l['qty'], num)
                r += 1
        if r > 4:
            ws.autofilter(3, 0, r - 1, len(headers) - 1)
        ws.set_column('A:B', 22)
        ws.set_column('C:C', 36)
        ws.set_column('D:D', 22)
        ws.set_column('E:E', 10)
        ws.set_column('F:F', 14)
        ws.freeze_panes(4, 0)
        wb.close()

        self.write({
            'file_data': base64.b64encode(out.getvalue()),
            'file_name': 'Stationery_Stock_%s.xlsx' % fields.Date.context_today(self),
        })
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/?model=%s&id=%d&field=file_data&filename_field=file_name&download=true'
                   % (self._name, self.id),
            'target': 'self',
        }