# from odoo import models, fields, api


# class SchoolClass(models.Model):
#     _name = 'school.class'
#     _description = 'Class'

#     name = fields.Char('Class Code', required=True)
#     description = fields.Text('Class Description')
#     duration = fields.Char('Class Duration')
#     teacher_name = fields.Char('Teacher Name')


# class StudentInvoice(models.Model):
#     _name = 'student.invoice'
#     _description = 'Student Invoice'

#     name = fields.Char('Invoice Number', required=True)

#     # ကော်လံ ၁
#     student_code = fields.Char('Student ID')
#     student_name = fields.Char('Student Name')
#     email = fields.Char('Email')
#     phone = fields.Char('Phone')
#     nrc = fields.Char('NRC')
#     currency_id = fields.Many2one(
#         'res.currency', string='Currency',
#         default=lambda self: self.env.company.currency_id)

#     # ကော်လံ ၂
#     father_name = fields.Char('Father Name')
#     parent_phone = fields.Char("Parents' Phone Number")
#     parent_email = fields.Char("Parents' Emails")

#     # ကော်လံ ၃
#     class_id = fields.Many2one('school.class', string='Class')
#     class_code = fields.Char(related='class_id.name', string='Class Code')
#     class_description = fields.Text(related='class_id.description', string='Class Description')
#     class_duration = fields.Char(related='class_id.duration', string='Class Duration')
#     teacher_name = fields.Char(related='class_id.teacher_name', string='Teacher Name')

#     # Smart button အတွက်
#     invoice_ids = fields.Many2many('account.move', string='Invoices')
#     invoice_count = fields.Integer(compute='_compute_invoice_count')

#     @api.depends('invoice_ids')
#     def _compute_invoice_count(self):
#         for rec in self:
#             rec.invoice_count = len(rec.invoice_ids)

#     def action_view_invoices(self):
#         self.ensure_one()
#         return {
#             'type': 'ir.actions.act_window',
#             'name': 'Invoices',
#             'res_model': 'account.move',
#             'view_mode': 'tree,form',
#             'domain': [('id', 'in', self.invoice_ids.ids)],
#         }

#     def action_view_class(self):
#         self.ensure_one()
#         return {
#             'type': 'ir.actions.act_window',
#             'name': 'Joined Class',
#             'res_model': 'school.class',
#             'view_mode': 'form',
#             'res_id': self.class_id.id,
#         }