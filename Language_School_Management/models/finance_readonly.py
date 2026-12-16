from odoo import _, models
from odoo.exceptions import AccessError

FINANCE = 'Language_School_Management.group_school_finance'


def _finance_blocked(rec, operation):
    return (operation != 'read' and not rec.env.su
            and rec.env.user.has_group(FINANCE))


def _readonly_model(model_name):
    class FinanceReadonly(models.Model):
        _inherit = model_name

        def check_access_rights(self, operation, raise_exception=True):
            if _finance_blocked(self, operation):
                if raise_exception:
                    raise AccessError(_('Finance users can only view this record.'))
                return False
            return super().check_access_rights(operation, raise_exception)

    return FinanceReadonly


PartnerReadonly = _readonly_model('res.partner')
TemplateReadonly = _readonly_model('product.template')
ProductReadonly = _readonly_model('product.product')
SaleReadonly = _readonly_model('sale.order')
PurchaseReadonly = _readonly_model('purchase.order')