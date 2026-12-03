from odoo import api, fields, models


class LanguageTeacher(models.Model):
    _name = 'language.teacher'
    _description = 'Teacher'
    _order = 'name'

    teacher_code = fields.Char(string='Teacher ID', default='New', copy=False, readonly=True)
    name = fields.Char(string='Teacher Name', required=True)
    phone = fields.Char(string='Phone Number')
    email = fields.Char(string='Email')
    active = fields.Boolean(default=True)
    language_ids = fields.Many2many('school.language', string='Languages')
    city_ids = fields.Many2many('school.city', string='Branches (City)')
    user_id = fields.Many2one('res.users', string='Related User')
    employee_id = fields.Many2one(
        'hr.employee', string='Employee', readonly=True, copy=False, ondelete='restrict')
    class_ids = fields.One2many('product.template', 'class_teacher_id', string='Classes')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('teacher_code', 'New') in (False, 'New'):
                vals['teacher_code'] = self.env['ir.sequence'].next_by_code('language.teacher') or 'New'
        records = super().create(vals_list)
        records._create_employee()
        return records

    def write(self, vals):
        res = super().write(vals)
        sync = {}
        if 'name' in vals:
            sync['name'] = vals['name']
        if 'email' in vals:
            sync['work_email'] = vals['email']
        if 'phone' in vals:
            sync['mobile_phone'] = vals['phone']
        if 'user_id' in vals:
            sync['user_id'] = vals['user_id']
        if 'active' in vals:
            sync['active'] = vals['active']
        if sync:
            self.mapped('employee_id').sudo().write(sync)
        return res

    def unlink(self):
        employees = self.mapped('employee_id')
        res = super().unlink()
        employees.sudo().write({'active': False})
        return res

    def _prepare_employee_vals(self):
        self.ensure_one()
        return {
            'name': self.name,
            'employee_type': 'teacher',
            'work_email': self.email,
            'mobile_phone': self.phone,
            'user_id': self.user_id.id or False,
        }

    def _create_employee(self):
        for rec in self.filtered(lambda r: not r.employee_id):
            rec.employee_id = self.env['hr.employee'].sudo().create(rec._prepare_employee_vals())

    @api.model
    def _backfill_employees(self):
        """Create an Employee for every teacher that does not have one yet."""
        self.search([('employee_id', '=', False)])._create_employee()