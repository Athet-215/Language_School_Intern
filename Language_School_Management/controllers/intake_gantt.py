from datetime import timedelta

from odoo import fields, http
from odoo.http import request


class IntakeGantt(http.Controller):
    """Gantt-style page: for one intake, every class as a bar on the intake
    timeline with the number of enrolled students (Odoo 15 Community has no
    Gantt view, so this is a plain HTML/CSS page)."""

    @http.route('/school/intake_gantt', type='http', auth='user')
    def intake_gantt(self, intake_id=None, **kw):
        env = request.env
        intakes = env['school.intake'].search([], order='start_date desc, name')
        intake = intakes.filtered(lambda i: str(i.id) == str(intake_id))[:1] or intakes[:1]

        rows, months, today_pct, ticks = [], [], None, []
        if intake:
            start, end = intake.start_date, intake.end_date
            total = max((end - start).days + 1, 1)

            def pct(day):
                return round(max(0.0, min(100.0, (day - start).days * 100.0 / total)), 2)

            # month header
            day = start
            while day <= end:
                nxt = (day.replace(day=28) + timedelta(days=4)).replace(day=1)
                last = min(nxt - timedelta(days=1), end)
                months.append({
                    'label': day.strftime('%B %Y'),
                    'left': pct(day),
                    'width': round(((last - day).days + 1) * 100.0 / total, 2),
                })
                day = nxt
            # week lines
            day = start
            while day <= end:
                ticks.append(pct(day))
                day += timedelta(days=7)

            today = fields.Date.context_today(env['res.users'])
            if start <= today <= end:
                today_pct = pct(today)

            classes = env['product.template'].search([
                ('is_class', '=', True),
                ('class_intake_id', '=', intake.id),
            ], order='class_language_id, class_level_id, id')
            enrollments = env['language.enrollment'].search([
                ('class_id', 'in', classes.ids),
                ('state', '!=', 'cancelled'),
            ])
            by_class = {}
            for enr in enrollments:
                by_class.setdefault(enr.class_id.id, []).append(enr.student_id.name or '')

            for cls in classes:
                c_start = max(cls.class_start_date or start, start)
                c_end = min(cls.class_end_date or end, end)
                students = by_class.get(cls.id, [])
                size = cls.class_size or 0
                ratio = (len(students) * 100.0 / size) if size else 0
                if size and len(students) >= size:
                    color = 'full'
                elif ratio >= 50:
                    color = 'ok'
                else:
                    color = 'low'
                rows.append({
                    'cls': cls,
                    'left': pct(c_start),
                    'width': max(round(((c_end - c_start).days + 1) * 100.0 / total, 2), 1.5),
                    'count': len(students),
                    'size': size,
                    'color': color,
                    'names': ', '.join(students[:30]) + (' ...' if len(students) > 30 else ''),
                })

        totals = {
            'classes': len(rows),
            'students': sum(r['count'] for r in rows),
        }
        return request.render('Language_School_Management.intake_gantt_page', {
            'intakes': intakes,
            'intake': intake,
            'rows': rows,
            'months': months,
            'ticks': ticks,
            'today_pct': today_pct,
            'totals': totals,
        })