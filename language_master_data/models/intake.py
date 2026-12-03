from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class SchoolIntake(models.Model):
    _name = 'school.intake'
    _description = 'Intake'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'start_date desc, name'

    name = fields.Char(string='Intake Name', required=True, tracking=True)
    year = fields.Char(string='Year', required=True, tracking=True)
    start_date = fields.Date(string='Start Date', required=True, tracking=True)
    end_date = fields.Date(string='End Date', required=True, tracking=True)

    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for rec in self:
            if rec.start_date and rec.end_date and rec.end_date < rec.start_date:
                raise ValidationError(_('End Date cannot be earlier than Start Date.'))