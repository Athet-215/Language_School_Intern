# -*- coding: utf-8 -*-
"""Read-only REST API of Language School attendance (for reports / dashboards).

Login:   send an Odoo API key of a user
            Authorization: Bearer <api key>
         (Odoo > My Profile > Account Security > New API Key).
         Every request runs as that user, so the record rules still apply
         (Student Service: own classes, Teacher: own classes ...).

Endpoints (GET, JSON):
    /api/attendance/classes
    /api/attendance/student   ?class_id= &student_id= &date_from= &date_to=
    /api/attendance/teacher   ?class_id= &teacher_id= &date_from= &date_to=
    /api/teacher/hours        ?teacher_id= &class_id= &month=YYYY-MM  (or date_from/date_to)
    /api/teacher/payroll      ?teacher_id= &month=YYYY-MM
Dates are written YYYY-MM-DD.
"""
import calendar
import json
import logging

from odoo import fields, http
from odoo.http import request

_logger = logging.getLogger(__name__)

MAX_DATES = 40


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def _response(data, status=200):
    response = request.make_response(
        json.dumps(data, ensure_ascii=False, default=str),
        headers=[('Content-Type', 'application/json; charset=utf-8')])
    response.status_code = status
    return response


def _error(message, status):
    return _response({'error': message}, status)


def _env():
    """Environment of the API key owner."""
    header = request.httprequest.headers.get('Authorization', '')
    key = header[7:].strip() if header.lower().startswith('bearer ') else \
        request.httprequest.headers.get('X-Api-Key', '').strip()
    if not key:
        raise ApiError('Missing API key. Send "Authorization: Bearer <api key>".', 401)
    uid = None
    try:
        uid = request.env['res.users.apikeys'].sudo()._check_credentials(scope='rpc', key=key)
    except Exception:
        _logger.exception('API key check failed')
    if not uid:
        raise ApiError('Invalid API key.', 401)
    return request.env(user=uid)


def _int(name):
    value = request.params.get(name)
    if value in (None, ''):
        return None
    try:
        return int(value)
    except ValueError:
        raise ApiError('%s must be a number.' % name)


def _date(name):
    value = request.params.get(name)
    if not value:
        return None
    try:
        return fields.Date.to_date(value)
    except Exception:
        raise ApiError('%s must be YYYY-MM-DD.' % name)


def _month_range():
    """(first day, last day) from ?month=YYYY-MM, else from date_from / date_to."""
    month = request.params.get('month')
    if month:
        try:
            first = fields.Date.to_date(month + '-01')
        except Exception:
            raise ApiError('month must be YYYY-MM.')
        return first, first.replace(day=calendar.monthrange(first.year, first.month)[1])
    return _date('date_from'), _date('date_to')


def _in_range(day, date_from, date_to):
    return (not date_from or day >= date_from) and (not date_to or day <= date_to)


def _guard(func):
    def wrapper(self, **kw):
        try:
            return _response(func(self, _env()))
        except ApiError as e:
            return _error(e.message, e.status)
        except Exception as e:  # access errors etc.
            _logger.exception('Attendance API error')
            return _error(str(e), 500)
    wrapper.__name__ = func.__name__
    return wrapper


