from odoo import api, fields, models, _


class SchoolQuizAttempt(models.Model):
    _name = 'school.quiz.attempt'
    _description = 'Quiz Attempt'
    _order = 'submit_date desc, id desc'
    _rec_name = 'student_id'

    quiz_id = fields.Many2one('school.quiz', string='Quiz', required=True, ondelete='cascade')
    student_id = fields.Many2one('res.partner', string='Student', required=True, ondelete='cascade')
    class_id = fields.Many2one(related='quiz_id.class_id', store=True, string='Class')
    submit_date = fields.Datetime(string='Submitted On', default=fields.Datetime.now, readonly=True)
    state = fields.Selection([
        ('submitted', 'Waiting for Teacher'),
        ('graded', 'Graded'),
    ], string='Status', default='submitted', required=True)
    answer_ids = fields.One2many('school.quiz.answer', 'attempt_id', string='Answers')
    score = fields.Float(string='Score', compute='_compute_score', store=True)
    total_mark = fields.Float(string='Total Mark', compute='_compute_score', store=True)
    percentage = fields.Float(string='Percentage (%)', compute='_compute_score', store=True)

    _sql_constraints = [
        ('quiz_student_uniq', 'unique(quiz_id, student_id)',
         'This student has already answered this quiz.'),
    ]

    @api.depends('answer_ids.mark', 'answer_ids.max_mark')
    def _compute_score(self):
        for rec in self:
            rec.score = sum(rec.answer_ids.mapped('mark'))
            rec.total_mark = sum(rec.answer_ids.mapped('max_mark'))
            rec.percentage = (rec.score / rec.total_mark * 100.0) if rec.total_mark else 0.0

    def _auto_grade(self):
        
        for rec in self:
            need_teacher = False
            for ans in rec.answer_ids:
                q = ans.question_id
                if q.question_type in ('radio', 'checkbox'):
                    correct = q.option_ids.filtered('is_correct')
                    ok = bool(ans.option_ids) and set(ans.option_ids.ids) == set(correct.ids)
                    ans.write({'is_correct': ok, 'mark': q.mark if ok else 0.0})
                elif q.question_type == 'text' and q.answer_text:
                    ok = (ans.answer_text or '').strip().lower() == q.answer_text.strip().lower()
                    ans.write({'is_correct': ok, 'mark': q.mark if ok else 0.0})
                    if not ok:
                        need_teacher = True   # စာလုံးပေါင်းကွဲလို့ မှားနိုင် - ဆရာ ပြန်စစ်
                else:
                    need_teacher = True
            rec.state = 'submitted' if need_teacher else 'graded'

    def action_mark_graded(self):
        self.write({'state': 'graded'})

    def action_reset_to_submitted(self):
        self.write({'state': 'submitted'})


class SchoolQuizAnswer(models.Model):
    _name = 'school.quiz.answer'
    _description = 'Quiz Answer'
    _order = 'sequence, id'

    attempt_id = fields.Many2one('school.quiz.attempt', required=True, ondelete='cascade')
    question_id = fields.Many2one('school.quiz.question', string='Question',
                                  required=True, ondelete='cascade')
    sequence = fields.Integer(related='question_id.sequence', store=True)
    question_type = fields.Selection(related='question_id.question_type', string='Type')
    option_ids = fields.Many2many('school.quiz.question.option', string='Selected')
    answer_text = fields.Text(string='Answer')
    attachment_id = fields.Many2one('ir.attachment', string='File')
    attachment_data = fields.Binary(related='attachment_id.datas', string='Uploaded File')
    attachment_name = fields.Char(related='attachment_id.name')
    is_correct = fields.Boolean(string='Correct')
    max_mark = fields.Float(related='question_id.mark', store=True, string='Max')
    mark = fields.Float(string='Mark')


class SchoolQuizQuestion(models.Model):
    _inherit = 'school.quiz.question'

    accept_types = fields.Char(compute='_compute_accept_types')

    @api.depends('allowed_file_types')
    def _compute_accept_types(self):
        for q in self:
            exts = [x.strip().lstrip('.') for x in (q.allowed_file_types or '').split(',') if x.strip()]
            q.accept_types = ','.join('.' + e for e in exts)


class SchoolQuiz(models.Model):
    _inherit = 'school.quiz'

    attempt_ids = fields.One2many('school.quiz.attempt', 'quiz_id', string='Results')
    attempt_count = fields.Integer(compute='_compute_attempt_count')

    def _compute_attempt_count(self):
        for rec in self:
            rec.attempt_count = len(rec.attempt_ids)

    def action_view_attempts(self):
        self.ensure_one()
        return {
            'name': _('Results'),
            'type': 'ir.actions.act_window',
            'res_model': 'school.quiz.attempt',
            'view_mode': 'tree,form',
            'domain': [('quiz_id', '=', self.id)],
            'context': {'create': False},
        }


class ResPartnerQuizResult(models.Model):
    _inherit = 'res.partner'

    quiz_result = fields.Char(string='Result', compute='_compute_quiz_result')

    @api.depends_context('quiz_result_id')
    def _compute_quiz_result(self):
        quiz_id = self.env.context.get('quiz_result_id')
        attempts = {}
        if quiz_id and isinstance(quiz_id, int):
            for att in self.env['school.quiz.attempt'].sudo().search([
                    ('quiz_id', '=', quiz_id), ('student_id', 'in', self.ids)]):
                attempts[att.student_id.id] = att
        for rec in self:
            att = attempts.get(rec.id)
            if not att:
                rec.quiz_result = 'Not answered' if quiz_id else False
            else:
                result = '%g/%g' % (att.score, att.total_mark)
                if att.state == 'submitted':
                    result += ' (Checking)'
                rec.quiz_result = result