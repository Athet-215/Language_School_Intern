from odoo import fields, models


class SchoolLanguage(models.Model):
    _name = 'school.language'
    _description = 'Language'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'

    name = fields.Char(string='Name', required=True, tracking=True)
    code = fields.Char(string='Code', required=True, tracking=True)


class SchoolLevel(models.Model):
    _name = 'school.level'
    _description = 'Level'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'language_id, name'

    language_id = fields.Many2one(
        'school.language', string='Language', required=True, tracking=True)
    name = fields.Char(string='Level Code', required=True, tracking=True)
    book_sequence_id = fields.Many2one(
        'ir.sequence', string='Book Sequence', copy=False, readonly=True)
    class_sequence_id = fields.Many2one(
        'ir.sequence', string='Class Sequence', copy=False, readonly=True)

    def _get_book_sequence(self):
        self.ensure_one()
        if not self.book_sequence_id:
            lang_code = (self.language_id.code or self.language_id.name or 'XX').upper()
            self.book_sequence_id = self.env['ir.sequence'].sudo().create({
                'name': 'Book ID - %s - %s' % (self.language_id.name, self.name),
                'prefix': '%s-%s-' % (lang_code, self.name),
                'padding': 4,
                'number_next': 1,
                'number_increment': 1,
            })
        return self.book_sequence_id

    def _get_class_sequence(self):
        """Batch counter of this level: LANGUAGE-LEVEL-0001, -0002, ..."""
        self.ensure_one()
        if not self.class_sequence_id:
            lang_code = (self.language_id.code or self.language_id.name or 'XX').upper()
            self.class_sequence_id = self.env['ir.sequence'].sudo().create({
                'name': 'Class Code - %s - %s' % (self.language_id.name, self.name),
                'prefix': '%s-%s-' % (lang_code, self.name),
                'padding': 4,
                'number_next': 1,
                'number_increment': 1,
            })
        return self.class_sequence_id