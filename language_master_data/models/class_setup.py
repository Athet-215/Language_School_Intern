from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class SchoolDuration(models.Model):
    _name = 'school.duration'
    _description = 'Duration'
    _order = 'name'

    name = fields.Char(string='Duration', required=True)


class SchoolClassDayTime(models.Model):
    """Class Time: one period (From - To) of a Class Date. It belongs to its day, so there is
    no separate Class Time master any more."""
    _name = 'school.class.day.time'
    _description = 'Class Time'
    _order = 'day_id, time_from'

    day_id = fields.Many2one(
        'school.class.day', string='Class Date', required=True, ondelete='cascade', index=True)
    name = fields.Char(string='Class Time', compute='_compute_name', store=True)
    time_from = fields.Float(string='From', required=True)
    time_to = fields.Float(string='To', required=True)

    @staticmethod
    def _float_to_time(value):
        hours = int(value)
        minutes = int(round((value - hours) * 60))
        if minutes == 60:
            hours += 1
            minutes = 0
        suffix = 'AM' if hours % 24 < 12 else 'PM'
        return '%d:%02d %s' % (hours % 12 or 12, minutes, suffix)

    @api.depends('time_from', 'time_to')
    def _compute_name(self):
        for rec in self:
            rec.name = '%s - %s' % (
                self._float_to_time(rec.time_from),
                self._float_to_time(rec.time_to),
            )

    @api.constrains('time_from', 'time_to')
    def _check_time_range(self):
        for rec in self:
            if rec.time_to <= rec.time_from:
                raise ValidationError(_('"To" time must be later than "From" time.'))


class SchoolClassDay(models.Model):
    """Class Date: the days of the week a class can be taught (Sunday - Saturday)."""
    _name = 'school.class.day'
    _description = 'Class Date'
    _order = 'sequence, id'

    name = fields.Selection([
        ('Sunday', 'Sunday'), ('Monday', 'Monday'), ('Tuesday', 'Tuesday'),
        ('Wednesday', 'Wednesday'), ('Thursday', 'Thursday'), ('Friday', 'Friday'),
        ('Saturday', 'Saturday'),
    ], string='Class Date', required=True)
    sequence = fields.Integer(string='Sequence', default=10)
    # same numbers as python date.weekday(): Monday = 0 ... Sunday = 6 (filled from the name)
    weekday = fields.Selection([
        ('0', 'Monday'), ('1', 'Tuesday'), ('2', 'Wednesday'), ('3', 'Thursday'),
        ('4', 'Friday'), ('5', 'Saturday'), ('6', 'Sunday'),
    ], string='Day of Week', compute='_compute_weekday', store=True)
    time_ids = fields.One2many(
        'school.class.day.time', 'day_id', string='Class Time',
        help='The class times (periods, max 4) taught on this day.')
    class_time = fields.Char(string='Class Time', compute='_compute_class_time')

    _sql_constraints = [
        ('name_unique', 'unique(name)', 'This day already exists.'),
    ]

    @api.depends('name')
    def _compute_weekday(self):
        days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        for rec in self:
            rec.weekday = str(days.index(rec.name)) if rec.name in days else False

    @api.depends('time_ids', 'time_ids.name')
    def _compute_class_time(self):
        for rec in self:
            rec.class_time = ' | '.join(rec.time_ids.sorted('time_from').mapped('name')) or False

    @api.constrains('time_ids')
    def _check_time_ids(self):
        for rec in self:
            times = rec.time_ids.sorted('time_from')
            if len(times) > 4:
                raise ValidationError(_('A class date can have at most 4 class times.'))
            for prev, cur in zip(times, times[1:]):
                if cur.time_from < prev.time_to:
                    raise ValidationError(_('Class times overlap: %s and %s.') % (prev.name, cur.name))