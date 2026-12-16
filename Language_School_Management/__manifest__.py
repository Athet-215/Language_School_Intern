{
    'name': 'Language School Management',
    'version': '15.0.1.0.0',
    'category': 'Education',
    'summary': 'Manage Japanese, Korean and Chinese Language School',
    'license': 'LGPL-3',

    'depends': [
        'base',
        'mail',
        'product',
        'sale',
        'sale_management',
        'stock',
        'purchase',
        'hr',
        'contacts',
        'account',
        'board',
        'language_master_data',
        
    ],

    'data': [
        'security/school_groups.xml',
        'security/ir.model.access.csv',
        'security/school_rules.xml',
        'data/product_category_data.xml',
        'data/class_data.xml',
        'data/sequence_data.xml',
        'views/purchase_order.xml',
        'views/stationery_view.xml',
        'views/product_template_views.xml',
        'views/sales_order_view.xml',
        'views/stock_picking_views.xml',
        'views/stock_warehouse_view.xml',
        'views/class_views.xml',
        'views/student_views.xml',
        'views/hr_employee_views.xml',
        'data/employee_sync_data.xml',
        'views/partner_views.xml',
        'views/res_partner_view.xml',
        'views/report_invoice.xml',
        'views/account_payment_view.xml',
        'views/school_quiz_view.xml',
        'views/portal_quiz_templates.xml',
        'views/portal_home_templates.xml',
        'views/sale_order_tree_state.xml',
<<<<<<< Updated upstream
        'views/report_templates.xml',
        'views/wizard_view.xml',
        'views/purchase_report_wizard_view.xml',
        'views/purchase_report.xml',
        'views/stock_branch_report_wizard_view.xml',
        'views/stock_branch_report.xml',
        'views/menu.xml',
=======
>>>>>>> Stashed changes
        'views/intake_class_report_view.xml',
        'views/menu.xml',
        'views/room_views.xml',
        'views/replacement_views.xml',
        'views/restrict_menu.xml',
    ],

    'assets': {
        'web.assets_frontend': [
            'Language_School_Management/static/src/css/portal_home.css',
        ],
        'web.assets_backend': [
            'Language_School_Management/static/src/css/dashboard.css',
        ],
    },

    'installable': True,
    'application': True,
    'auto_install': False,
}