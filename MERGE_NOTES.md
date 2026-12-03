# Merge Notes

Modules in this repo (Odoo 15):

| Module | Owner | Depends on |
|---|---|---|
| `language_master_data` | shared (merged from `language_master_data` + `Masterdata`) | base, mail |
| `Language_School_Management` | school side (student, teacher, enrollment, class, stationery, purchase) | base, mail, product, purchase, hr, language_master_data |

## Master data: what was unified

| Item | Before (student side / school side) | Now |
|---|---|---|
| Module name | `language_master_data` / `Masterdata` | `language_master_data` |
| `school.level` fields | `language_id`, `name` / `language`, `lvl_id` | `language_id`, `name` (+ `book_sequence_id`, `_get_book_sequence()` kept) |
| NRC township model | `school.nrc.township.code` / `school.nrc.township` | `school.nrc.township.code` with fields `nrc_code_id` + `nrc_no` + `form_code` |
| `school.township` MM name | `name_burmese` / `name_mm` | `name_mm` |
| `remote_id` (region, city, district, township) | Integer / Char | Char |
| `school.district.division_id` | stored related (readonly) / plain field | stored compute from region, editable |
| `required` on city.code, city.region_id, language.code, township.code | no / yes | yes |
| mail.thread + tracking | partial / all | all master models |
| `school.city.is_branch`, `school.region.city_ids` | one side each | both kept |
| duration, class time, textbook, uniform | student side only | kept |
| Access rights | users read-only, admin full / all users full | users read-only, admin full (check with leader) |
| Menus / XML ids | `menu_school_*`, `school_*_action` / `menu_masterdata_*` | `menu_school_*`, `school_*_action` |

## language_student merged into Language_School_Management

* Models `language.student`, `language.teacher`, `language.enrollment` and the class fields on `product.template` (`models/product_class.py`) now live in `Language_School_Management`.
* Student views/menus use the single "Language School" root menu from `menu.xml` (the duplicate root was removed).
* `Language_School_Management/__manifest__.py`: `Masterdata` -> `language_master_data`, added `hr`.
* `product_template.py`: level domain `language` -> `language_id`.
* XML id `language_student.product_category_class` is now `Language_School_Management.product_category_class`.

## Open points for the leader

1. (resolved) single root menu.
2. `Language_School_Management/views/stationery_view.xml` defines `action_stationery_products` twice; the second one has a hard-coded `default_categ_id: 16`.
3. `Language_School_Management` still has its own `language.school` model next to `school.language`.
4. `school.nrc.township.code` keeps both `nrc_code_id` (many2one) and `nrc_no` (text) - same idea, decide which to keep.
5. `student_invoice_view.xml` / `student_invoice.py` are fully commented out and not loaded.
6. After pulling, install fresh or upgrade with `-u language_master_data`: renamed fields/models need a clean DB or a migration.
