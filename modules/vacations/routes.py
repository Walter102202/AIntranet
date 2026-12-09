from flask import render_template, request, redirect, url_for, flash, session
from flask_babel import gettext as _
from modules.vacations import vacations_bp
from modules.auth.routes import login_required
from models import Vacation, Employee
from audit import log_action
from vacation_dates import business_days
from datetime import datetime

@vacations_bp.route('/')
@login_required
def index():
    """Lista de solicitudes de vacaciones"""
    employee = Employee.get_by_user_id(session['user_id'])

    if employee:
        my_vacations = Vacation.get_by_employee(employee['id'])
    else:
        my_vacations = []

    # Si es admin o RRHH, mostrar todas las solicitudes
    if session.get('rol') in ['admin', 'rrhh']:
        all_vacations = Vacation.get_all()
    else:
        all_vacations = []

    return render_template('vacations/index.html',
                         my_vacations=my_vacations,
                         all_vacations=all_vacations)

@vacations_bp.route('/request', methods=['GET', 'POST'])
@login_required
def request_vacation():
    """Solicitar vacaciones"""
    employee = Employee.get_by_user_id(session['user_id'])

    if not employee:
        flash(_('You do not have a linked employee profile'), 'danger')
        return redirect(url_for('vacations.index'))

    if request.method == 'POST':
        fecha_inicio = request.form.get('fecha_inicio')
        fecha_fin = request.form.get('fecha_fin')
        tipo = request.form.get('tipo')
        motivo = request.form.get('motivo')

        try:
            start = datetime.strptime(fecha_inicio or '', '%Y-%m-%d').date()
            end = datetime.strptime(fecha_fin or '', '%Y-%m-%d').date()
        except ValueError:
            flash(_('Enter valid start and end dates.'), 'danger')
            return render_template('vacations/request.html')

        if end < start:
            flash(_('The end date must be after the start date'), 'danger')
            return render_template('vacations/request.html')

        dias = business_days(start, end)
        if not dias:
            flash(_('Choose a date range with at least one business day.'), 'danger')
            return render_template('vacations/request.html')

        if not Vacation.create(employee['id'], fecha_inicio, fecha_fin, dias, tipo, motivo):
            flash(_('Could not create the vacation request. Try again or contact support.'), 'danger')
            return render_template('vacations/request.html')
        flash(_('Vacation request created successfully'), 'success')
        return redirect(url_for('vacations.index'))

    return render_template('vacations/request.html')

@vacations_bp.route('/approve/<int:vacation_id>', methods=['POST'])
@login_required
def approve(vacation_id):
    """Aprobar solicitud de vacaciones"""
    if session.get('rol') not in ['admin', 'rrhh']:
        flash(_('You do not have permission to approve requests'), 'danger')
        return redirect(url_for('vacations.index'))

    if not Vacation.update_status(vacation_id, 'aprobada', session['user_id']):
        flash(_('Could not approve the request. You can only decide pending requests from other people.'), 'danger')
        return redirect(url_for('vacations.index'))
    log_action('aprobar_vacacion', 'vacacion', vacation_id)
    flash(_('Request approved successfully'), 'success')
    return redirect(url_for('vacations.index'))

@vacations_bp.route('/reject/<int:vacation_id>', methods=['POST'])
@login_required
def reject(vacation_id):
    """Rechazar solicitud de vacaciones"""
    if session.get('rol') not in ['admin', 'rrhh']:
        flash(_('You do not have permission to reject requests'), 'danger')
        return redirect(url_for('vacations.index'))

    comentarios = request.form.get('comentarios', 'Sin comentarios')
    if not Vacation.update_status(vacation_id, 'rechazada', session['user_id'], comentarios):
        flash(_('Could not reject the request. You can only decide pending requests from other people.'), 'danger')
        return redirect(url_for('vacations.index'))
    log_action('rechazar_vacacion', 'vacacion', vacation_id, detalles={'comentarios': comentarios})
    flash(_('Request rejected'), 'info')
    return redirect(url_for('vacations.index'))
