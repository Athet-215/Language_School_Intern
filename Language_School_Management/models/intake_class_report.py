from odoo import fields, models, tools


class IntakeClassReport(models.Model):
    _name = 'school.intake.class.report'
    _description = 'Intake Class Report'
    _auto = False

    intake_id = fields.Many2one('school.intake', string='Intake', readonly=True)
    class_id = fields.Many2one('product.template', string='Class', readonly=True)
    type = fields.Selection([
        ('student', 'Students'),
        ('present', 'Present'),
        ('absent', 'Absent'),
    ], string='Type', readonly=True)
    nbr = fields.Integer(string='Count', readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW %s AS (
                WITH stu AS (
                    SELECT o.intake_id, t.id AS class_id,
                           COUNT(DISTINCT o.student_id) AS student_count
                      FROM sale_order_line l
                      JOIN sale_order o ON o.id = l.order_id
                      JOIN product_product p ON p.id = l.product_id
                      JOIN product_template t ON t.id = p.product_tmpl_id
                     WHERE o.state IN ('sale', 'done')
                       AND t.is_class IS TRUE
                       AND o.intake_id IS NOT NULL
                     GROUP BY o.intake_id, t.id
                ),
                att AS (
                    SELECT s.class_id, t.class_intake_id AS intake_id,
                        SUM(al.present_count) AS present
                    FROM language_student_attendance_line al
                    JOIN language_student_attendance s ON s.id = al.sheet_id
                    JOIN product_template t ON t.id = s.class_id
                    GROUP BY s.class_id, t.class_intake_id
                )
                SELECT row_number() OVER () AS id, x.*
                  FROM (
                        SELECT intake_id, class_id, 'student' AS type,
                               student_count AS nbr
                          FROM stu
                        UNION ALL
                        SELECT stu.intake_id, stu.class_id, 'present', att.present
                          FROM stu JOIN att USING (class_id, intake_id)
                        
                  ) x
            )
        """ % self._table)


class IntakeAttendanceReport(models.Model):
    """Attendance dashboard: one row per student line of an attendance book."""
    _name = 'school.intake.attendance.report'
    _description = 'Intake Attendance Report'
    _auto = False

    intake_id = fields.Many2one('school.intake', string='Intake', readonly=True)
    class_id = fields.Many2one('product.template', string='Class', readonly=True)
    teacher_id = fields.Many2one('hr.employee', string='Teacher', readonly=True)
    student_id = fields.Many2one('res.partner', string='Student', readonly=True)
    student_count = fields.Integer(string='Students', readonly=True)
    present_count = fields.Integer(string='Present', readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW %s AS (
                SELECT al.id AS id,
                       t.class_intake_id AS intake_id,
                       s.class_id AS class_id,
                       t.class_teacher_id AS teacher_id,
                       al.student_id AS student_id,
                       1 AS student_count,
                       al.present_count AS present_count
                  FROM language_student_attendance_line al
                  JOIN language_student_attendance s ON s.id = al.sheet_id
                  JOIN product_template t ON t.id = s.class_id
            )
        """ % self._table)