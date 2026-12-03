from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


def _time_selection():
    result = []
    for hour in range(1, 13):
        for minute in (0, 15, 30, 45):
            value = '%d:%02d' % (hour, minute)
            result.append((value, value))
    return result


TIME_SELECTION = _time_selection()
AMPM_SELECTION = [('AM', 'AM'), ('PM', 'PM')]


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    is_class = fields.Boolean(string='Is Class', compute='_compute_is_class', store=True)
    class_code = fields.Char(string='Class Code')
    class_size = fields.Integer(string='Class Size')
    class_language_id = fields.Many2one('school.language', string='Language')
    class_level_id = fields.Many2one('school.level', string='Level')
    class_teacher_id = fields.Many2one('language.teacher', string='Teacher')
    class_student_service_id = fields.Many2one('hr.employee', string='Student Service')
    class_city_id = fields.Many2one(
        'school.city', string='Branch (City)', domain=[('is_branch', '=', True)])
    class_start_date = fields.Date(string='Start Date')
    class_end_date = fields.Date(string='End Date')
    class_duration = fields.Char(
        string='Duration', compute='_compute_class_duration', store=True)
    class_time_from = fields.Selection(TIME_SELECTION, string='Class Time From')
    class_time_from_ampm = fields.Selection(AMPM_SELECTION, string='From AM/PM')
    class_time_to = fields.Selection(TIME_SELECTION, string='Class Time To')
    class_time_to_ampm = fields.Selection(AMPM_SELECTION, string='To AM/PM')
    class_time = fields.Char(
        string='Class Time', compute='_compute_class_time', store=True)
    class_student_count = fields.Integer(compute='_compute_class_student_count')

    @api.depends('categ_id')
    def _compute_is_class(self):
        class_categ = self.env.ref(
            'Language_School_Management.product_category_class', raise_if_not_found=False)
        for rec in self:
            rec.is_class = bool(class_categ and rec.categ_id == class_categ)

    @api.depends('class_start_date', 'class_end_date')
    def _compute_class_duration(self):
        for rec in self:
            start, end = rec.class_start_date, rec.class_end_date
            if start and end and end >= start:
                delta = relativedelta(end + timedelta(days=1), start)
                parts = []
                if delta.years:
                    parts.append('%d Year%s' % (delta.years, '' if delta.years == 1 else 's'))
                if delta.months:
                    parts.append('%d Month%s' % (delta.months, '' if delta.months == 1 else 's'))
                if delta.days:
                    parts.append('%d Day%s' % (delta.days, '' if delta.days == 1 else 's'))
                rec.class_duration = ' '.join(parts)
            else:
                rec.class_duration = False

    @api.depends('class_time_from', 'class_time_from_ampm',
                 'class_time_to', 'class_time_to_ampm')
    def _compute_class_time(self):
        for rec in self:
            if (rec.class_time_from and rec.class_time_from_ampm
                    and rec.class_time_to and rec.class_time_to_ampm):
                rec.class_time = '%s %s - %s %s' % (
                    rec.class_time_from, rec.class_time_from_ampm,
                    rec.class_time_to, rec.class_time_to_ampm)
            else:
                rec.class_time = False

    @api.constrains('class_start_date', 'class_end_date')
    def _check_class_dates(self):
        for rec in self:
            if rec.class_start_date and rec.class_end_date and rec.class_end_date < rec.class_start_date:
                raise ValidationError(_('End Date cannot be earlier than Start Date.'))

    def _compute_class_student_count(self):
        data = self.env['language.enrollment'].read_group(
            [('class_id', 'in', self.ids), ('state', '!=', 'cancelled')],
            ['class_id'], ['class_id'])
        counts = {d['class_id'][0]: d['class_id_count'] for d in data}
        for rec in self:
            rec.class_student_count = counts.get(rec.id, 0)

    @api.onchange('class_language_id')
    def _onchange_class_language_id(self):
        if self.class_level_id and self.class_level_id.language_id != self.class_language_id:
            self.class_level_id = False

    def action_view_students(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Student Data',
            'res_model': 'language.enrollment',
            'view_mode': 'tree,form',
            'domain': [('class_id', '=', self.id)],
            'context': {'default_class_id': self.id},
        }