from odoo import _, fields, http
from odoo.http import request
from odoo.addons.portal.controllers.portal import CustomerPortal

from ..models.student_attendance import MAX_DATES

PAYMENT_STATE = {
    'not_paid': 'Not Paid', 'in_payment': 'In Payment', 'paid': 'Paid',
    'partial': 'Partially Paid', 'reversed': 'Reversed', 'invoicing_legacy': 'Invoicing App Legacy',
}


class StudentPortal(CustomerPortal):
    """Student portal: a student who logs in sees ONLY his/her own classes, attendance,
    invoices and teachers.

    Every page reads with sudo() but always filters on the logged-in user's own partner,
    so the Portal group itself gets no access right on any school model."""

    # ------------------------------------------------------------------ helpers
    def _student_partner(self):
        partner = request.env.user.partner_id
        return partner if partner.sudo().is_student else request.env['res.partner']

    def _student_enrollments(self, partner):
        return request.env['language.enrollment'].sudo().search([
            ('student_id', '=', partner.id),
            ('state', '!=', 'cancelled'),
        ], order='id desc')

    def _student_invoices(self, partner):
        return request.env['account.move'].sudo().search([
            ('student_id', '=', partner.id),
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
        ], order='invoice_date desc, id desc')

    # ------------------------------------------------------------------ /my home
    def _prepare_portal_layout_values(self):
        values = super()._prepare_portal_layout_values()
        values['is_student_portal'] = bool(self._student_partner())
        return values

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        partner = self._student_partner()
        if partner:
            if 'student_class_count' in counters:
                values['student_class_count'] = len(self._student_enrollments(partner))
            if 'student_invoice_count' in counters:
                values['student_invoice_count'] = len(self._student_invoices(partner))
        return values

    # ------------------------------------------------------------------ pages
    @http.route('/my/student/classes', type='http', auth='user', website=True)
    def student_classes(self, **kw):
        partner = self._student_partner()
        if not partner:
            return request.redirect('/my')
        values = self._prepare_portal_layout_values()
        values.update(page_name='student_classes',
                      enrollments=self._student_enrollments(partner))
        return request.render('language_attendance.portal_student_classes', values)

    @http.route('/my/student/teachers', type='http', auth='user', website=True)
    def student_teachers(self, **kw):
        partner = self._student_partner()
        if not partner:
            return request.redirect('/my')
        teachers = {}
        for enr in self._student_enrollments(partner):
            teacher = enr.class_id.class_teacher_id
            if teacher:
                teachers.setdefault(teacher, []).append(enr.class_id)
        values = self._prepare_portal_layout_values()
        values.update(page_name='student_teachers', teachers=list(teachers.items()))
        return request.render('language_attendance.portal_student_teachers', values)

    @http.route('/my/student/attendance', type='http', auth='user', website=True)
    def student_attendance(self, **kw):
        partner = self._student_partner()
        if not partner:
            return request.redirect('/my')
        today = fields.Date.context_today(request.env['res.users'])
        blocks = []
        for enr in self._student_enrollments(partner):
            cls = enr.class_id
            sheet = request.env['language.student.attendance'].sudo().search(
                [('class_id', '=', cls.id)], limit=1)
            line = sheet.line_ids.filtered(lambda l: l.student_id == partner)[:1]
            rows, present, held = [], 0, 0
            for idx, day in enumerate(cls._get_class_dates()[:MAX_DATES], 1):
                if not line or day > today:
                    status = 'upcoming' if day > today else 'none'
                elif line['d%d' % idx]:
                    status, present, held = 'present', present + 1, held + 1
                else:
                    status, held = 'absent', held + 1
                rows.append({
                    'date': day.strftime('%d-%m-%Y'),
                    'weekday': day.strftime('%A'),
                    'status': status,
                })
            blocks.append({'cls': cls, 'rows': rows, 'present': present, 'held': held})
        values = self._prepare_portal_layout_values()
        values.update(page_name='student_attendance', blocks=blocks)
        return request.render('language_attendance.portal_student_attendance', values)

    @http.route('/my/student/invoices', type='http', auth='user', website=True)
    def student_invoices(self, **kw):
        partner = self._student_partner()
        if not partner:
            return request.redirect('/my')
        rows = []
        for inv in self._student_invoices(partner):
            token = inv._portal_ensure_token()
            rows.append({
                'inv': inv,
                'payment': _(PAYMENT_STATE.get(inv.payment_state, inv.payment_state or '')),
                'url': '/my/invoices/%s?access_token=%s&report_type=pdf&download=true' % (
                    inv.id, token),
            })
        values = self._prepare_portal_layout_values()
        values.update(page_name='student_invoices', rows=rows)
        return request.render('language_attendance.portal_student_invoices', values)