class AttendanceApi(http.Controller):

    # ----------------------------------------------------------- classes
    @http.route('/api/attendance/classes', type='http', auth='public',
                methods=['GET'], csrf=False)
    @_guard
    def classes(self, env):
        classes = env['product.template'].search([('is_class', '=', True)])
        return [{
            'id': c.id, 'name': c.name,
            'teacher': {'id': c.class_teacher_id.id, 'name': c.class_teacher_id.name}
            if c.class_teacher_id else None,
            'days': len(c._get_class_dates()),
        } for c in classes]

    # ----------------------------------------------------------- student
    @http.route('/api/attendance/student', type='http', auth='public',
                methods=['GET'], csrf=False)
    @_guard
    def student(self, env):
        class_id, student_id = _int('class_id'), _int('student_id')
        date_from, date_to = _date('date_from'), _date('date_to')
        domain = []
        if class_id:
            domain.append(('class_id', '=', class_id))
        if student_id:
            domain.append(('student_id', '=', student_id))
        result = {}
        for line in env['language.student.attendance.line'].search(domain):
            cls = line.class_id
            item = result.setdefault(cls.id, {
                'class': {'id': cls.id, 'name': cls.name},
                'dates': [d for d in cls._get_class_dates()[:MAX_DATES]
                          if _in_range(d, date_from, date_to)],
                'students': []})
            days = {}
            for i, day in enumerate(cls._get_class_dates()[:MAX_DATES], 1):
                if _in_range(day, date_from, date_to):
                    days[str(day)] = bool(line['d%d' % i])
            item['students'].append({
                'id': line.student_id.id, 'name': line.student_id.name,
                'student_code': line.student_id.student_code or None,
                'present_percent': round(line.present_percent * 100, 2),
                'days': days})
        return list(result.values())

    # ----------------------------------------------------------- teacher
    @http.route('/api/attendance/teacher', type='http', auth='public',
                methods=['GET'], csrf=False)
    @_guard
    def teacher(self, env):
        class_id, teacher_id = _int('class_id'), _int('teacher_id')
        date_from, date_to = _date('date_from'), _date('date_to')
        domain = []
        if class_id:
            domain.append(('class_id', '=', class_id))
        if teacher_id:
            domain.append(('teacher_id', '=', teacher_id))
        Attendance = env['language.teacher.attendance']
        result = {}
        for row in Attendance.search(domain):
            cls = row.class_id
            dates = cls._get_class_dates()[:MAX_DATES]
            repls = Attendance._get_replacements(cls)
            item = result.setdefault(cls.id, {
                'class': {'id': cls.id, 'name': cls.name},
                'dates': [d for d in dates if _in_range(d, date_from, date_to)],
                'teachers': []})
            days = {}
            for i, day in enumerate(dates, 1):
                if not _in_range(day, date_from, date_to):
                    continue
                on_duty = Attendance._duty_teacher(cls, day, repls) == row.teacher_id
                # null = another teacher was on duty that day (Replacement)
                days[str(day)] = bool(row['d%d' % i]) if on_duty else None
            item['teachers'].append({
                'id': row.teacher_id.id, 'name': row.teacher_id.name,
                'is_replacement': bool(row.is_replacement),
                'present_percent': round(row.present_percent * 100, 2),
                'remark': row.remark or None,
                'days': days})
        return list(result.values())

    # ----------------------------------------------------------- hours
    @http.route('/api/teacher/hours', type='http', auth='public',
                methods=['GET'], csrf=False)
    @_guard
    def hours(self, env):
        date_from, date_to = _month_range()
        domain = []
        for name, field in (('teacher_id', 'teacher_id'), ('class_id', 'class_id')):
            value = _int(name)
            if value:
                domain.append((field, '=', value))
        if date_from:
            domain.append(('date', '>=', date_from))
        if date_to:
            domain.append(('date', '<=', date_to))
        sessions = env['language.teacher.session'].search(domain, order='date, id')
        return {
            'total_hours': sum(sessions.mapped('hours')),
            'sessions': [{
                'date': s.date, 'teacher': {'id': s.teacher_id.id, 'name': s.teacher_id.name},
                'class': {'id': s.class_id.id, 'name': s.class_id.name},
                'hours': s.hours, 'is_replacement': bool(s.is_replacement),
                'employment_type': s.employment_type or None} for s in sessions]}

    # ----------------------------------------------------------- payroll
    @http.route('/api/teacher/payroll', type='http', auth='public',
                methods=['GET'], csrf=False)
    @_guard
    def payroll(self, env):
        date_from, date_to = _month_range()
        domain = []
        teacher_id = _int('teacher_id')
        if teacher_id:
            domain.append(('teacher_id', '=', teacher_id))
        if date_from:
            domain.append(('month', '>=', date_from.replace(day=1)))
        if date_to:
            domain.append(('month', '<=', date_to))
        rows = env['language.teacher.payroll'].search(domain)
        return [{
            'month': p.month.strftime('%Y-%m'),
            'teacher': {'id': p.teacher_id.id, 'name': p.teacher_id.name},
            'employment_type': p.employment_type or None,
            'days': p.days, 'hours': p.hours, 'replacement_hours': p.replacement_hours,
            'hourly_rate': p.hourly_rate, 'monthly_salary': p.monthly_salary,
            'amount': p.amount, 'state': p.state} for p in rows]