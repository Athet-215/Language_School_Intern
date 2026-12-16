from odoo import fields, http
from odoo.http import request
from odoo.addons.portal.controllers.portal import CustomerPortal

from ..models.student_attendance import MAX_DATES


class StudentPortal(CustomerPortal):
    """Student portal: a student who logs in sees ONLY his/her own attendance (and the
    quizzes, see Language_School_Management) and can tick his/her own attendance for today.

    Every page reads with sudo() but always filters on the logged-in user's own partner,
    so the Portal group itself gets no access right on any school model."""

    # ------------------------------------------------------------------ helpers
    def _student_partner(self):
        partner = request.env.user.partner_id
        return partner if partner.sudo().is_student else request.env['res.partner']

    def _self_tick_days(self):
        """How many days back a student may tick his/her own attendance.
        System Parameter language_attendance.student_self_days, default 0 = only on the class day."""
        value = request.env['ir.config_parameter'].sudo().get_param(
            'language_attendance.student_self_days', '0')
        try:
            return max(int(value), 0)
        except (TypeError, ValueError):
            return 0

    def _student_enrollments(self, partner):
        return request.env['language.enrollment'].sudo().search([
            ('student_id', '=', partner.id),
            ('state', '!=', 'cancelled'),
        ], order='id desc')

    # ------------------------------------------------------------------ /my home
    def _prepare_portal_layout_values(self):
        values = super()._prepare_portal_layout_values()
        values['is_student_portal'] = bool(self._student_partner())
        return values

    # ------------------------------------------------------------------ attendance
    @http.route('/my/student/attendance', type='http', auth='user', website=True)
    def student_attendance(self, **kw):
        partner = self._student_partner()
        if not partner:
            return request.redirect('/my')
        today = fields.Date.context_today(request.env['res.users'])
        back = self._self_tick_days()
        blocks = []
        for enr in self._student_enrollments(partner):
            cls = enr.class_id
            sheet = request.env['language.student.attendance'].sudo().search(
                [('class_id', '=', cls.id)], limit=1)
            line = sheet.line_ids.filtered(lambda l: l.student_id == partner)[:1]
            can_fill = enr.state == 'enrolled' and (not sheet or sheet.state == 'draft')
            rows, present, held = [], 0, 0
            for idx, day in enumerate(cls._get_class_dates()[:MAX_DATES], 1):
                ticked = bool(line and line['d%d' % idx])
                if ticked:
                    status = 'present'
                    present += 1
                elif day > today:
                    status = 'upcoming'
                else:
                    status = 'absent'
                if day <= today:
                    held += 1
                rows.append({
                    'idx': idx,
                    'date': day.strftime('%d-%m-%Y'),
                    'weekday': day.strftime('%A'),
                    'status': status,
                    # the student can mark Present / Absent on the class day (or up to `back` days later)
                    'can_mark': can_fill and 0 <= (today - day).days <= back,
                })
            blocks.append({'cls': cls, 'rows': rows, 'present': present, 'held': held})
        values = self._prepare_portal_layout_values()
        values.update(page_name='student_attendance', blocks=blocks)
        return request.render('language_attendance.portal_student_attendance', values)

    @http.route('/my/student/attendance/mark', type='http', auth='user',
                methods=['POST'], website=True)
    def student_attendance_mark(self, class_id=None, idx=None, mark='present', **kw):
        """The student marks his/her own attendance Present or Absent on the class day (or up to N days later, see _self_tick_days).
        The tick is written on the same Student Attendance line the staff see."""
        partner = self._student_partner()
        if not partner:
            return request.redirect('/my')
        try:
            class_id, idx = int(class_id), int(idx)
        except (TypeError, ValueError):
            return request.redirect('/my/student/attendance')
        enr = self._student_enrollments(partner).filtered(
            lambda e: e.class_id.id == class_id and e.state == 'enrolled')[:1]
        if enr:
            cls = enr.class_id
            today = fields.Date.context_today(request.env['res.users'])
            dates = cls._get_class_dates()[:MAX_DATES]
            if 1 <= idx <= len(dates) and 0 <= (today - dates[idx - 1]).days <= self._self_tick_days():
                sheet = request.env['language.student.attendance'].sudo()\
                    ._get_or_create_for_class(cls)
                if sheet.state == 'draft':
                    sheet._sync_students()
                    line = sheet.line_ids.filtered(lambda l: l.student_id == partner)[:1]
                    present = mark != 'absent'
                    if line and bool(line['d%d' % idx]) != present:
                        line.write({'d%d' % idx: present})
                        # audit trail: who changed which day, and when
                        sheet.message_post(body='%s marked himself/herself %s on %s (portal).' % (
                            partner.name, 'present' if present else 'absent',
                            dates[idx - 1].strftime('%d-%m-%Y')), author_id=partner.id)
        return request.redirect('/my/student/attendance')