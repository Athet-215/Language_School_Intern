from odoo import models, fields
class Language(models.Model):
    _name = 'language.school'
    _description = 'School Language'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'

    name = fields.Char(
        string='Language Name',
        required=True,
        tracking=True
    )

    code = fields.Char(
        string='Language Code',
        required=True
    )

    description = fields.Text(
        string='Description'
    )

    active = fields.Boolean(
        string='Active',
        default=True
    )