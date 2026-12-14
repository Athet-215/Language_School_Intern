{
    'name': 'Language Master Data',
    'version': '15.0.1.0.0',
    'category': 'Education',
    'summary': 'Manage Language School Master Data',
    'depends': ['base', 'mail', 'hr'],
    'data': [
        'security/ir.model.access.csv',
        'views/department_views.xml',
        'data/class_day_data.xml',
        'data/leave_type_data.xml',
        'views/address_views.xml',
        'views/nrc_views.xml',
        'views/language_views.xml',
        'views/class_setup_views.xml',
        'views/intake_views.xml',
        'views/menus.xml',
<<<<<<< Updated upstream

=======
        'views/leave_views.xml',
>>>>>>> Stashed changes
    ],
    'application': True,
    'installable': True,
    'auto_install': False,
    'license': 'LGPL-3',
}