from odoo import api, fields, models


class SchoolDivision(models.Model):
    _name = 'school.division'
    _description = 'Division'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'

    name = fields.Char(string='Division Name', required=True, tracking=True)
    name_mm = fields.Char(string='Division Name (MM)', tracking=True)


class SchoolRegion(models.Model):
    _name = 'school.region'
    _description = 'Region'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'

    name = fields.Char(string='State/Region Name', required=True, tracking=True)
    division_id = fields.Many2one('school.division', string='Division', tracking=True)
    code = fields.Char(string='Code', tracking=True)
    city_ids = fields.One2many('school.city', 'region_id', string='Cities')
    remote_id = fields.Char(string='Remote ID')


class SchoolCity(models.Model):
    _name = 'school.city'
    _description = 'City'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'

    name = fields.Char(string='City Name', required=True, tracking=True)
    code = fields.Char(string='Code', required=True, tracking=True)
    region_id = fields.Many2one(
        'school.region', string='Region', required=True, tracking=True)
    remote_id = fields.Char(string='Remote ID')
    is_branch = fields.Boolean(string='Is Branch', default=False)


class SchoolDistrict(models.Model):
    _name = 'school.district'
    _description = 'District'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'

    name = fields.Char(string='District Name', required=True, tracking=True)
    name_mm = fields.Char(string='District Name (MM)', tracking=True)
    region_id = fields.Many2one(
        'school.region', string='Region', tracking=True, ondelete='restrict')
    # Filled automatically from the region (previous behaviour), but can
    # still be edited by hand (previous behaviour of the other branch).
    division_id = fields.Many2one(
        'school.division', string='Division', tracking=True,
        compute='_compute_division_id', store=True, readonly=False,
        ondelete='restrict')
    remote_id = fields.Char(string='Remote ID')

    @api.depends('region_id.division_id')
    def _compute_division_id(self):
        for rec in self:
            if rec.region_id.division_id:
                rec.division_id = rec.region_id.division_id


class SchoolTownship(models.Model):
    _name = 'school.township'
    _description = 'Township'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'

    name = fields.Char(string='Township Name', required=True, tracking=True)
    name_mm = fields.Char(string='Township Name (MM)', tracking=True)
    code = fields.Char(string='Township Code', required=True, tracking=True)
    district_id = fields.Many2one(
        'school.district', string='District', tracking=True, ondelete='restrict')
    remote_id = fields.Char(string='Remote ID')
