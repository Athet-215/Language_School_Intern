# -*- coding: utf-8 -*-
import base64
import io
import re

import xlsxwriter

from odoo import _, api, fields, models
from odoo.exceptions import UserError

MAX_DATES = 40


class LanguageAttendanceReportWizard(models.TransientModel):
    """Attendance > Reports > Attendance Report: downloads an Excel file with the
    Student Attendance and / or Teacher Attendance of the chosen classes."""
    _name = 'language.attendance.report.wizard'
    _description = 'Attendance Report'

    include_student = fields.Boolean(string='Student Attendance', default=True)
    include_teacher = fields.Boolean(string='Teacher Attendance', default=True)
    intake_id = fields.Many2one(
        'school.intake', string='Intake',
        help='Only the classes opened in this intake.')
    class_ids = fields.Many2many(
        'product.template', string='Classes', domain=[('is_class', '=', True)],
        help='Leave empty for all classes.')
    date_from = fields.Date(string='Date From')
    date_to = fields.Date(string='Date To')
    file_data = fields.Binary(string='File', readonly=True)
    file_name = fields.Char(string='File Name')

    # ------------------------------------------------------------------ helpers
    def _class_domain(self):
        domain = [('is_class', '=', True)]
        if self.intake_id:
            domain.append(('class_intake_id', '=', self.intake_id.id))
        return domain

    @api.onchange('intake_id')
    def _onchange_intake_id(self):
        """Intake chosen: the Classes list only offers the classes of that intake
        and the classes that do not belong to it are removed from the selection."""
        if self.intake_id:
            self.class_ids = self.class_ids.filtered(
                lambda c: c.class_intake_id == self.intake_id)
        return {'domain': {'class_ids': self._class_domain()}}

    @staticmethod
    def _fmt(day):
        return '%d.%d.%d' % (day.day, day.month, day.year)

    def _class_dates(self, cls):
        """The class days inside the chosen period."""
        return [d for d in cls._get_class_dates()[:MAX_DATES]
                if (not self.date_from or d >= self.date_from)
                and (not self.date_to or d <= self.date_to)]

    @staticmethod
    def _sheet_name(used, text):
        name = re.sub(r'[\[\]:*?/\\]', ' ', text or 'Sheet')[:31].strip() or 'Sheet'
        base, n = name, 2
        while name.lower() in used:
            name = '%s %d' % (base[:28], n)
            n += 1
        used.add(name.lower())
        return name

    # ------------------------------------------------------------------ download
    def action_download(self):
        self.ensure_one()
        if not (self.include_student or self.include_teacher):
            raise UserError(_('Please choose Student Attendance and / or Teacher Attendance.'))
        classes = self.class_ids or self.env['product.template'].search(
            self._class_domain(), order='name')
        classes = classes.filtered(lambda c: self._class_dates(c))
        if not classes:
            raise UserError(_('No class days found for the chosen classes / period.'))

        output = io.BytesIO()
        book = xlsxwriter.Workbook(output, {'in_memory': True})
        f = {
            'title': book.add_format({'bold': True, 'font_size': 14}),
            'bold': book.add_format({'bold': True}),
            'head': book.add_format({'bold': True, 'bg_color': '#714B67', 'font_color': '#FFFFFF',
                                     'border': 1, 'align': 'center', 'valign': 'vcenter'}),
            'text': book.add_format({'border': 1}),
            'cell': book.add_format({'border': 1, 'align': 'center'}),
            'p': book.add_format({'border': 1, 'align': 'center', 'bg_color': '#C6EFCE',
                                  'font_color': '#006100'}),
            'a': book.add_format({'border': 1, 'align': 'center', 'bg_color': '#FFC7CE',
                                  'font_color': '#9C0006'}),
            'pct': book.add_format({'border': 1, 'align': 'center', 'num_format': '0.0"%"',
                                    'bold': True}),
        }
        used = {'summary'}
        today = fields.Date.context_today(self)
        summary = []
        summary_sheet = book.add_worksheet('Summary') if self.include_student else None
        if self.include_student:
            for cls in classes:
                summary += self._student_sheet(book, f, used, cls, today)
        if self.include_teacher:
            self._teacher_sheet(book, f, used, classes, today)
        if summary_sheet:
            self._summary_sheet(summary_sheet, f, summary)
        book.close()

        name = 'Attendance Report %s.xlsx' % fields.Date.context_today(self)
        self.write({'file_data': base64.b64encode(output.getvalue()), 'file_name': name})
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/?model=%s&id=%s&field=file_data&filename_field=file_name'
                   '&download=true' % (self._name, self.id),
            'target': 'self',
        }

    # ------------------------------------------------------------------ sheets
    def _period_text(self):
        if self.date_from or self.date_to:
            return '%s - %s' % (self._fmt(self.date_from) if self.date_from else '...',
                                self._fmt(self.date_to) if self.date_to else '...')
        return 'Whole class period'

    def _student_sheet(self, book, f, used, cls, today):
        sheet = book.add_worksheet(self._sheet_name(used, cls.name))
        dates = self._class_dates(cls)
        lines = self.env['language.student.attendance.line'].search(
            [('class_id', '=', cls.id)]).sorted(lambda l: l.student_id.name or '')
        sheet.write(0, 0, 'Student Attendance - %s' % cls.name, f['title'])
        sheet.write(1, 0, 'Teacher: %s' % (cls.class_teacher_id.name or '-'), f['bold'])
        sheet.write(2, 0, 'Period: %s    Printed: %s' % (self._period_text(), self._fmt(today)),
                    f['bold'])
        head = 4
        heads = ['No', 'Student ID', 'Student Name'] + [self._fmt(d) for d in dates] + \
                ['Days Held', 'Present', 'Absent', 'Present %']
        for col, text in enumerate(heads):
            sheet.write(head, col, text, f['head'])
        all_dates = cls._get_class_dates()[:MAX_DATES]
        total_pct, rows = 0.0, 0
        for r, line in enumerate(lines, head + 1):
            sheet.write(r, 0, r - head, f['cell'])
            sheet.write(r, 1, line.student_id.student_code or '', f['text'])
            sheet.write(r, 2, line.student_id.name or '', f['text'])
            held = present = 0
            for c, day in enumerate(dates, 3):
                if day > today:
                    sheet.write(r, c, '', f['cell'])
                    continue
                held += 1
                if line['d%d' % (all_dates.index(day) + 1)]:
                    present += 1
                    sheet.write(r, c, 'P', f['p'])
                else:
                    sheet.write(r, c, 'A', f['a'])
            base = 3 + len(dates)
            pct = (present * 100.0 / held) if held else 0.0
            sheet.write(r, base, held, f['cell'])
            sheet.write(r, base + 1, present, f['cell'])
            sheet.write(r, base + 2, held - present, f['cell'])
            sheet.write(r, base + 3, pct, f['pct'])
            total_pct += pct
            rows += 1
        sheet.set_column(0, 0, 5)
        sheet.set_column(1, 1, 12)
        sheet.set_column(2, 2, 26)
        sheet.set_column(3, 3 + len(dates) + 3, 11)
        sheet.freeze_panes(head + 1, 3)
        sheet.write(head + rows + 2, 0, 'P = Present, A = Absent (blank = class day not yet held). '
                    'Present % = Present / Days Held', f['bold'])
        return [(cls.name, rows, len(dates), (total_pct / rows) if rows else 0.0)]

    def _teacher_sheet(self, book, f, used, classes, today):
        sheet = book.add_worksheet(self._sheet_name(used, 'Teacher Attendance'))
        Attendance = self.env['language.teacher.attendance']
        sheet.write(0, 0, 'Teacher Attendance', f['title'])
        sheet.write(1, 0, 'Period: %s    Printed: %s' % (self._period_text(), self._fmt(today)),
                    f['bold'])
        r = 3
        max_cols = 0
        for cls in classes:
            dates = self._class_dates(cls)
            all_dates = cls._get_class_dates()[:MAX_DATES]
            repls = Attendance._get_replacements(cls)
            rows = Attendance.search([('class_id', '=', cls.id)]).sorted(
                lambda x: (x.is_replacement, x.teacher_id.name or ''))
            sheet.write(r, 0, cls.name, f['bold'])
            r += 1
            heads = ['No', 'Teacher'] + [self._fmt(d) for d in dates] + \
                    ['Duty Days', 'Present', 'Absent', 'Present %', 'Remark']
            for col, text in enumerate(heads):
                sheet.write(r, col, text, f['head'])
            max_cols = max(max_cols, len(heads))
            for n, row in enumerate(rows, 1):
                r += 1
                sheet.write(r, 0, n, f['cell'])
                sheet.write(r, 1, row.teacher_id.name or '', f['text'])
                duty = present = 0
                for c, day in enumerate(dates, 2):
                    if Attendance._duty_teacher(cls, day, repls) != row.teacher_id:
                        sheet.write(r, c, '-', f['cell'])   # another teacher (Replacement)
                    elif day > today:
                        sheet.write(r, c, '', f['cell'])
                    else:
                        duty += 1
                        if row['d%d' % (all_dates.index(day) + 1)]:
                            present += 1
                            sheet.write(r, c, 'P', f['p'])
                        else:
                            sheet.write(r, c, 'A', f['a'])
                base = 2 + len(dates)
                sheet.write(r, base, duty, f['cell'])
                sheet.write(r, base + 1, present, f['cell'])
                sheet.write(r, base + 2, duty - present, f['cell'])
                sheet.write(r, base + 3, (present * 100.0 / duty) if duty else 0.0, f['pct'])
                sheet.write(r, base + 4, row.remark or '', f['text'])
            r += 2
        sheet.set_column(0, 0, 5)
        sheet.set_column(1, 1, 26)
        sheet.set_column(2, max_cols + 3, 11)
        sheet.write(r, 0, 'P = Present, A = Absent, - = Replacement teacher on duty, '
                    'blank = class day not yet held. Present % = Present / Duty Days', f['bold'])

    def _summary_sheet(self, sheet, f, summary):
        sheet.write(0, 0, 'Student Attendance Summary', f['title'])
        for col, text in enumerate(['Class', 'Students', 'Class Days', 'Average Present %']):
            sheet.write(2, col, text, f['head'])
        for r, (name, students, days, avg) in enumerate(summary, 3):
            sheet.write(r, 0, name, f['text'])
            sheet.write(r, 1, students, f['cell'])
            sheet.write(r, 2, days, f['cell'])
            sheet.write(r, 3, avg, f['pct'])
        sheet.set_column(0, 0, 34)
        sheet.set_column(1, 3, 18)