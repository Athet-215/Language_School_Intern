from odoo import api, models


class LanguageReplacement(models.Model):
    _inherit = 'language.replacement'

    def _duty_keys(self):
        return {(r.class_id, r.date) for r in self if r.class_id and r.date}

    def _apply_duty(self, keys):
        Attendance = self.env['language.teacher.attendance'].sudo()
        for cls, date in keys:
            if cls.exists() and cls.class_teacher_id:
                Attendance._set_duty_tick(cls, date)

    @api.model_create_multi
    def create(self, vals_list):
        recs = super().create(vals_list)
        recs._apply_duty(recs._duty_keys())
        return recs

    def write(self, vals):
        keys = self._duty_keys()
        res = super().write(vals)
        if {'state', 'date', 'class_id', 'replacement_teacher_id'} & set(vals):
            self._apply_duty(keys | self._duty_keys())
        return res

    def unlink(self):
        keys = self._duty_keys()
        res = super().unlink()
        self._apply_duty(keys)
        return res