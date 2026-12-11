from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class SchoolIntake(models.Model):
    _name = 'school.intake'
    _description = 'Intake'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'start_date desc, name'

    name = fields.Char(string='Intake Name', required=True, tracking=True)
    year = fields.Char(string='Year', required=True, tracking=True)
    start_date = fields.Date(string='Start Date', required=True, tracking=True)
    end_date = fields.Date(string='End Date', required=True, tracking=True)
    is_available = fields.Boolean(string='Available', default=True, tracking=True)
    branch_ids = fields.Many2many(
        'school.city', 'school_intake_branch_rel', 'intake_id', 'branch_id',
        string='Branches', domain="[('is_branch', '=', True)]")

    
    class_count = fields.Integer(string='Classes', compute='_compute_class_count')

    def _compute_class_count(self):
        data = self.env['product.template'].read_group(
            [('class_intake_id', 'in', self.ids), ('is_class', '=', True)],
            ['class_intake_id'], ['class_intake_id'])
        counts = {d['class_intake_id'][0]: d['class_intake_id_count'] for d in data}
        for rec in self:
            rec.class_count = counts.get(rec.id, 0)

    def action_view_classes(self):
        """Join Class button: the classes of this intake. Create opens the
        Class form with this intake already selected."""
        self.ensure_one()
        class_categ = self.env['product.template']._get_class_category()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Join Class'),
            'res_model': 'product.template',
            'view_mode': 'tree,form',
            'views': [
                (self.env.ref('Language_School_Management.view_language_class_tree').id, 'tree'),
                (self.env.ref('product.product_template_only_form_view').id, 'form'),
            ],
            'domain': [('class_intake_id', '=', self.id), ('is_class', '=', True)],
            'search_view_id': self.env.ref('Language_School_Management.view_language_class_search').id,
            'context': {
                'default_class_intake_id': self.id,
                'default_categ_id': class_categ.id,
                'default_type': 'service',
                'default_detailed_type': 'service',
                'default_list_price': 0,
            },
        }

    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for rec in self:
            if rec.start_date and rec.end_date and rec.end_date < rec.start_date:
                raise ValidationError(_('End Date cannot be earlier than Start Date.'))