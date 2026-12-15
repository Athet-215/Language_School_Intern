from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class SchoolQuiz(models.Model):
    _name = 'school.quiz'
    _description = 'Quiz'
    _inherit = ['mail.thread']
    _order = 'id desc'
    _rec_name = 'name'

    quiz_id = fields.Char(string='Quiz ID', readonly=True, copy=False,
                          default=lambda self: _('New'))
    name = fields.Char(string='Name', required=True, tracking=True)
    class_id = fields.Many2one(
        'product.template', string='Class', required=True, ondelete='cascade',
        domain=[('is_class', '=', True)], tracking=True)
    allow_teacher_ids = fields.Many2many(
        'res.partner', 'school_quiz_teacher_rel', 'quiz_id', 'partner_id',
        string='Allow Teacher', domain=[('is_teacher', '=', True)])
    employee_ids = fields.Many2many(
        'hr.employee', 'school_quiz_employee_rel', 'quiz_id', 'employee_id',
        string='Employee')
    # Class နဲ့ တူတဲ့ master data (language_master_data)
    language_id = fields.Many2one('school.language', string='Language',
                                  required=True, tracking=True)
    level_id = fields.Many2one('school.level', string='Level',
                               required=True, tracking=True)

    question_ids = fields.One2many('school.quiz.question', 'quiz_id', string='Questions')
    question_count = fields.Integer(compute='_compute_question_count')

    # Quiz <-> Student ချိတ် (DB ထဲသိမ်း) - Class ထဲက student တွေ အလိုလိုဝင်
    student_ids = fields.Many2many(
        'res.partner', 'school_quiz_student_rel', 'quiz_id', 'partner_id',
        string='Students')
    student_count = fields.Integer(compute='_compute_student_count')

    _sql_constraints = [
        ('quiz_id_uniq', 'unique(quiz_id)', 'Quiz ID must be unique!'),
    ]

    @api.depends('question_ids')
    def _compute_question_count(self):
        for rec in self:
            rec.question_count = len(rec.question_ids)

    @api.depends('student_ids')
    def _compute_student_count(self):
        for rec in self:
            rec.student_count = len(rec.student_ids)

    @api.model
    def _get_class_students(self, class_tmpl):
        """Class ထဲက student အားလုံး: enroll လုပ်ထားသူ + Sale Order နဲ့ ဝယ်ထားသူ"""
        students = self.env['res.partner']
        if not class_tmpl:
            return students
        students |= self.env['language.enrollment'].sudo().search([
            ('class_id', '=', class_tmpl.id),
            ('state', '!=', 'cancelled'),
        ]).mapped('student_id')
        # Sale Order ရဲ့ Customer မဟုတ်ဘဲ Student Name (student_id) ကို ယူ
        students |= self.env['sale.order.line'].sudo().search([
            ('product_id.product_tmpl_id', '=', class_tmpl.id),
            ('order_id.state', 'in', ('sale', 'done')),
            ('order_id.student_id', '!=', False),
        ]).mapped('order_id.student_id')
        return students

    def _sync_class_students(self):
        """Class ထဲက student တွေကို Quiz ထဲ ထည့် (ရှိပြီးသားကို မဖျက်)"""
        for rec in self:
            students = self._get_class_students(rec.class_id)
            if students - rec.student_ids:
                rec.student_ids = [(4, sid) for sid in students.ids]

    def action_sync_students(self):
        self._sync_class_students()
        return True

    # Class ရွေးရင် Language / Level / Teacher / Student Service အလိုလိုဖြည့်
    @api.onchange('class_id')
    def _onchange_class_id(self):
        cls = self.class_id
        if cls:
            self.language_id = cls.class_language_id
            self.level_id = cls.class_level_id
            if cls.class_teacher_id:
                self.allow_teacher_ids = [(6, 0, cls.class_teacher_id.ids)]
            if cls.class_student_service_id:
                self.employee_ids = [(6, 0, cls.class_student_service_id.ids)]
            self.student_ids = [(6, 0, self._get_class_students(cls).ids)]

    @api.onchange('language_id')
    def _onchange_language_id(self):
        if self.level_id and self.level_id.language_id != self.language_id:
            self.level_id = False

    # JPN-N5-0001 (Language code - Level - no.), Language+Level တစ်တွဲချင်း counter သီးသန့်
    @api.model
    def _get_quiz_sequence(self, language, level):
        prefix = '%s-%s-' % ((language.code or language.name or 'XX').upper(), level.name)
        code = 'school.quiz.%s.%s' % (language.id, level.id)
        Sequence = self.env['ir.sequence'].sudo()
        seq = Sequence.search([('code', '=', code)], limit=1)
        if not seq:
            seq = Sequence.create({
                'name': 'Quiz %s' % prefix.rstrip('-'),
                'code': code,
                'prefix': prefix,
                'padding': 4,
                'number_increment': 1,
                'company_id': False,
            })
        return seq

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('quiz_id', _('New')) == _('New') \
                    and vals.get('language_id') and vals.get('level_id'):
                language = self.env['school.language'].browse(vals['language_id'])
                level = self.env['school.level'].browse(vals['level_id'])
                vals['quiz_id'] = self._get_quiz_sequence(language, level).next_by_id()
        records = super().create(vals_list)
        records._sync_class_students()
        return records

    def write(self, vals):
        res = super().write(vals)
        if 'class_id' in vals:
            self._sync_class_students()
        return res

    def name_get(self):
        return [(r.id, '[%s] %s' % (r.quiz_id, r.name)) for r in self]

    # "Create a Quiz" button -> question type ရွေးတဲ့ popup
    def action_create_question(self):
        self.ensure_one()
        return {
            'name': _('Create a Quiz'),
            'type': 'ir.actions.act_window',
            'res_model': 'school.quiz.question',
            'view_mode': 'form',
            'view_id': self.env.ref('Language_School_Management.view_school_quiz_question_form').id,
            'target': 'new',
            'context': {'default_quiz_id': self.id},
        }

    def action_view_questions(self):
        self.ensure_one()
        return {
            'name': _('Questions'),
            'type': 'ir.actions.act_window',
            'res_model': 'school.quiz.question',
            'view_mode': 'tree,form',
            'domain': [('quiz_id', '=', self.id)],
            'context': {'default_quiz_id': self.id},
        }

    def action_view_quiz_students(self):
        self.ensure_one()
        return {
            'name': _('Students'),
            'type': 'ir.actions.act_window',
            'res_model': 'res.partner',
            'view_mode': 'tree,form',
            'views': [
                (self.env.ref('Language_School_Management.view_language_student_tree').id, 'tree'),
                (self.env.ref('Language_School_Management.view_language_student_form').id, 'form'),
            ],
            'domain': [('id', 'in', self.student_ids.ids)],
            'context': {'create': False},
        }

    # Student form ကနေ Quiz list ဖွင့်
    @api.model
    def _action_quiz_list(self, quizzes, name):
        return {
            'name': name,
            'type': 'ir.actions.act_window',
            'res_model': 'school.quiz',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', quizzes.ids)],
            'context': {'create': False},
        }


