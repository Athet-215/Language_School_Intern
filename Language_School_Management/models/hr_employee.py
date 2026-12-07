from odoo import api, fields, models

# Employee ID is taken from one sequence per Type
SEQUENCE_BY_TYPE = {
    'student': 'language.student',   # STU00001
    'teacher': 'language.teacher',   # TCH00001
    'staff': 'hr.employee.staff',    # STF00001
}


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    employee_type = fields.Selection(
        [('student', 'Student'), ('teacher', 'Teacher'), ('staff', 'Staff')],
        string='Type', default='staff', tracking=True)
    employee_code = fields.Char(
        string='Employee ID', readonly=True, copy=False, tracking=True)
    join_date = fields.Date(string='Join Date')
    branch_city_id = fields.Many2one(
        'school.city', string='Branch (City)', domain=[('is_branch', '=', True)])
    station = fields.Char(string='Station')

    @api.model
    def _next_employee_code(self, employee_type):
        sequence = SEQUENCE_BY_TYPE.get(employee_type or 'staff', SEQUENCE_BY_TYPE['staff'])
        return self.env['ir.sequence'].sudo().next_by_code(sequence) or 'New'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            # Students / Teachers pass their own ID (STU... / TCH...), nothing is consumed twice
            if not vals.get('employee_code'):
                vals['employee_code'] = self._next_employee_code(vals.get('employee_type'))
        return super().create(vals_list)

    def write(self, vals):
        if 'employee_type' in vals and 'employee_code' not in vals:
            new_type = vals['employee_type'] or 'staff'
            for rec in self:
                rec_vals = dict(vals)
                if new_type != (rec.employee_type or 'staff'):
                    rec_vals['employee_code'] = self._next_employee_code(new_type)
                super(HrEmployee, rec).write(rec_vals)
            return True
        return super().write(vals)

    @api.model
    def _backfill_employee_codes(self):
        """Give an Employee ID to every employee that has none yet."""
        employees = self.with_context(active_test=False).search([('employee_code', '=', False)])
        students = {
            s.employee_id.id: s.student_code
            for s in self.env['language.student'].search([('employee_id', 'in', employees.ids)])
        }
        teachers = {
            t.employee_id.id: t.teacher_code
            for t in self.env['language.teacher'].with_context(active_test=False).search(
                [('employee_id', 'in', employees.ids)])
        }
        for emp in employees.sorted('id'):
            if not emp.employee_type:
                emp.employee_type = 'staff'
            code = students.get(emp.id) or teachers.get(emp.id)
            emp.employee_code = code or self._next_employee_code(emp.employee_type)