{
    'name': 'Language Attendance',
    'version': '15.0.1.0.0',
    'summary': 'Attendance of students and teachers',
    'category': 'Education',
    'author': 'Your Name',
    'depends': [
        'base',
        'mail',
        'hr',
        'language_master_data',
        'Language_School_Management',
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/attendance_views.xml',
        'views/work_schedule_views.xml',
        'views/menu.xml',
    ],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}