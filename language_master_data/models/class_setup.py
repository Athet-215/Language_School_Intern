from odoo import api, fields, models


class SchoolDuration(models.Model):
    _name = 'school.duration'
    _description = 'Duration'
    _order = 'name'

    name = fields.Char(string='Duration', required=True)


class SchoolClassTime(models.Model):
    _name = 'school.class.time'
    _description = 'Class Time'
    _order = 'time_from'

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


class SchoolTextbook(models.Model):
    _name = 'school.textbook'
    _description = 'Textbook'
    _order = 'name'

    name = fields.Char(string='Name', required=True)
    language_id = fields.Many2one('school.language', string='Language', required=True)
    level_id = fields.Many2one('school.level', string='Level')
    price = fields.Float(string='Price')


class SchoolUniform(models.Model):
    _name = 'school.uniform'
    _description = 'Uniform'
    _rec_name = 'size'
    _order = 'size'

    size = fields.Char(string='Size', required=True)
    price = fields.Float(string='Price')