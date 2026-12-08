{
    'name': 'Language School Management',
    'version': '15.0.1.0.0',
    'category': 'Education',
    'summary': 'Manage Japanese, Korean and Chinese Language School',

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
        'language_master_data',
    ],

    'data': [
        'security/ir.model.access.csv',
        'data/product_category_data.xml',
        'data/class_data.xml',
        'data/sequence_data.xml',
        'views/purchase_order.xml',
        'views/stationery_view.xml',
        'views/product_template_views.xml',
        'views/sales_order_view.xml',
        'views/stock_picking_views.xml',
        'views/class_views.xml',
        'views/student_views.xml',
        'views/hr_employee_views.xml',
        'data/employee_sync_data.xml',
<<<<<<< Updated upstream
        'views/partner_views.xml',
=======
        'views/customer_views.xml',
        'views/res_partner_view.xml',
>>>>>>> Stashed changes
        'views/menu.xml',
        'views/room_views.xml',
        'views/replacement_views.xml',
    ],

    'installable': True,
    'application': True,
    'auto_install': False,
}