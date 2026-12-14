from odoo import _, api, fields, models
from odoo.exceptions import UserError

# flag -> (code field, ir.sequence code)
CODE_FLAGS = {
    'is_student': ('student_code', 'language.student'),    # STU00001
    'is_teacher': ('teacher_code', 'language.teacher'),    # TCH00001
    'is_customer': ('customer_code', 'language.customer'),  # CUS00001
}


class ResPartner(models.Model):
    """Student, Teacher and Customer are all res.partner records.
    A partner is a Student / Teacher / Customer when the matching toggle is on."""
    _inherit = 'res.partner'

    # ---- toggles ---------------------------------------------------------
    is_student = fields.Boolean(string='Student', copy=False, index=True)
    is_teacher = fields.Boolean(string='Teacher', copy=False, index=True)
    is_customer = fields.Boolean(string='Customer', copy=False, index=True)
    is_vendor = fields.Boolean(string='Vendor', copy=False, index=True)

    # ---- IDs -------------------------------------------------------------
    student_code = fields.Char(string='Student ID', readonly=True, copy=False)
    is_suspended = fields.Boolean(string='Suspended', copy=False, tracking=True)
    teacher_code = fields.Char(string='Teacher ID', readonly=True, copy=False)
    customer_code = fields.Char(string='Customer ID', readonly=True, copy=False)
    school_employee_id = fields.Many2one(
        'hr.employee', string='Employee', readonly=True, copy=False, ondelete='restrict')

    # ---- Student / Customer ---------------------------------------------
    dob = fields.Date(string='DOB')
    nrc_code_id = fields.Many2one('school.nrc.code', string='NRC No')
    nrc_township_code_id = fields.Many2one('school.nrc.township.code', string='NRC Township')
    nrc_type_id = fields.Many2one('school.nrc.type', string='NRC Type')
    nrc_number = fields.Char(string='NRC Number')
    nrc = fields.Char(string='NRC', compute='_compute_nrc', store=True)
    father_name = fields.Char(string='Father Name')
    parent_phone = fields.Char(string="Parents' Phone Number")
    parent_email = fields.Char(string="Parents' Emails")

    # ---- Student ---------------------------------------------------------
    student_customer_id = fields.Many2one(
        'res.partner', string='Related User', index=True,
        domain=[('is_customer', '=', True)])
    enrollment_ids = fields.One2many('language.enrollment', 'student_id', string='Enrollments')
    enrollment_count = fields.Integer(compute='_compute_enrollment_count')
    active_class_ids = fields.Many2many(
        'product.template', string='Active Classes', compute='_compute_active_class_ids')

    # ---- Teacher ---------------------------------------------------------
    teacher_employment_type = fields.Selection(
        [('full_time', 'Full Time'), ('part_time', 'Part Time')],
        string='Employment Type', default='full_time')
    teacher_language_ids = fields.Many2many('school.language', string='Languages')
    teacher_level_ids = fields.Many2many('school.level', string='Levels')
    teacher_city_ids = fields.Many2many(
        'school.city', string='Branches (City)', domain=[('is_branch', '=', True)])
    teacher_class_ids = fields.One2many('product.template', 'class_teacher_id', string='Classes')

    # ---- Customer --------------------------------------------------------
    student_ids = fields.One2many('res.partner', 'student_customer_id', string='Students')
    student_count = fields.Integer(compute='_compute_student_count')
    student_names = fields.Char(string='Students', compute='_compute_student_names')

    # ======================================================================
    # create / write / unlink
    # ======================================================================
    @api.model_create_multi
    def create(self, vals_list):
        seq = self.env['ir.sequence'].sudo()
        for vals in vals_list:
            for flag, (code_field, seq_code) in CODE_FLAGS.items():
                if vals.get(flag) and not vals.get(code_field):
                    vals[code_field] = seq.next_by_code(seq_code) or False
        for vals in vals_list:
            if vals.get('is_vendor') and not vals.get('supplier_rank'):
                vals['supplier_rank'] = 1      # so Purchase treats it as a vendor
            if vals.get('is_customer') and not vals.get('customer_rank'):
                vals['customer_rank'] = 1
        records = super().create(vals_list)
        records._create_employee()
        class_id = self.env.context.get('enroll_class_id')
        if class_id:
            enrollment = self.env['language.enrollment']
            for rec in records.filtered('is_student'):
                enrollment.create({'student_id': rec.id, 'class_id': class_id})
        return records

    def write(self, vals):
        res = super().write(vals)
        seq = self.env['ir.sequence'].sudo()
        # a toggle was switched on: give the partner its ID
        for flag, (code_field, seq_code) in CODE_FLAGS.items():
            if vals.get(flag):
                for rec in self.filtered(lambda r: not r[code_field]):
                    rec[code_field] = seq.next_by_code(seq_code) or False
        if vals.get('is_vendor'):
            self.filtered(lambda r: not r.supplier_rank).write({'supplier_rank': 1})
        if vals.get('is_customer'):
            self.filtered(lambda r: not r.customer_rank).write({'customer_rank': 1})
        if vals.get('is_student') or vals.get('is_teacher'):
            self._create_employee()
        # keep the linked Employee up to date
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
            self.mapped('school_employee_id').sudo().write(sync)
        if 'teacher_language_ids' in vals:
            # Job Title of a teacher = the language(s) he/she teaches
            for rec in self.filtered(lambda r: r.is_teacher and r.school_employee_id):
                rec.school_employee_id.sudo().job_title = (
                    ', '.join(rec.teacher_language_ids.mapped('name')) or False)
        return res

    def unlink(self):
        employees = self.mapped('school_employee_id')
        res = super().unlink()
        employees.sudo().write({'active': False})
        return res

    # ======================================================================
    # Employee sync (Students and Teachers each have an Employee record)
    # ======================================================================
    def _prepare_employee_vals(self):
        self.ensure_one()
        if self.is_teacher:
            school_type, code = 'teacher', self.teacher_code
            job_title = ', '.join(self.teacher_language_ids.mapped('name')) or False
        else:
            school_type, code, job_title = 'student', self.student_code, False
        return {
            'name': self.name,
            'is_school_employee': True,
            'school_type': school_type,
            'employee_code': code,
            'job_title': job_title,
            'work_email': self.email,
            'mobile_phone': self.phone,
        }

    def _create_employee(self):
        for rec in self.filtered(
                lambda r: (r.is_student or r.is_teacher) and not r.school_employee_id):
            rec.school_employee_id = self.env['hr.employee'].sudo().create(
                rec._prepare_employee_vals())

    @api.model
    def _backfill_employees(self):
        """Create an Employee for every Student / Teacher that does not have one yet."""
        self.with_context(active_test=False).search([
            '|', ('is_student', '=', True), ('is_teacher', '=', True),
            ('school_employee_id', '=', False)])._create_employee()

    # ======================================================================
    # NRC
    # ======================================================================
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

    @api.onchange('teacher_language_ids')
    def _onchange_teacher_language_ids(self):
        self.teacher_level_ids = self.teacher_level_ids.filtered(
            lambda l: l.language_id in self.teacher_language_ids)

    # ======================================================================
    # Computes and buttons
    # ======================================================================
    @api.depends('enrollment_ids')
    def _compute_enrollment_count(self):
        for rec in self:
            rec.enrollment_count = len(rec.enrollment_ids)

    @api.depends('enrollment_ids.state', 'enrollment_ids.class_id')
    def _compute_active_class_ids(self):
        for rec in self:
            rec.active_class_ids = rec.enrollment_ids.filtered(
                lambda e: e.state == 'enrolled').mapped('class_id')

    @api.depends('student_ids')
    def _compute_student_count(self):
        for rec in self:
            rec.student_count = len(rec.student_ids)

    @api.depends('student_ids.name', 'student_ids.student_code')
    def _compute_student_names(self):
        for rec in self:
            rec.student_names = ', '.join(
                '%s %s' % (s.student_code or '', s.name or '') for s in rec.student_ids) or False

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        """Suspend / Unsuspend are bound to res.partner (Odoo can only bind per model),
        so they are removed from the Action menu of every list except the Student list."""
        res = super().fields_view_get(
            view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        if toolbar and view_type == 'tree' and res.get('toolbar', {}).get('action'):
            student_view = self.env.ref(
                'Language_School_Management.view_language_student_tree',
                raise_if_not_found=False)
            if not student_view or res.get('view_id') != student_view.id:
                hide = set()
                for xmlid in ('action_server_student_suspend', 'action_server_student_unsuspend'):
                    act = self.env.ref(
                        'Language_School_Management.' + xmlid, raise_if_not_found=False)
                    if act:
                        hide.add(act.id)
                res['toolbar']['action'] = [
                    a for a in res['toolbar']['action'] if a.get('id') not in hide]
        return res

    def action_suspend(self):
        """Action > Suspend (Student list). The student turns red in the list. Nothing else
        is blocked: a suspended student can still join / attend other classes."""
        students = self.filtered('is_student')
        if not students:
            raise UserError(_('Please select students.'))
        students.write({'is_suspended': True})

    def action_unsuspend(self):
        self.filtered('is_student').write({'is_suspended': False})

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

    def action_view_students(self):
        """Students button (Customer form): the students this customer brought.
        Create opens the Student form with this customer already selected."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Students',
            'res_model': 'res.partner',
            'view_mode': 'tree,form',
            'views': [
                (self.env.ref('Language_School_Management.view_language_student_tree').id, 'tree'),
                (self.env.ref('Language_School_Management.view_language_student_form').id, 'form'),
            ],
            'domain': [('student_customer_id', '=', self.id)],
            'context': {'default_is_student': True, 'default_student_customer_id': self.id},
        }