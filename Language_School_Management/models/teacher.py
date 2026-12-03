from odoo import api, fields, models


class LanguageTeacher(models.Model):
    _name = 'language.teacher'
    _description = 'Teacher'
    _order = 'name'

    teacher_code = fields.Char(string='Teacher ID', default='New', copy=False, readonly=True)
    name = fields.Char(string='Teacher Name', required=True)
    phone = fields.Char(string='Phone Number')
    email = fields.Char(string='Email')
    active = fields.Boolean(default=True)
    language_ids = fields.Many2many('school.language', string='Languages')
    city_ids = fields.Many2many('school.city', string='Branches (City)')
    user_id = fields.Many2one('res.users', string='Related User')
    class_ids = fields.One2many('product.template', 'class_teacher_id', string='Classes')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('teacher_code', 'New') in (False, 'New'):
                vals['teacher_code'] = self.env['ir.sequence'].next_by_code('language.teacher') or 'New'
        return super().create(vals_list)