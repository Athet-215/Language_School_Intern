from odoo import fields, models


class SchoolNrcType(models.Model):
    _name = 'school.nrc.type'
    _description = 'NRC Type'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id'

    name = fields.Char(string='Name', required=True, tracking=True)
    name_mm = fields.Char(string='နာမည်', tracking=True)


class SchoolNrcCode(models.Model):
    _name = 'school.nrc.code'
    _description = 'NRC Code'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id'

    name = fields.Char(string='Name', required=True, tracking=True)
    name_mm = fields.Char(string='နာမည်', tracking=True)


class SchoolNrcTownshipCode(models.Model):
    _name = 'school.nrc.township.code'
    _description = 'NRC Township Code'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'

    name = fields.Char(string='Name', required=True, tracking=True)
    nrc_desc_mm = fields.Char(string='NRC Desc MM', tracking=True)
    nrc_code_id = fields.Many2one('school.nrc.code', string='NRC No', tracking=True)
    nrc_no = fields.Char(string='NRC No (Text)', tracking=True)
    form_code = fields.Char(string='Form Code', tracking=True)
