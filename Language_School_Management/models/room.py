from odoo import api, fields, models


class LanguageRoom(models.Model):
    _name = 'language.room'
    _description = 'Room'
    _order = 'branch_city_id, room_code'

    name = fields.Char(string='Name', required=True)
    branch_city_id = fields.Many2one(
        'school.city', string='Branch', required=True,
        domain=[('is_branch', '=', True)])
    room_code = fields.Char(string='Room ID', readonly=True, copy=False)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ('name_branch_uniq', 'unique(branch_city_id, name)',
         'This room already exists in this branch.'),
    ]

    @api.model
    def _generate_room_code(self, city, taken=()):
        """BRANCH CODE - 3 digit number, e.g. YGN-001, YGN-002, MDY-001."""
        prefix = '%s' % (city.code or city.name[:3] or 'XXX').upper()
        existing = self.sudo().with_context(active_test=False).search(
            [('branch_city_id', '=', city.id)]).mapped('room_code')
        numbers = []
        for code in list(existing) + list(taken):
            if code and code.startswith(prefix) and code[len(prefix):].isdigit():
                numbers.append(int(code[len(prefix):]))
        return '%s%03d' % (prefix, (max(numbers) if numbers else 0) + 1)

    @api.model_create_multi
    def create(self, vals_list):
        taken = []
        for vals in vals_list:
            if vals.get('branch_city_id'):
                city = self.env['school.city'].browse(vals['branch_city_id'])
                vals['room_code'] = self._generate_room_code(city, taken)
                taken.append(vals['room_code'])
        return super().create(vals_list)

    def write(self, vals):
        if 'branch_city_id' in vals:
            result = True
            for rec in self:
                rec_vals = dict(vals)
                if vals['branch_city_id'] and vals['branch_city_id'] != rec.branch_city_id.id:
                    city = self.env['school.city'].browse(vals['branch_city_id'])
                    rec_vals['room_code'] = self._generate_room_code(city)
                result = super(LanguageRoom, rec).write(rec_vals) and result
            return result
        return super().write(vals)