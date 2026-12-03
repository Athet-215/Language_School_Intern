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
        'stock',
        'purchase',
        'hr',
<<<<<<< Updated upstream
        'contacts',
=======
        'sale',
        'stock',
>>>>>>> Stashed changes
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
        'views/sale_order_views.xml',

        'views/menu.xml',
        'views/student_views.xml',
        'views/class_views.xml',
        
        'views/hr_employee_views.xml',
        'data/employee_sync_data.xml',
        
    ],

    'installable': True,
    'application': True,
    'auto_install': False,
}