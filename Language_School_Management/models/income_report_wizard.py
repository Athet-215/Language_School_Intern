import base64
import io
from calendar import monthrange
from datetime import date, datetime, time

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class SaleIncomeReportWizard(models.TransientModel):
    _name = 'sale.income.report.wizard'
    _description = 'Sale Monthly Income Report Wizard'

    month = fields.Selection(
        [(str(i), m) for i, m in enumerate(
            ['January', 'February', 'March', 'April', 'May', 'June', 'July',
             'August', 'September', 'October', 'November', 'December'], 1)],
        required=True, default=lambda s: str(date.today().month))
    year = fields.Integer(required=True, default=lambda s: date.today().year)
    branch_id = fields.Many2one('school.city', string='Branch',
                                domain=[('is_branch', '=', True)],
                                help='Leave empty to include all branches.')
    date_from = fields.Date(compute='_compute_dates')
    date_to = fields.Date(compute='_compute_dates')
    file_data = fields.Binary(readonly=True)
    file_name = fields.Char(readonly=True)

    @api.depends('month', 'year')
    def _compute_dates(self):
        for rec in self:
            if rec.month and rec.year:
                m, y = int(rec.month), rec.year
                rec.date_from = date(y, m, 1)
                rec.date_to = date(y, m, monthrange(y, m)[1])
            else:
                rec.date_from = rec.date_to = False

    # ------------------------------------------------------------------
    def get_report_lines(self):
        """One dict per confirmed sale order in the selected month."""
        self.ensure_one()
        domain = [
            ('state', 'in', ('sale', 'done')),
            ('date_order', '>=', datetime.combine(self.date_from, time.min)),
            ('date_order', '<=', datetime.combine(self.date_to, time.max)),
        ]
        if self.branch_id:
            domain.append(('branch_id', '=', self.branch_id.id))
        orders = self.env['sale.order'].search(domain, order='date_order, name')
        has_branch = 'branch_id' in orders._fields
        has_student = 'student_id' in orders._fields
        company = self.env.company
        lines = []
        for so in orders:
            invoices = so.invoice_ids.filtered(
                lambda i: i.state == 'posted' and i.move_type == 'out_invoice')
            total = so.amount_total
            paid = sum(
                i.currency_id._convert(
                    i.amount_total - i.amount_residual, company.currency_id,
                    company, i.invoice_date or so.date_order.date())
                for i in invoices)
            lines.append({
                'date': so.date_order.date(),
                'name': so.name,
                'branch': so.branch_id.display_name if has_branch and so.branch_id else '',
                'student': so.student_id.display_name if has_student and so.student_id else '',
                'customer': so.partner_id.display_name,
                'total': total,
                'paid': paid,
                'balance': total - paid,
                'currency': so.currency_id,
            })
        return lines

    def get_totals(self):
        lines = self.get_report_lines()
        return {
            'total': sum(l['total'] for l in lines),
            'paid': sum(l['paid'] for l in lines),
            'balance': sum(l['balance'] for l in lines),
            'count': len(lines),
        }

    # ------------------------------------------------------------------
    def action_print_pdf(self):
        self.ensure_one()
        return self.env.ref(
            'Language_School_Management.action_report_sale_income').report_action(self)

    def action_export_excel(self):
        self.ensure_one()
        try:
            import xlsxwriter
        except ImportError:
            raise UserError(_('Python package xlsxwriter is required (pip install xlsxwriter).'))
        lines = self.get_report_lines()
        out = io.BytesIO()
        wb = xlsxwriter.Workbook(out, {'in_memory': True})
        ws = wb.add_worksheet('Monthly Income')
        title = wb.add_format({'bold': True, 'font_size': 14})
        head = wb.add_format({'bold': True, 'bg_color': '#D9E1F2', 'border': 1, 'align': 'center'})
        cell = wb.add_format({'border': 1})
        datef = wb.add_format({'border': 1, 'num_format': 'yyyy-mm-dd'})
        num = wb.add_format({'border': 1, 'num_format': '#,##0.00'})
        tot = wb.add_format({'bold': True, 'border': 1, 'num_format': '#,##0.00', 'bg_color': '#F2F2F2'})
        totl = wb.add_format({'bold': True, 'border': 1, 'bg_color': '#F2F2F2'})

        month_name = dict(self._fields['month'].selection)[self.month]
        ws.write(0, 0, 'Sale Monthly Income Report - %s %s' % (month_name, self.year), title)
        ws.write(1, 0, self.env.company.name)
        ws.write(2, 0, 'Branch: %s' % (self.branch_id.display_name or 'All Branches'))
        headers = ['Date', 'Order No.', 'Branch', 'Student', 'Customer',
                   'Paid (%s)' % self.env.company.currency_id.name]
        for c, h in enumerate(headers):
            ws.write(3, c, h, head)
        r = 4
        for l in lines:
            ws.write_datetime(r, 0, datetime.combine(l['date'], time.min), datef)
            ws.write(r, 1, l['name'], cell)
            ws.write(r, 2, l['branch'], cell)
            ws.write(r, 3, l['student'], cell)
            ws.write(r, 4, l['customer'], cell)
            ws.write_number(r, 5, l['paid'], num)
            r += 1
        for c in range(5):
            ws.write(r, c, 'TOTAL' if c == 0 else '', totl)
        if lines:
            ws.write_formula(r, 5, '=SUM(F5:F%d)' % r, tot,
                             sum(l['paid'] for l in lines))
        else:
            ws.write_number(r, 5, 0, tot)
        ws.set_column('A:A', 18)
        ws.set_column('B:B', 28)
        ws.set_column('C:E', 22)
        ws.set_column('F:F', 16)
        ws.freeze_panes(4, 0)
        wb.close()

        self.write({
            'file_data': base64.b64encode(out.getvalue()),
            'file_name': 'Sale_Income_%s_%02d.xlsx' % (self.year, int(self.month)),
        })
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/?model=%s&id=%d&field=file_data&filename_field=file_name&download=true'
                   % (self._name, self.id),
            'target': 'self',
        }