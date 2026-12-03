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

    enrollment_ids = fields.One2many('language.enrollment', 'student_id', string='Enrollments')
    enrollment_count = fields.Integer(compute='_compute_enrollment_count')
    active_class_ids = fields.Many2many(
        'product.template', string='Active Classes', compute='_compute_active_class_ids')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('student_code', 'New') in (False, 'New'):
                vals['student_code'] = self.env['ir.sequence'].next_by_code('language.student') or 'New'
        return super().create(vals_list)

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
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Joined Class',
            'res_model': 'language.enrollment',
            'view_mode': 'tree,form',
            'domain': [('student_id', '=', self.id)],
            'context': {'default_student_id': self.id},
        }