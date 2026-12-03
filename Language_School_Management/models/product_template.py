# from odoo import models, fields, api


# class ProductTemplate(models.Model):
#     _inherit = 'product.template'

#     language_id = fields.Many2one('school.language', string='Language')
#     lvl_id = fields.Many2one(
#         'school.level',
#         string='Level',
#         domain="[('language_id', '=', language_id)]")
#     book_id = fields.Char(string='Book ID', readonly=True, copy=False)

#     is_stationery = fields.Boolean(compute='_compute_is_stationery')

from odoo import models, fields, api

class ProductTemplate(models.Model):
    _inherit = 'product.template'

    language_id = fields.Many2one('school.language', string='Language')

    lvl_id = fields.Many2one(
        'school.level',
        string='Level',
        domain="[('language_id', '=', language_id)]"
    )

<<<<<<< Updated upstream
    book_id = fields.Char(
        string='Book ID',
        readonly=True,
        copy=False
    )

    use_custom_form = fields.Boolean(
        string='Custom Stationery Form',
        default=True
    )

    is_stationery = fields.Boolean(
        compute='_compute_is_stationery'
    )

    @api.depends('categ_id', 'categ_id.name')
    def _compute_is_stationery(self):
        for rec in self:
            rec.is_stationery = (
                rec.categ_id.name == 'Stationery'
                if rec.categ_id else False
            )

    @api.onchange('language_id')
    def _onchange_language_id(self):
        self.lvl_id = False

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('lvl_id') and not vals.get('book_id'):
                level = self.env['school.level'].browse(vals['lvl_id'])
                vals['book_id'] = level._get_book_sequence().next_by_id()

        return super().create(vals_list)
=======
    is_stationery = fields.Boolean(compute='_compute_is_stationery',store=True)
>>>>>>> Stashed changes

    @api.depends('categ_id', 'categ_id.name')
    def _compute_is_stationery(self):
        for rec in self:
            rec.is_stationery = rec.categ_id.name == 'Stationery'

    @api.onchange('language_id')
    def _onchange_language_id(self):
        self.lvl_id = False

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('lvl_id') and not vals.get('book_id'):
                level = self.env['school.level'].browse(vals['lvl_id'])
                vals['book_id'] = level._get_book_sequence().next_by_id()
        return super().create(vals_list)