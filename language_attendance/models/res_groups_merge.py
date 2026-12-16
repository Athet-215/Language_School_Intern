from odoo import api, models

# old group (language_attendance)  ->  group that replaces it (Language_School_Management)
LEGACY_GROUPS = {
    'group_language_teacher': 'Language_School_Management.group_school_teacher',
    'group_language_student_service': 'Language_School_Management.group_school_student_service',
}
LEGACY_CATEGORY = 'module_category_language_school'


class ResGroups(models.Model):
    _inherit = 'res.groups'

    @api.model
    def _language_merge_legacy_groups(self):
        """Run on every update, does nothing once the old groups are gone.
        The Teacher and Student Service groups used to be defined in language_attendance.
        All groups now live in Language_School_Management (Manager, Finance, Teacher,
        Student Service): every user of an old group is moved to the new one, then the old
        group and its duplicate "Language School" category are removed."""
        data = self.env['ir.model.data'].sudo()
        for old_name, new_xmlid in LEGACY_GROUPS.items():
            rec = data.search([
                ('module', '=', 'language_attendance'), ('name', '=', old_name),
                ('model', '=', 'res.groups')], limit=1)
            if not rec:
                continue
            old = self.browse(rec.res_id).exists()
            if old:
                new = self.env.ref(new_xmlid)
                if old.users:
                    new.sudo().write({'users': [(4, user.id) for user in old.users]})
                old.sudo().unlink()
            rec.exists().unlink()
        cat_rec = data.search([
            ('module', '=', 'language_attendance'), ('name', '=', LEGACY_CATEGORY),
            ('model', '=', 'ir.module.category')], limit=1)
        if cat_rec:
            category = self.env['ir.module.category'].sudo().browse(cat_rec.res_id).exists()
            if category and not self.sudo().with_context(active_test=False).search_count(
                    [('category_id', '=', category.id)]):
                category.unlink()
            cat_rec.exists().unlink()