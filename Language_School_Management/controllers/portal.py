import base64
import os

from odoo import http
from odoo.http import request
from odoo.addons.portal.controllers.portal import CustomerPortal


class QuizPortal(CustomerPortal):

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if 'quiz_count' in counters:
            values['quiz_count'] = len(self._get_my_quizzes())
        return values

    def _get_my_quizzes(self):
        partner = request.env.user.partner_id
        return request.env['school.quiz'].sudo().search([
            ('student_ids', 'in', partner.ids),
            ('question_ids', '!=', False),
        ])

    def _get_my_quiz(self, quiz_id):
        quiz = request.env['school.quiz'].sudo().browse(quiz_id).exists()
        if not quiz or request.env.user.partner_id not in quiz.student_ids:
            return None
        return quiz

    def _get_my_attempt(self, quiz):
        return request.env['school.quiz.attempt'].sudo().search([
            ('quiz_id', '=', quiz.id),
            ('student_id', '=', request.env.user.partner_id.id),
        ], limit=1)

    # ---------- Quiz list ----------
    @http.route(['/my/quizzes'], type='http', auth='user', website=True)
    def portal_my_quizzes(self, **kw):
        partner = request.env.user.partner_id
        quizzes = self._get_my_quizzes()
        attempts = request.env['school.quiz.attempt'].sudo().search([
            ('quiz_id', 'in', quizzes.ids),
            ('student_id', '=', partner.id),
        ])
        values = self._prepare_portal_layout_values()
        values.update({
            'quizzes': quizzes,
            'attempt_map': {a.quiz_id.id: a for a in attempts},
            'page_name': 'quiz',
            'quiz': False,
        })
        return request.render('Language_School_Management.portal_my_quizzes', values)

    # ---------- ဖြေမယ့်စာမျက်နှာ ----------
    @http.route(['/my/quiz/<int:quiz_id>'], type='http', auth='user', website=True)
    def portal_quiz_take(self, quiz_id, **kw):
        quiz = self._get_my_quiz(quiz_id)
        if not quiz:
            return request.redirect('/my/quizzes')
        if self._get_my_attempt(quiz):
            return request.redirect('/my/quiz/%d/result' % quiz.id)
        values = self._prepare_portal_layout_values()
        values.update({'quiz': quiz, 'page_name': 'quiz', 'error': kw.get('error')})
        return request.render('Language_School_Management.portal_quiz_take', values)

    # ---------- Submit ----------
    @http.route(['/my/quiz/<int:quiz_id>/submit'], type='http', auth='user',
                methods=['POST'], website=True)
    def portal_quiz_submit(self, quiz_id, **post):
        quiz = self._get_my_quiz(quiz_id)
        if not quiz:
            return request.redirect('/my/quizzes')
        if self._get_my_attempt(quiz):
            return request.redirect('/my/quiz/%d/result' % quiz.id)

        form = request.httprequest.form
        files = request.httprequest.files

        # ဘာမှ မသိမ်းခင် file type အရင်စစ်
        for q in quiz.question_ids.filtered(lambda x: x.question_type == 'attachment'):
            f = files.get('q_%d' % q.id)
            if not f or not f.filename:
                continue
            allowed = [x.strip().lower().lstrip('.')
                       for x in (q.allowed_file_types or '').split(',') if x.strip()]
            ext = os.path.splitext(f.filename)[1].lower().lstrip('.')
            if allowed and ext not in allowed:
                return request.redirect('/my/quiz/%d?error=file_type' % quiz.id)
        Attachment = request.env['ir.attachment'].sudo()
        answers, attachments = [], Attachment

        for q in quiz.question_ids:
            key = 'q_%d' % q.id
            vals = {'question_id': q.id}
            if q.question_type in ('radio', 'checkbox'):
                ids = [int(v) for v in form.getlist(key) if v.isdigit()]
                ids = [i for i in ids if i in q.option_ids.ids]
                if q.question_type == 'radio':
                    ids = ids[:1]
                vals['option_ids'] = [(6, 0, ids)]
            elif q.question_type == 'text':
                vals['answer_text'] = (form.get(key) or '').strip()
            elif q.question_type == 'attachment':
                f = files.get(key)
                if f and f.filename:
                    att = Attachment.create({
                        'name': f.filename,
                        'datas': base64.b64encode(f.read()),
                        'res_model': 'school.quiz.attempt',
                    })
                    attachments |= att
                    vals['attachment_id'] = att.id
            answers.append((0, 0, vals))

        attempt = request.env['school.quiz.attempt'].sudo().create({
            'quiz_id': quiz.id,
            'student_id': request.env.user.partner_id.id,
            'answer_ids': answers,
        })
        if attachments:
            attachments.write({'res_id': attempt.id})
        attempt._auto_grade()
        return request.redirect('/my/quiz/%d/result' % quiz.id)

    @http.route(['/my/quiz/<int:quiz_id>/result'], type='http', auth='user', website=True)
    def portal_quiz_result(self, quiz_id, **kw):
        quiz = self._get_my_quiz(quiz_id)
        if not quiz:
            return request.redirect('/my/quizzes')
        attempt = self._get_my_attempt(quiz)
        if not attempt:
            return request.redirect('/my/quiz/%d' % quiz.id)
        values = self._prepare_portal_layout_values()
        values.update({'quiz': quiz, 'attempt': attempt, 'page_name': 'quiz'})
        return request.render('Language_School_Management.portal_quiz_result', values)