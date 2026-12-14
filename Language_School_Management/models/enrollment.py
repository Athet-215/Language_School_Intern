from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class LanguageEnrollment(models.Model):
    _name = 'language.enrollment'
    _description = 'Enrollment (Joined Class)'
    _order = 'id desc'

    student_id = fields.Many2one(
        'res.partner', string='Student', required=True, ondelete='cascade',
        domain=[('is_student', '=', True)])
    class_id = fields.Many2one(
        'product.template', string='Class', required=True,
        domain=[('is_class', '=', True)], ondelete='restrict')
    enrolled_date = fields.Date(string='Joined Date', default=fields.Date.context_today)
    state = fields.Selection([
        ('enrolled', 'Enrolled'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ], string='Status', default='enrolled', required=True)

    student_code = fields.Char(related='student_id.student_code', string='Student ID')
    student_phone = fields.Char(related='student_id.phone', string='Phone')

    class_language_id = fields.Many2one(related='class_id.class_language_id', string='Language')
    class_level_id = fields.Many2one(related='class_id.class_level_id', string='Level')
    class_teacher_id = fields.Many2one(related='class_id.class_teacher_id', string='Teacher')

    _sql_constraints = [
        ('student_class_unique', 'unique(student_id, class_id)',
         'This student has already joined this class.'),
    ]

    def name_get(self):
        return [(rec.id, '%s - %s' % (rec.student_id.name or '', rec.class_id.name or ''))
                for rec in self]

    @api.constrains('class_id', 'state')
    def _check_class_size(self):
        for rec in self:
            size = rec.class_id.class_size
            if size and rec.state != 'cancelled':
                count = self.search_count([
                    ('class_id', '=', rec.class_id.id),
                    ('state', '!=', 'cancelled'),
                ])
                if count > size:
                    raise ValidationError(
                        _('Class "%s" is full (%s students).') % (rec.class_id.name, size))