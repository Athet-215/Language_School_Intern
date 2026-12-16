import base64
import io
from datetime import datetime, time

import pytz

from odoo import fields, models, _
from odoo.exceptions import UserError


class PurchaseReportWizard(models.TransientModel):
    _name = 'purchase.report.wizard'
    _description = 'Purchase Report Wizard'

    date_from = fields.Date(
        string='From Date', required=True,
        default=lambda s: fields.Date.context_today(s).replace(day=1))
    date_to = fields.Date(
        string='To Date', required=True,
        default=lambda s: fields.Date.context_today(s))
    branch_id = fields.Many2one(
        'school.city', string='Branch',
        domain=[('is_branch', '=', True)],
        help='Leave empty to include all branches.')
    file_data = fields.Binary(readonly=True)
    file_name = fields.Char(readonly=True)

    # ------------------------------------------------------------------
    def _check_dates(self):
        self.ensure_one()
        if self.date_from > self.date_to:
            raise UserError(_('"From Date" must be earlier than or equal to "To Date".'))

    def _utc_bounds(self):
        """From/To dates (user's timezone) -> naive UTC datetimes."""
        tz = pytz.timezone(self.env.user.tz or 'UTC')
        start = tz.localize(datetime.combine(self.date_from, time.min))
        end = tz.localize(datetime.combine(self.date_to, time.max))
        return (start.astimezone(pytz.utc).replace(tzinfo=None),
                end.astimezone(pytz.utc).replace(tzinfo=None))

    def get_report_lines(self):
        """One dict per confirmed purchase order in the selected period."""
        self.ensure_one()
        self._check_dates()
        start, end = self._utc_bounds()
        domain = [
            ('state', 'in', ('purchase', 'done')),
            ('date_order', '>=', start),
            ('date_order', '<=', end),
        ]
        if self.branch_id:
            domain.append(('branch_id', '=', self.branch_id.id))
        orders = self.env['purchase.order'].search(domain, order='date_order, name')
        company = self.env.company
        lines = []
        for po in orders:
            local_dt = fields.Datetime.context_timestamp(self, po.date_order)
            amount = po.currency_id._convert(
                po.amount_total, company.currency_id, company,
                local_dt.date())
            lines.append({
                'date': local_dt.date(),
                'name': po.name,
                'branch': po.branch_id.display_name or '',
                'vendor': po.partner_id.display_name,
                'amount': amount,
            })
        return lines

    def get_totals(self):
        lines = self.get_report_lines()
        return {
            'amount': sum(l['amount'] for l in lines),
            'count': len(lines),
        }

    # ------------------------------------------------------------------
    def action_print_pdf(self):
        self.ensure_one()
        self._check_dates()
        return self.env.ref(
            'Language_School_Management.action_report_purchase_summary'
        ).report_action(self)

    def action_export_excel(self):
        self.ensure_one()
        try:
            import xlsxwriter
        except ImportError:
            raise UserError(_('Python package xlsxwriter is required (pip install xlsxwriter).'))
        lines = self.get_report_lines()
        cur = self.env.company.currency_id.name

        out = io.BytesIO()
        wb = xlsxwriter.Workbook(out, {'in_memory': True})
        ws = wb.add_worksheet('Purchase Report')
        title = wb.add_format({'bold': True, 'font_size': 14})
        head = wb.add_format({'bold': True, 'bg_color': '#D9E1F2', 'border': 1, 'align': 'center'})
        cell = wb.add_format({'border': 1})
        datef = wb.add_format({'border': 1, 'num_format': 'yyyy-mm-dd'})
        num = wb.add_format({'border': 1, 'num_format': '#,##0.00'})
        tot = wb.add_format({'bold': True, 'border': 1, 'num_format': '#,##0.00', 'bg_color': '#F2F2F2'})
        totl = wb.add_format({'bold': True, 'border': 1, 'bg_color': '#F2F2F2'})

        ws.write(0, 0, 'Purchase Report', title)
        ws.write(1, 0, self.env.company.name)
        ws.write(2, 0, 'From %s to %s    Branch: %s' % (
            self.date_from, self.date_to,
            self.branch_id.display_name or 'All Branches'))
        headers = ['Date', 'PO No.', 'Branch', 'Vendor', 'Amount (%s)' % cur]
        for c, h in enumerate(headers):
            ws.write(3, c, h, head)
        r = 4
        for l in lines:
            ws.write_datetime(r, 0, datetime.combine(l['date'], time.min), datef)
            ws.write(r, 1, l['name'], cell)
            ws.write(r, 2, l['branch'], cell)
            ws.write(r, 3, l['vendor'], cell)
            ws.write_number(r, 4, l['amount'], num)
            r += 1
        for c in range(4):
            ws.write(r, c, 'TOTAL' if c == 0 else '', totl)
        if lines:
            ws.write_formula(r, 4, '=SUM(E5:E%d)' % r, tot,
                             sum(l['amount'] for l in lines))
        else:
            ws.write_number(r, 4, 0, tot)
        ws.set_column('A:A', 18)
        ws.set_column('B:B', 28)
        ws.set_column('C:C', 22)
        ws.set_column('D:D', 30)
        ws.set_column('E:E', 20)
        ws.freeze_panes(4, 0)
        wb.close()

        self.write({
            'file_data': base64.b64encode(out.getvalue()),
            'file_name': 'Purchase_%s_to_%s.xlsx' % (self.date_from, self.date_to),
        })
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/?model=%s&id=%d&field=file_data&filename_field=file_name&download=true'
                   % (self._name, self.id),
            'target': 'self',
        }