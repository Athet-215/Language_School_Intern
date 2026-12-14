from odoo import http
from odoo.http import request


class IntakeGantt(http.Controller):
    """Intake page: rows = classes, column = number of students (bar chart).
    Same URL / menu as before: /school/intake_gantt"""

    @http.route('/school/intake_gantt', type='http', auth='user')
    def intake_gantt(self, intake_id=None, **kw):
        env = request.env
        all_intakes = env['school.intake'].search([], order='start_date desc, name')
        show_all = intake_id == 'all'
        selected = all_intakes.filtered(lambda i: str(i.id) == str(intake_id))[:1]
        if not selected and not show_all:
            selected = all_intakes[:1]          # default: latest intake
        intakes = all_intakes if show_all else selected

        classes = env['product.template'].search([
            ('is_class', '=', True),
            ('class_intake_id', 'in', intakes.ids),
        ], order='class_language_id, class_level_id, id')
        enrollments = env['language.enrollment'].search([
            ('class_id', 'in', classes.ids),
            ('state', '!=', 'cancelled'),
        ])
        by_class = {}
        for enr in enrollments:
            by_class.setdefault(enr.class_id.id, []).append(enr.student_id.name or '')

        sections, max_val = [], 1
        for intake in intakes:
            rows = []
            for cls in classes.filtered(lambda c: c.class_intake_id == intake):
                names = by_class.get(cls.id, [])
                count, size = len(names), cls.class_size or 0
                max_val = max(max_val, count, size)
                rows.append({
                    'cls': cls, 'count': count, 'size': size,
                    'url': '/web#id=%s&model=product.template&view_type=form' % cls.id,
                    'names': ', '.join(names[:30]) + (' ...' if len(names) > 30 else ''),
                })
            sections.append({
                'intake': intake,
                'rows': rows,
                'total': sum(r['count'] for r in rows),
            })

        # one common axis (5 steps) so every bar is comparable
        axis_max = ((max_val + 4) // 5) * 5
        step = axis_max // 5

        def pct(value):
            return round(value * 100.0 / axis_max, 2)

        for sec in sections:
            for r in sec['rows']:
                r['count_pct'] = pct(r['count'])
                r['size_pct'] = pct(r['size'])
                if r['size'] and r['count'] >= r['size']:
                    r['color'] = 'full'
                elif r['size'] and r['count'] * 2 >= r['size']:
                    r['color'] = 'ok'
                else:
                    r['color'] = 'low'

        return request.render('Language_School_Management.intake_gantt_page', {
            'all_intakes': all_intakes,
            'selected': selected,
            'show_all': show_all,
            'sections': sections,
            'ticks': [{'value': step * i, 'pct': pct(step * i)} for i in range(6)],
            'totals': {
                'classes': sum(len(s['rows']) for s in sections),
                'students': sum(s['total'] for s in sections),
            },
        })