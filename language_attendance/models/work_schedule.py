from odoo import api, fields, models

DAYS = [
    ('monday', 'Monday'),
    ('tuesday', 'Tuesday'),
    ('wednesday', 'Wednesday'),
    ('thursday', 'Thursday'),
    ('friday', 'Friday'),
    ('saturday', 'Saturday'),
    ('sunday', 'Sunday'),
]


class LanguageWorkSchedule(models.Model):
    _name = 'language.work.schedule'
    _description = 'Work Schedule'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'

    name = fields.Char(string='Shift Name', required=True, tracking=True)
    active = fields.Boolean(default=True)
    branch_city_id = fields.Many2one(
        'school.city', string='Branch (City)',
        domain=[('is_branch', '=', True)], tracking=True)
    station = fields.Char(string='Station', tracking=True)
    department_ids = fields.Many2many('hr.department', string='Department')
    early_check_in = fields.Float(string='Early Check In Time')
    latest_check_in = fields.Float(string='Latest Check In Time')
    latest_check_out = fields.Float(string='Latest Check Out Time')
    late_allow = fields.Float(string='Late')
    line_ids = fields.One2many(
        'language.work.schedule.line', 'schedule_id', string='Work Schedule Line')


class LanguageWorkScheduleLine(models.Model):
    _name = 'language.work.schedule.line'
    _description = 'Work Schedule Line'
    _order = 'schedule_id, sequence, id'

    schedule_id = fields.Many2one(
        'language.work.schedule', string='Work Schedule', required=True, ondelete='cascade')
    sequence = fields.Integer(compute='_compute_sequence', store=True)
    day = fields.Selection(DAYS, string='Days', required=True)
    regular_from = fields.Float(string='Regular From')
    regular_to = fields.Float(string='Regular To')
    lunch_from = fields.Float(string='Lunch Break From')
    lunch_to = fields.Float(string='Lunch Break To')
    additional_from = fields.Float(string='Additional Break From')
    additional_to = fields.Float(string='Additional Break To')

    _sql_constraints = [
        ('day_unique', 'unique(schedule_id, day)', 'Each day can only be added once.'),
    ]

    @api.depends('day')
    def _compute_sequence(self):
        order = {key: index for index, (key, _label) in enumerate(DAYS, start=1)}
        for rec in self:
            rec.sequence = order.get(rec.day, 99)