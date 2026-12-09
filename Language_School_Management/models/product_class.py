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
    class_code = fields.Char(
        string='Class Code', readonly=True, copy=False,
        help='Generated automatically: Language code - Level - Batch no. (e.g. JPN-N5-0001)')
    class_code_description = fields.Char(
        string='Description', compute='_compute_class_code_description', store=True)
    class_size = fields.Integer(string='Class Size')
    class_language_id = fields.Many2one('school.language', string='Language')
    class_level_id = fields.Many2one('school.level', string='Level')
    class_intake_id = fields.Many2one('school.intake', string='Intake')
    class_teacher_id = fields.Many2one(
        'res.partner', string='Teacher', domain=[('is_teacher', '=', True)])
    class_student_service_id = fields.Many2one('hr.employee', string='Student Service')
    class_city_id = fields.Many2one(
        'school.city', string='Branch (City)', domain=[('is_branch', '=', True)])

    class_room_id = fields.Many2one('language.room', string='Room')
    class_type = fields.Selection(
        [('hybrid', 'Hybrid'), ('campus', 'Campus'), ('online', 'Online')],
        string='Type', default='campus')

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

    @api.model
    def _get_class_category(self):
        """The 'Class' product category, found by its xml-id name so that it
        works whatever the (upper/lower) case of the module name is."""
        data = self.env['ir.model.data'].sudo().search(
            [('name', '=', 'product_category_class'), ('model', '=', 'product.category')],
            limit=1)
        return self.env['product.category'].browse(data.res_id)

    @api.depends('categ_id')
    def _compute_is_class(self):
        class_categ = self._get_class_category()
        for rec in self:
            rec.is_class = bool(class_categ and rec.categ_id == class_categ)

    @api.model
    def _class_description(self, language, level, code):
        """Language - Level - Batch no. written out, e.g. "Japanese - N5 - Batch 1"."""
        batch = (code or '').rsplit('-', 1)[-1]
        if batch.isdigit():
            batch = str(int(batch))
        return '%s - %s - Batch %s' % (language.name, level.name, batch)

    @api.depends('class_code', 'class_language_id', 'class_level_id')
    def _compute_class_code_description(self):
        for rec in self:
            if rec.class_language_id and rec.class_level_id and rec.class_code:
                rec.class_code_description = self._class_description(
                    rec.class_language_id, rec.class_level_id, rec.class_code)
            else:
                rec.class_code_description = False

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

    @api.onchange('class_language_id', 'class_level_id')
    def _onchange_class_preview(self):
        """New class: show the Class Code and Class Description straight away.
        (The final values are generated again when the class is saved.)"""
        if self._origin.id:
            return
        if self.class_language_id and self.class_level_id:
            code = self._generate_class_code(self.class_language_id, self.class_level_id)
            self.class_code = code
            self.name = self._class_description(
                self.class_language_id, self.class_level_id, code)
        else:
            self.class_code = False
            self.name = False

    @api.onchange('class_intake_id')
    def _onchange_class_intake_id(self):
        if self.class_intake_id:
            self.class_start_date = self.class_intake_id.start_date
            self.class_end_date = self.class_intake_id.end_date

    @api.constrains('class_intake_id', 'class_start_date', 'class_end_date')
    def _check_class_within_intake(self):
        for rec in self:
            intake = rec.class_intake_id
            if not intake:
                continue
            if ((rec.class_start_date and rec.class_start_date < intake.start_date)
                    or (rec.class_end_date and rec.class_end_date > intake.end_date)):
                raise ValidationError(_(
                    'The class dates must be inside the intake "%(name)s" (%(start)s - %(end)s).',
                    name=intake.display_name, start=intake.start_date, end=intake.end_date))

    @api.constrains('class_language_id', 'class_level_id', 'class_intake_id',
                    'class_start_date', 'class_end_date')
    def _check_class_batch_overlap(self):
        """Same Language + Level: one batch per intake, and the dates must not overlap."""
        for rec in self.filtered('is_class'):
            if not (rec.class_language_id and rec.class_level_id):
                continue
            others = self.search([
                ('is_class', '=', True),
                ('id', '!=', rec.id),
                ('class_language_id', '=', rec.class_language_id.id),
                ('class_level_id', '=', rec.class_level_id.id),
            ])
            label = '%s - %s' % (rec.class_language_id.name, rec.class_level_id.name)
            if rec.class_intake_id:
                same_intake = others.filtered(lambda o: o.class_intake_id == rec.class_intake_id)
                if same_intake:
                    raise ValidationError(_(
                        '%(label)s is already opened in intake "%(intake)s" (%(code)s).',
                        label=label, intake=rec.class_intake_id.display_name,
                        code=same_intake[0].class_code or same_intake[0].name))
            if rec.class_start_date and rec.class_end_date:
                for other in others:
                    if (other.class_start_date and other.class_end_date
                            and other.class_start_date <= rec.class_end_date
                            and other.class_end_date >= rec.class_start_date):
                        raise ValidationError(_(
                            '%(label)s dates overlap with %(code)s (%(start)s - %(end)s).',
                            label=label, code=other.class_code or other.name,
                            start=other.class_start_date, end=other.class_end_date))


    @api.onchange('class_type')
    def _onchange_class_type(self):
        # Online class: no room
        if self.class_type == 'online':
            self.class_room_id = False

    @api.constrains('class_type', 'class_room_id')
    def _check_class_type_room(self):
        for rec in self:
            if rec.is_class and rec.class_type == 'online' and rec.class_room_id:
                raise ValidationError(_('An Online class cannot have a Room.'))

    @api.onchange('class_city_id')
    def _onchange_class_city_id(self):
        if self.class_room_id and self.class_room_id.branch_city_id != self.class_city_id:
            self.class_room_id = False



    @api.onchange('class_language_id')
    def _onchange_class_language_id(self):
        if self.class_level_id and self.class_level_id.language_id != self.class_language_id:
            self.class_level_id = False

    @api.model
    def _class_code_prefix(self, language, level):
        return '%s-%s-' % ((language.code or language.name or 'XX').upper(), level.name)

    @api.model
    def _generate_class_code(self, language, level, taken=()):
        """LANGUAGE CODE - LEVEL - BATCH NO. (e.g. JPN-N5-0001). The batch no. is the
        highest existing one for this language + level, plus 1."""
        prefix = self._class_code_prefix(language, level)
        existing = self.sudo().with_context(active_test=False).search(
            [('class_level_id', '=', level.id)]).mapped('class_code')
        numbers = []
        for code in list(existing) + list(taken):
            if code and code.startswith(prefix) and code[len(prefix):].isdigit():
                numbers.append(int(code[len(prefix):]))
        return '%s%04d' % (prefix, (max(numbers) if numbers else 0) + 1)

    @api.model_create_multi
    def create(self, vals_list):
        taken = []
        for vals in vals_list:
            if vals.get('class_language_id') and vals.get('class_level_id'):
                language = self.env['school.language'].browse(vals['class_language_id'])
                level = self.env['school.level'].browse(vals['class_level_id'])
                vals['class_code'] = self._generate_class_code(language, level, taken)
                vals['name'] = self._class_description(language, level, vals['class_code'])
                taken.append(vals['class_code'])
        records = super().create(vals_list)
        student_id = self.env.context.get('enroll_student_id')
        if student_id:
            enrollment = self.env['language.enrollment']
            for rec in records.filtered('is_class'):
                enrollment.create({'student_id': student_id, 'class_id': rec.id})
        return records

    def write(self, vals):
        if 'class_language_id' in vals or 'class_level_id' in vals:
            result = True
            for rec in self:
                rec_vals = dict(vals)
                language = (vals['class_language_id'] if 'class_language_id' in vals
                            else rec.class_language_id.id)
                level_id = (vals['class_level_id'] if 'class_level_id' in vals
                            else rec.class_level_id.id)
                if language and level_id and (level_id != rec.class_level_id.id or not rec.class_code):
                    lang_rec = self.env['school.language'].browse(language)
                    level_rec = self.env['school.level'].browse(level_id)
                    rec_vals['class_code'] = self._generate_class_code(lang_rec, level_rec)
                    rec_vals['name'] = self._class_description(
                        lang_rec, level_rec, rec_vals['class_code'])
                result = super(ProductTemplate, rec).write(rec_vals) and result
            return result
        return super().write(vals)

    def action_regenerate_class_code(self):
        """Action > Regenerate Class Code: give the selected classes a code built
        from the current Language code, Level and batch no."""
        for rec in self.filtered('is_class').sorted('id'):
            if rec.class_language_id and rec.class_level_id:
                prefix = self._class_code_prefix(rec.class_language_id, rec.class_level_id)
                if not (rec.class_code or '').startswith(prefix):
                    rec.class_code = self._generate_class_code(
                        rec.class_language_id, rec.class_level_id)
                rec.name = self._class_description(
                    rec.class_language_id, rec.class_level_id, rec.class_code)
        return True

    def action_view_students(self):
        """Student Data button: list the class's students. Create opens the
        normal Student form and the new student joins this class."""
        self.ensure_one()
        students = self.env['language.enrollment'].search([
            ('class_id', '=', self.id),
            ('state', '!=', 'cancelled'),
        ]).mapped('student_id')
        return {
            'type': 'ir.actions.act_window',
            'name': 'Student Data',
            'res_model': 'res.partner',
            'view_mode': 'tree,form',
            'views': [
                (self.env.ref('Language_School_Management.view_language_student_tree').id, 'tree'),
                (self.env.ref('Language_School_Management.view_language_partner_form').id, 'form'),
            ],
            'domain': [('id', 'in', students.ids)],
            'context': {'enroll_class_id': self.id, 'default_is_student': True},
        }