class SchoolQuizQuestion(models.Model):
    _name = 'school.quiz.question'
    _description = 'Quiz Question'
    _order = 'sequence, id'

    sequence = fields.Integer(default=10)
    quiz_id = fields.Many2one('school.quiz', string='Quiz', required=True, ondelete='cascade')
    name = fields.Text(string='Question', required=True)
    question_type = fields.Selection([
        ('radio', 'Radio'),
        ('checkbox', 'Checkbox'),
        ('text', 'Text'),
        ('attachment', 'Attachment'),
    ], string='Question Type', required=True, default='radio')
    option_ids = fields.One2many('school.quiz.question.option', 'question_id', string='Options')
    answer_text = fields.Text(string='Expected Answer')
    allowed_file_types = fields.Char(string='Allowed File Types',
                                     help='e.g. pdf, jpg, png, docx')
    mark = fields.Float(string='Mark', default=1.0)

    @api.constrains('question_type', 'option_ids')
    def _check_options(self):
        for q in self:
            if q.question_type in ('radio', 'checkbox'):
                if len(q.option_ids) < 2:
                    raise ValidationError(_('Radio / Checkbox question needs at least 2 options.'))
                correct = len(q.option_ids.filtered('is_correct'))
                if q.question_type == 'radio' and correct != 1:
                    raise ValidationError(_('Radio question must have exactly 1 correct option.'))
                if q.question_type == 'checkbox' and correct < 1:
                    raise ValidationError(_('Checkbox question needs at least 1 correct option.'))

    @api.onchange('question_type')
    def _onchange_question_type(self):
        if self.question_type not in ('radio', 'checkbox'):
            self.option_ids = [(5, 0, 0)]


