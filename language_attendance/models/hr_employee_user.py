from odoo import _, models
from odoo.exceptions import AccessError, UserError


DEFAULT_PASSWORD = '12345'


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    def action_create_user(self):
        """Action > Create User: a login for the selected employees.
        Teacher -> group Language School Teacher (sees own classes only)
        Staff   -> group Language School Student Service (sees the classes where he/she
                   is the Student Service and the attendance he/she filled)
        Student -> Portal user (no backend access), linked to the student's own contact."""
        if not self.env.user.has_group('base.group_erp_manager'):
            raise AccessError(_('Only an administrator can create users.'))
        internal = self.env.ref('base.group_user')
        group_teacher = self.env.ref('Language_School_Management.group_school_teacher')
        group_service = self.env.ref('Language_School_Management.group_school_student_service')
        group_portal = self.env.ref('base.group_portal')
        Users = self.env['res.users'].sudo().with_context(no_reset_password=True)
        created, skipped = [], []
        for emp in self:
            if emp.user_id:
                skipped.append(_('%s: already has a user') % emp.name)
                continue
            student_partner = self.env['res.partner']
            if emp.school_type == 'teacher':
                groups = internal | group_teacher
            elif emp.school_type == 'staff':
                groups = internal | group_service
            elif emp.school_type == 'student':
                groups = group_portal
                student_partner = self.env['res.partner'].sudo().with_context(
                    active_test=False).search([('school_employee_id', '=', emp.id)], limit=1)
            else:
                skipped.append(_('%s: only Student, Teacher and Staff can have a user') % emp.name)
                continue
            login = (emp.work_email or emp.employee_code or '').strip().lower()
            if not login:
                skipped.append(_('%s: needs a Work Email or Employee ID') % emp.name)
                continue
            if Users.with_context(active_test=False).search([('login', '=', login)]):
                skipped.append(_('%s: login "%s" is already used') % (emp.name, login))
                continue
            vals = {
                'login': login,
                'password': DEFAULT_PASSWORD,
                'groups_id': [(6, 0, groups.ids)],
            }
            if student_partner:
                # the user IS the student's contact: no duplicate partner is created
                vals['partner_id'] = student_partner.id
            else:
                vals.update(name=emp.name, email=emp.work_email or False)
            user = Users.create(vals)
            emp.sudo().write({'user_id': user.id})
            created.append(login)
        if not created and not skipped:
            raise UserError(_('Select at least one employee.'))
        message = ''
        if created:
            message += _('Created (password: %s):\n') % DEFAULT_PASSWORD + '\n'.join(created)
        if skipped:
            message += ('\n\n' if message else '') + _('Skipped:\n') + '\n'.join(skipped)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Create User'),
                'message': message,
                'type': 'success' if created else 'warning',
                'sticky': True,
            },
        }