from odoo import api, fields, models


class LanguageStudent(models.Model):
    _name = 'language.student'
    _description = 'Student'
    _order = 'student_code desc'

    student_code = fields.Char(string='Student ID', default='New', copy=False, readonly=True)
    name = fields.Char(string='Student Name', required=True)
    dob = fields.Date(string='DOB')
    email = fields.Char(string='Email')
    phone = fields.Char(string='Phone Number')

    nrc_code_id = fields.Many2one('school.nrc.code', string='NRC No')
    nrc_township_code_id = fields.Many2one('school.nrc.township.code', string='NRC Township')
    nrc_type_id = fields.Many2one('school.nrc.type', string='NRC Type')
    nrc_number = fields.Char(string='NRC Number')
    nrc = fields.Char(string='NRC', compute='_compute_nrc', store=True)

    father_name = fields.Char(string='Father Name')
    parent_phone = fields.Char(string="Parents' Phone Number")
    parent_email = fields.Char(string="Parents' Emails")

    customer_id = fields.Many2one('language.customer', string='Related User', index=True)
    customer_email = fields.Char(string='Customer Email', related='customer_id.email')

    employee_id = fields.Many2one(
        'hr.employee', string='Employee', readonly=True, copy=False, ondelete='restrict')
    enrollment_ids = fields.One2many('language.enrollment', 'student_id', string='Enrollments')
    enrollment_count = fields.Integer(compute='_compute_enrollment_count')
    active_class_ids = fields.Many2many(
        'product.template', string='Active Classes', compute='_compute_active_class_ids')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('student_code', 'New') in (False, 'New'):
                vals['student_code'] = self.env['ir.sequence'].next_by_code('language.student') or 'New'
        records = super().create(vals_list)
        records._create_employee()
        class_id = self.env.context.get('enroll_class_id')
        if class_id:
            enrollment = self.env['language.enrollment']
            for rec in records:
                enrollment.create({'student_id': rec.id, 'class_id': class_id})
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
            'is_school_employee': True,
            'school_type': 'student',
            'employee_code': self.student_code,
            'work_email': self.email,
            'mobile_phone': self.phone,
        }

    def _create_employee(self):
        for rec in self.filtered(lambda r: not r.employee_id):
            rec.employee_id = self.env['hr.employee'].sudo().create(rec._prepare_employee_vals())

    @api.model
    def _backfill_employees(self):
        """Create an Employee for every student that does not have one yet."""
        self.search([('employee_id', '=', False)])._create_employee()

    @api.depends('nrc_code_id', 'nrc_township_code_id', 'nrc_type_id', 'nrc_number')
    def _compute_nrc(self):
        for rec in self:
            if rec.nrc_code_id and rec.nrc_township_code_id and rec.nrc_type_id and rec.nrc_number:
                rec.nrc = '%s/%s%s%s' % (
                    rec.nrc_code_id.name,
                    rec.nrc_township_code_id.name,
                    rec.nrc_type_id.name,
                    rec.nrc_number,
                )
            else:
                rec.nrc = False

    @api.onchange('nrc_code_id')
    def _onchange_nrc_code_id(self):
        if self.nrc_township_code_id and self.nrc_township_code_id.nrc_code_id != self.nrc_code_id:
            self.nrc_township_code_id = False

    @api.depends('enrollment_ids')
    def _compute_enrollment_count(self):
        for rec in self:
            rec.enrollment_count = len(rec.enrollment_ids)

    @api.depends('enrollment_ids.state', 'enrollment_ids.class_id')
    def _compute_active_class_ids(self):
        for rec in self:
            rec.active_class_ids = rec.enrollment_ids.filtered(
                lambda e: e.state == 'enrolled').mapped('class_id')

    def action_view_enrollments(self):
        """Joined Class button: list the student's classes. Create opens the
        normal Class form and the new class is joined by this student."""
        self.ensure_one()
        class_categ = self.env['product.template']._get_class_category()
        tree_view = self.env['ir.model.data'].sudo().search(
            [('name', '=', 'view_language_class_tree'), ('model', '=', 'ir.ui.view')], limit=1)
        classes = self.enrollment_ids.filtered(lambda e: e.state != 'cancelled').mapped('class_id')
        return {
            'type': 'ir.actions.act_window',
            'name': 'Joined Class',
            'res_model': 'product.template',
            'view_mode': 'tree,form',
            'views': [
                (tree_view.res_id, 'tree'),
                (self.env.ref('product.product_template_only_form_view').id, 'form'),
            ],
            'domain': [('id', 'in', classes.ids)],
            'context': {
                'default_categ_id': class_categ.id,
                'default_type': 'service',
                'default_detailed_type': 'service',
                'default_list_price': 0,
                'enroll_student_id': self.id,
            },
        }