class SchoolQuizQuestionOption(models.Model):
    _name = 'school.quiz.question.option'
    _description = 'Quiz Question Option'
    _order = 'sequence, id'

    sequence = fields.Integer(default=10)
    question_id = fields.Many2one('school.quiz.question', required=True, ondelete='cascade')
    name = fields.Char(string='Option', required=True)
    is_correct = fields.Boolean(string='Correct')


class ProductTemplateQuiz(models.Model):
    # Class = product.template (is_class)
    _inherit = 'product.template'

    quiz_ids = fields.One2many('school.quiz', 'class_id', string='Quizzes')
    quiz_count = fields.Integer(compute='_compute_quiz_count')

    def _compute_quiz_count(self):
        for rec in self:
            rec.quiz_count = len(rec.quiz_ids)

    def action_view_quizzes(self):
        self.ensure_one()
        return {
            'name': _('Quizzes'),
            'type': 'ir.actions.act_window',
            'res_model': 'school.quiz',
            'view_mode': 'tree,form',
            'domain': [('class_id', '=', self.id)],
            'context': {
                'default_class_id': self.id,
                'default_language_id': self.class_language_id.id,
                'default_level_id': self.class_level_id.id,
                'default_allow_teacher_ids': self.class_teacher_id.ids,
                'default_employee_ids': self.class_student_service_id.ids,
            },
        }


class ResPartnerQuiz(models.Model):
    _inherit = 'res.partner'

    quiz_ids = fields.Many2many(
        'school.quiz', 'school_quiz_student_rel', 'partner_id', 'quiz_id',
        string='Quizzes')
    quiz_count = fields.Integer(compute='_compute_quiz_count')

    def _compute_quiz_count(self):
        for rec in self:
            rec.quiz_count = len(rec.quiz_ids)

    def action_view_student_quizzes(self):
        self.ensure_one()
        return self.env['school.quiz']._action_quiz_list(self.quiz_ids, _('Quizzes'))


class LanguageEnrollmentQuiz(models.Model):
    _inherit = 'language.enrollment'

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        # sudo: staff without Quiz access (Student Service) must still be able to enroll a student
        records.sudo().mapped('class_id.quiz_ids')._sync_class_students()
        return records


class SaleOrderQuiz(models.Model):
    
    _inherit = 'sale.order'

    def _school_enroll_class_students(self):
        Enrollment = self.env['language.enrollment'].sudo()
        for order in self:
            student = order.student_id
            if not student:
                continue
            classes = order.order_line.mapped('product_id.product_tmpl_id').filtered('is_class')
            for cls in classes:
                exists = Enrollment.search_count([
                    ('student_id', '=', student.id),
                    ('class_id', '=', cls.id),
                    ('state', '!=', 'cancelled'),
                ])
                if not exists:
                    Enrollment.create({'student_id': student.id, 'class_id': cls.id})
            self.env['school.quiz'].sudo().search(
                [('class_id', 'in', classes.ids)])._sync_class_students()

    def action_confirm(self):
        res = super().action_confirm()
        self._school_enroll_class_students()
        return res

    @api.model
    def _school_backfill_class_enrollments(self):
        orders = self.sudo().search([
            ('state', 'in', ('sale', 'done')),
            ('student_id', '!=', False),
            ('order_line.product_id.product_tmpl_id.is_class', '=', True),
        ])
        orders._school_enroll_class_students()