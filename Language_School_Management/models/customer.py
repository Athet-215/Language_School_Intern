from odoo import api, fields, models


class LanguageCustomer(models.Model):
    _name = 'language.customer'
    _description = 'Customer'
    _order = 'customer_code desc'

    customer_code = fields.Char(string='Customer ID', default='New', copy=False, readonly=True)
    name = fields.Char(string='Customer Name', required=True)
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

    student_ids = fields.One2many('language.student', 'customer_id', string='Students')
    student_count = fields.Integer(compute='_compute_student_count')
    student_names = fields.Char(string='Students', compute='_compute_student_names')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('customer_code', 'New') in (False, 'New'):
                vals['customer_code'] = self.env['ir.sequence'].next_by_code('language.customer') or 'New'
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

    @api.depends('student_ids')
    def _compute_student_count(self):
        for rec in self:
            rec.student_count = len(rec.student_ids)

    @api.depends('student_ids.name', 'student_ids.student_code')
    def _compute_student_names(self):
        for rec in self:
            rec.student_names = ', '.join(
                '%s %s' % (s.student_code or '', s.name or '') for s in rec.student_ids) or False

    def action_view_students(self):
        """Students button: the students this customer brought. Create opens the
        normal Student form with this customer already selected."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Students',
            'res_model': 'language.student',
            'view_mode': 'tree,form',
            'domain': [('customer_id', '=', self.id)],
            'context': {'default_customer_id': self.id},
        }