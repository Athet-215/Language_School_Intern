from lxml import etree

from odoo import api, models


def _apply_access_flags(model, res):
    """Hide Create / Edit / Delete buttons when the user has no such right on the model
    (e.g. School Manager = view only)."""
    if res.get('type') not in ('form', 'tree', 'kanban') or not res.get('arch'):
        return res
    flags = (('create', 'create'), ('write', 'edit'), ('unlink', 'delete'))
    missing = [attr for op, attr in flags
               if not model.check_access_rights(op, raise_exception=False)]
    if missing:
        doc = etree.XML(res['arch'])
        for attr in missing:
            doc.set(attr, 'false')
        res['arch'] = etree.tostring(doc, encoding='unicode')
    return res


class ResPartnerReadonly(models.Model):
    _inherit = 'res.partner'

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super().fields_view_get(
            view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        res = _apply_access_flags(self, res)
        # Finance: Students / Teachers / Customers lists and forms are view only
        # (the Students / Teachers / Customers actions carry these default_* keys)
        ctx = self.env.context
        user = self.env.user
        if (view_type in ('form', 'tree', 'kanban') and res.get('arch')
                and (ctx.get('default_is_student') or ctx.get('default_is_teacher')
                     or ctx.get('default_is_customer'))
                and user.has_group('Language_School_Management.group_school_finance')
                and not user.has_group('base.group_system')):
            doc = etree.XML(res['arch'])
            for attr in ('create', 'edit', 'delete'):
                doc.set(attr, 'false')
            res['arch'] = etree.tostring(doc, encoding='unicode')
        return res


class SaleOrderReadonly(models.Model):
    _inherit = 'sale.order'

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super().fields_view_get(
            view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        return _apply_access_flags(self, res)


class PurchaseOrderReadonly(models.Model):
    _inherit = 'purchase.order'

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super().fields_view_get(
            view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        return _apply_access_flags(self, res)


class StockPickingReadonly(models.Model):
    _inherit = 'stock.picking'

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super().fields_view_get(
            view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        return _apply_access_flags(self, res)


class HrEmployeeReadonly(models.Model):
    _inherit = 'hr.employee'

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super().fields_view_get(
            view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        return _apply_access_flags(self, res)


class LanguageRoomReadonly(models.Model):
    _inherit = 'language.room'

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super().fields_view_get(
            view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        return _apply_access_flags(self, res)


class LanguageReplacementReadonly(models.Model):
    _inherit = 'language.replacement'

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super().fields_view_get(
            view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        return _apply_access_flags(self, res)


class ResGroupsSchoolCleanup(models.Model):
    _inherit = 'res.groups'

    @api.model
    def _school_cleanup_manager_groups(self):
        """One-time clean up: School Manager used to imply Sales / Purchase / Contact
        Creation groups. Existing manager users keep those groups directly, so remove them
        (admins and Finance users are not touched)."""
        manager = self.env.ref('Language_School_Management.group_school_manager')
        finance = self.env.ref('Language_School_Management.group_school_finance')
        system = self.env.ref('base.group_system')
        users = manager.users.filtered(
            lambda u: u not in finance.users and u not in system.users)
        if not users:
            return
        for xmlid in ('base.group_partner_manager',
                      'sales_team.group_sale_salesman_all_leads',
                      'sales_team.group_sale_salesman',
                      'purchase.group_purchase_user'):
            grp = self.env.ref(xmlid, raise_if_not_found=False)
            if grp:
                grp.write({'users': [(3, u.id) for u in users]})


class ProductTemplateHideUnitsSold(models.Model):
    """Class: hide the standard "Units Sold" smart button (the Class Sales button is
    shown instead). Done here, not with an xpath view, so it never fails whatever
    the parent view looks like."""
    _inherit = 'product.template'

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super().fields_view_get(
            view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        if view_type != 'form' or not res.get('arch'):
            return res
        doc = etree.XML(res['arch'])
        buttons = doc.xpath("//button[@name='action_view_sales']")
        if not buttons:
            return res
        for btn in buttons:
            btn.set('attrs', "{'invisible': ['|', ('sale_ok', '=', False), "
                             "('is_class', '=', True)]}")
        if not doc.xpath("//field[@name='is_class']"):
            field = etree.SubElement(doc, 'field')
            field.set('name', 'is_class')
            field.set('invisible', '1')
        res['fields'].update(self.fields_get(['is_class', 'sale_ok']))
        res['arch'] = etree.tostring(doc, encoding='unicode')
        return res
