{
    'name': 'Language School Management',
    'version': '15.0.1.0.0',
    'category': 'Education',
    'summary': 'Manage Japanese, Korean and Chinese Language School',

    'depends': [
        'base',
        'sale',
        'sale_management',
        'mail',
        'product',
        'stock',
        'purchase',
        'hr',
        # 'contacts',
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
<<<<<<< Updated upstream
        'views/sale_order_views.xml',
        'views/class_views.xml',
        'views/student_views.xml',
        'views/hr_employee_views.xml',
        'data/employee_sync_data.xml',
        'views/customer_views.xml',
        'views/menu.xml',
        'views/room_views.xml',
        'views/replacement_views.xml',
=======
        'views/sales_order_view.xml',
        'views/stock_picking_views.xml',
        'views/student_views.xml',
        'views/class_views.xml',
        'views/menu.xml',

        
>>>>>>> Stashed changes
    ],

    'installable': True,
    'application': True,
    'auto_install': False,
}