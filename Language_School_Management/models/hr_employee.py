from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

# Employee ID is taken from one sequence per Type
SEQUENCE_BY_TYPE = {
    'student': 'language.student',   # STU00001
    'teacher': 'language.teacher',   # TCH00001
    'staff': 'hr.employee.staff',    # STF00001
}


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    # Only employees created from Language School have this flag.
    # Employees that already exist in the database (base) are never touched.
    is_school_employee = fields.Boolean(string='Language School Employee', copy=False)

    # NOTE: Odoo already has a field called employee_type (HR Settings > Employee Type).
    # It must not be redefined, so Language School uses its own field: school_type.
    school_type = fields.Selection(
        [('student', 'Student'), ('teacher', 'Teacher'), ('staff', 'Staff')],
        string='Type', tracking=True)
    employee_code = fields.Char(
        string='Employee ID', readonly=True, copy=False, tracking=True)
    burmese_name = fields.Char(string='Burmese Name')
    join_date = fields.Date(string='Join Date')
    probation_period = fields.Integer(string='Probation Period')
    confirmation_date = fields.Date(
        string='Confirmation Date', compute='_compute_confirmation_date',
        store=True, readonly=False)
    confirmation_done = fields.Boolean(
        string='Confirmation Done?', compute='_compute_confirmation_done', readonly=True,
        help='Ticked automatically once the Confirmation Date is filled and has arrived.')
    service = fields.Char(string='Service', compute='_compute_service')
    disc_type = fields.Selection(
        [('d', 'D'), ('i', 'I'), ('s', 'S'), ('c', 'C')], string='DISC Type')
    employment_type = fields.Selection(
        [('regular', 'Regular'), ('part_time', 'Part Time'),
         ('contract', 'Contract'), ('intern', 'Intern')],
        string='Employment Type')
    position_level = fields.Selection(
        [('entry', 'Entry Level'), ('experience', 'Experience Level'),
         ('supervisory', 'Supervisory Level'), ('manager', 'Manager Level')],
        string='Position Level')
    job_function = fields.Char(string='Job Function')
    branch_city_id = fields.Many2one(
        'school.city', string='Branch (City)', domain=[('is_branch', '=', True)])
    employee_raa = fields.Char(string='Employee RAA')
    section = fields.Char(string='Section')
    station = fields.Char(string='Station')
    employer_number = fields.Char(string='Employer Number')
    job_description = fields.Char(string='Job Description')
    employee_status = fields.Selection(
        [('probation', 'Probation'), ('confirmation', 'Confirmation'),
         ('permanent', 'Permanent'),
         ('contract', 'Contract'), ('resigned', 'Resigned')],
        string='Employee Status')
    report_to_id = fields.Many2one('hr.employee', string='Report To Person')
    gm_id = fields.Many2one('hr.employee', string='GM')
    is_gm = fields.Boolean(string='Is GM ?')

    @api.depends('join_date', 'probation_period')
    def _compute_confirmation_date(self):
        for rec in self:
            if rec.join_date and rec.probation_period:
                rec.confirmation_date = rec.join_date + relativedelta(months=rec.probation_period)
            else:
                rec.confirmation_date = False

    @api.depends('confirmation_date')
    def _compute_confirmation_done(self):
        today = fields.Date.context_today(self)
        for rec in self:
            rec.confirmation_done = bool(rec.confirmation_date and rec.confirmation_date <= today)

    @api.depends('join_date')
    def _compute_service(self):
        today = fields.Date.context_today(self)
        for rec in self:
            if rec.join_date and rec.join_date <= today:
                delta = relativedelta(today, rec.join_date)
                rec.service = '%d years %d months %d days' % (delta.years, delta.months, delta.days)
            else:
                rec.service = False

    @api.model
    def _next_employee_code(self, school_type):
        sequence = SEQUENCE_BY_TYPE.get(school_type or 'staff', SEQUENCE_BY_TYPE['staff'])
        return self.env['ir.sequence'].sudo().next_by_code(sequence) or 'New'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            # only Language School employees get an Employee ID.
            # Students / Teachers pass their own ID (STU... / TCH...).
            if vals.get('is_school_employee') and not vals.get('employee_code'):
                vals['employee_code'] = self._next_employee_code(vals.get('school_type'))
        return super().create(vals_list)

    def write(self, vals):
        if 'school_type' in vals and 'employee_code' not in vals:
            new_type = vals['school_type'] or 'staff'
            for rec in self:
                rec_vals = dict(vals)
                if rec.is_school_employee and new_type != (rec.school_type or 'staff'):
                    rec_vals['employee_code'] = self._next_employee_code(new_type)
                super(HrEmployee, rec).write(rec_vals)
            return True
        return super().write(vals)

    @api.model
    def _backfill_employee_codes(self):
        """Flag the employees that belong to a Student / Teacher and give an Employee ID
        to Language School employees that have none. Other employees are not touched."""
        partners = self.env['res.partner'].with_context(active_test=False).search(
            [('school_employee_id', '!=', False)])
        codes = {}
        for partner in partners:
            code = partner.teacher_code if partner.is_teacher else partner.student_code
            codes[partner.school_employee_id.id] = code
        linked = self.with_context(active_test=False).browse(list(codes))
        for emp in linked.filtered(lambda e: not e.is_school_employee):
            emp.is_school_employee = True
        school = self.with_context(active_test=False).search(
            [('is_school_employee', '=', True), ('employee_code', '=', False)])
        for emp in school.sorted('id'):
            emp.employee_code = codes.get(emp.id) or self._next_employee_code(emp.school_type)

    @api.model
    def _migrate_school_type(self):
        """One-time clean-up of the old version that wrote Student / Teacher / Staff into
        Odoo's own employee_type field. Moves the value into school_type and gives
        employee_type back its normal value ('employee'). Safe to run again."""
        cr = self.env.cr
        partners = self.env['res.partner'].with_context(active_test=False).search(
            [('school_employee_id', '!=', False)])
        teacher_ids = tuple(partners.filtered('is_teacher').mapped('school_employee_id').ids) or (0,)
        student_ids = tuple(partners.filtered(
            lambda p: p.is_student and not p.is_teacher).mapped('school_employee_id').ids) or (0,)
        # employees that belong to a student / teacher
        cr.execute("""
            UPDATE hr_employee
               SET school_type = 'student', is_school_employee = TRUE, employee_type = 'employee'
             WHERE id IN %s AND school_type IS NULL""", (student_ids,))
        cr.execute("""
            UPDATE hr_employee
               SET school_type = 'teacher', is_school_employee = TRUE, employee_type = 'employee'
             WHERE id IN %s AND school_type IS NULL""", (teacher_ids,))
        # employees created from Language School before: the old code wrote teacher / staff
        cr.execute("""
            UPDATE hr_employee
               SET school_type = employee_type, is_school_employee = TRUE, employee_type = 'employee'
             WHERE employee_type IN ('teacher', 'staff') AND school_type IS NULL""")
        # anything still holding a value Odoo does not know
        cr.execute("""
            UPDATE hr_employee SET employee_type = 'employee'
             WHERE employee_type IN ('teacher', 'staff')""")
        self.invalidate_cache()