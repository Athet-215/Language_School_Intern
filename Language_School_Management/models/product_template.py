<<<<<<< Updated upstream

=======
>>>>>>> Stashed changes
from odoo import models, fields, api


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    language_id = fields.Many2one(
        'school.language',
        string='Language'
    )

    lvl_id = fields.Many2one(
        'school.level',
        string='Level',
        domain="[('language_id', '=', language_id)]"
    )

<<<<<<< Updated upstream
=======

>>>>>>> Stashed changes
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
        compute='_compute_is_stationery',
        store=True
    )


<<<<<<< Updated upstream
<<<<<<< Updated upstream
=======
=======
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
>>>>>>> Stashed changes

    def write(self, vals):
        if 'lvl_id' not in vals:
            return super().write(vals)
        for rec in self:
<<<<<<< Updated upstream
            rec.is_stationery = rec.categ_id.name == 'Stationery'

>>>>>>> Stashed changes
    @api.onchange('language_id')
    def _onchange_language_id(self):
        self.lvl_id = False

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('lvl_id') and not vals.get('book_id'):
<<<<<<< Updated upstream
                level = self.env['school.level'].browse(
                    vals['lvl_id']
                )
                vals['book_id'] = (
                    level._get_book_sequence().next_by_id()
                )

        return super().create(vals_list)
=======
                level = self.env['school.level'].browse(vals['lvl_id'])
                vals['book_id'] = level._get_book_sequence().next_by_id()
        return super().create(vals_list)
>>>>>>> Stashed changes
=======
            rec_vals = dict(vals)
            new_level_id = vals.get('lvl_id')
            if new_level_id and rec.lvl_id.id != new_level_id:
                level = self.env['school.level'].browse(new_level_id)
                rec_vals['book_id'] = level._get_book_sequence().next_by_id()
            elif not new_level_id:
                rec_vals['book_id'] = False
            super(ProductTemplate, rec).write(rec_vals)
        return True
>>>>>>> Stashed changes
