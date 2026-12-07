from odoo import api, fields, models


class LanguageTeacher(models.Model):
    _name = 'language.teacher'
    _description = 'Teacher'
    _order = 'name'

    teacher_code = fields.Char(string='Teacher ID', default='New', copy=False, readonly=True)
    name = fields.Char(string='Teacher Name', required=True)
    phone = fields.Char(string='Phone Number')
    email = fields.Char(string='Email')
    employment_type = fields.Selection(
        [('full_time', 'Full Time'), ('part_time', 'Part Time')],
        string='Employment Type', default='full_time', required=True)
    active = fields.Boolean(default=True)
    language_ids = fields.Many2many('school.language', string='Languages')
    level_ids = fields.Many2many('school.level', string='Levels')
    city_ids = fields.Many2many(
        'school.city', string='Branches (City)', domain=[('is_branch', '=', True)])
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
        if 'active' in vals:
            sync['active'] = vals['active']
        if sync:
            self.mapped('employee_id').sudo().write(sync)
        if 'language_ids' in vals:
            # Job Title of a teacher = the language(s) he/she teaches
            for rec in self.filtered('employee_id'):
                rec.employee_id.sudo().job_title = ', '.join(rec.language_ids.mapped('name')) or False
        return res

    @api.onchange('language_ids')
    def _onchange_language_ids(self):
        self.level_ids = self.level_ids.filtered(lambda l: l.language_id in self.language_ids)

    def unlink(self):
        employees = self.mapped('employee_id')
        res = super().unlink()
        employees.sudo().write({'active': False})
        return res

    def _prepare_employee_vals(self):
        self.ensure_one()
        return {
            'name': self.name,
            'is_school_employee': True,
            'school_type': 'teacher',
            'employee_code': self.teacher_code,
            'job_title': ', '.join(self.language_ids.mapped('name')) or False,
            'work_email': self.email,
            'mobile_phone': self.phone,
        }

    def _create_employee(self):
        for rec in self.filtered(lambda r: not r.employee_id):
            rec.employee_id = self.env['hr.employee'].sudo().create(rec._prepare_employee_vals())

    @api.model
    def _backfill_employees(self):
        """Create an Employee for every teacher that does not have one yet."""
        self.search([('employee_id', '=', False)])._create_employee()