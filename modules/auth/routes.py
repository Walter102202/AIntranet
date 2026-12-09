from flask import render_template, request, redirect, url_for, flash, session, current_app
from flask_babel import gettext as _
from i18n import SUPPORTED_LOCALES
from modules.auth import auth_bp
from models import User, Employee, Department
from functools import wraps
import re
import logging
import msal
from audit import log_action
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from google_auth_oauthlib.flow import Flow
import requests
import secrets

logger = logging.getLogger(__name__)


def validate_password_strength(password):
    """Valida que la contraseña cumpla con requisitos mínimos de seguridad.

    Retorna (bool, str) - (es_valida, mensaje_error)
    """
    if len(password) < 8:
        return False, _('The password must be at least 8 characters long')
    if not re.search(r'[A-Z]', password):
        return False, _('The password must contain at least one uppercase letter')
    if not re.search(r'[a-z]', password):
        return False, _('The password must contain at least one lowercase letter')
    if not re.search(r'[0-9]', password):
        return False, _('The password must contain at least one number')
    return True, ''

def login_required(f):
    """Decorador para requerir login en las rutas"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash(_('You must sign in to access this page'), 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    """Decorador para requerir permisos de administrador"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash(_('You must sign in to access this page'), 'warning')
            return redirect(url_for('auth.login'))

        user = User.get_by_id(session['user_id'])
        if not user or user['rol'] != 'admin':
            flash(_('You do not have permission to access this page'), 'danger')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Página de login"""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        remember_me = request.form.get('remember_me')  # Capturar checkbox

        if not username or not password:
            flash(_('Please complete all fields'), 'danger')
            return render_template('login.html')

        user = User.get_by_username(username)

        if user and User.verify_password(user, password):
            # Si el usuario marcó "Recordarme", hacer la sesión permanente
            if remember_me:
                session.permanent = True

            session['user_id'] = user['id']
            session['username'] = user['username']
            session['nombre_completo'] = user['nombre_completo']
            session['rol'] = user['rol']

            User.update_last_access(user['id'])
            log_action('login', 'usuario', user['id'], resultado='exito')

            flash(_('Welcome, %(name)s!', name=user['nombre_completo']), 'success')
            return redirect(url_for('dashboard'))
        else:
            log_action('login_fallido', 'usuario', detalles={'username': username}, resultado='error')
            flash(_('Incorrect username or password'), 'danger')

    return render_template('login.html')

@auth_bp.route('/logout')
def logout():
    """Cerrar sesión"""
    lang = session.get('lang')
    session.clear()
    if lang in SUPPORTED_LOCALES:
        session['lang'] = lang
    flash(_('You have signed out successfully'), 'info')
    return redirect(url_for('auth.login'))

@auth_bp.route('/users')
@login_required
def users_list():
    """Lista de usuarios (solo para admins)"""
    if session.get('rol') != 'admin':
        flash(_('You do not have permission to access this page'), 'danger')
        return redirect(url_for('dashboard'))

    active_users = User.get_all()
    inactive_users = User.get_inactive()
    return render_template('auth/users.html', active_users=active_users, inactive_users=inactive_users)

@auth_bp.route('/users/create', methods=['GET', 'POST'])
@login_required
def user_create():
    """Crear nuevo usuario (solo para admins)"""
    if session.get('rol') != 'admin':
        flash(_('You do not have permission to create users'), 'danger')
        return redirect(url_for('dashboard'))

    departments = Department.get_all()

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        email = request.form.get('email')
        nombre_completo = request.form.get('nombre_completo')
        rol = request.form.get('rol')
        departamento_id = request.form.get('departamento_id')
        cargo = request.form.get('cargo')

        # Validaciones
        if not all([username, password, email, nombre_completo, rol, departamento_id, cargo]):
            flash(_('All fields are required'), 'danger')
            return render_template('auth/user_create.html', departments=departments)

        if password != confirm_password:
            flash(_('The passwords do not match'), 'danger')
            return render_template('auth/user_create.html', departments=departments)

        is_valid, error_msg = validate_password_strength(password)
        if not is_valid:
            flash(error_msg, 'danger')
            return render_template('auth/user_create.html', departments=departments)

        # Verificar si el usuario ya existe
        existing_user = User.get_by_username(username)
        if existing_user:
            flash(_('This username is already taken'), 'danger')
            return render_template('auth/user_create.html', departments=departments)

        # Crear el usuario
        try:
            user_id = User.create(username, password, email, nombre_completo, rol)
            if not user_id:
                flash(_('Could not create the user account'), 'danger')
                return render_template('auth/user_create.html', departments=departments)
            Employee.create_from_user(user_id, username, email, nombre_completo, rol,
                                      int(departamento_id), cargo)
            flash(_('User and employee created successfully for %(username)s', username=username), 'success')
            log_action('crear_usuario', 'usuario', user_id, detalles={'username': username, 'rol': rol})
            return redirect(url_for('auth.users_list'))
        except Exception as e:
            flash(_('Could not create the user: %(error)s', error=str(e)), 'danger')
            return render_template('auth/user_create.html', departments=departments)

    return render_template('auth/user_create.html', departments=departments)

@auth_bp.route('/users/<int:user_id>/edit', methods=['GET', 'POST'])
@login_required
def user_edit(user_id):
    """Editar usuario (solo para admins)"""
    if session.get('rol') != 'admin':
        flash(_('You do not have permission to edit users'), 'danger')
        return redirect(url_for('dashboard'))

    user = User.get_by_id(user_id)
    if not user:
        flash(_('User not found'), 'danger')
        return redirect(url_for('auth.users_list'))

    # Obtener empleado asociado y departamentos
    employee = Employee.get_by_user_id(user_id)
    departments = Department.get_all()

    if request.method == 'POST':
        email = request.form.get('email')
        nombre_completo = request.form.get('nombre_completo')
        rol = request.form.get('rol')
        departamento_id = request.form.get('departamento_id')
        cargo = request.form.get('cargo')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')

        # Validaciones
        if not all([email, nombre_completo, rol, departamento_id, cargo]):
            flash(_('All fields are required'), 'danger')
            return render_template('auth/user_edit.html', user=user, employee=employee, departments=departments)

        # Si se proporciona nueva contraseña, validarla
        if new_password:
            if new_password != confirm_password:
                flash(_('The passwords do not match'), 'danger')
                return render_template('auth/user_edit.html', user=user, employee=employee, departments=departments)

            is_valid, error_msg = validate_password_strength(new_password)
            if not is_valid:
                flash(error_msg, 'danger')
                return render_template('auth/user_edit.html', user=user, employee=employee, departments=departments)

        # Actualizar el usuario y empleado
        try:
            User.update(user_id, email, nombre_completo, rol)
            if new_password:
                User.update_password(user_id, new_password)

            # Actualizar o crear empleado
            if employee:
                Employee.update_from_user(user_id, email, nombre_completo, int(departamento_id), cargo)
            else:
                Employee.create_from_user(user_id, user['username'], email, nombre_completo, rol,
                                        int(departamento_id), cargo)

            flash(_('User and employee updated successfully'), 'success')
            return redirect(url_for('auth.users_list'))
        except Exception as e:
            flash(_('Could not update the user: %(error)s', error=str(e)), 'danger')
            return render_template('auth/user_edit.html', user=user, employee=employee, departments=departments)

    return render_template('auth/user_edit.html', user=user, employee=employee, departments=departments)

@auth_bp.route('/users/<int:user_id>/deactivate', methods=['POST'])
@login_required
def user_deactivate(user_id):
    """Desactivar usuario (solo para admins)"""
    if session.get('rol') != 'admin':
        flash(_('You do not have permission to deactivate users'), 'danger')
        return redirect(url_for('dashboard'))

    # No permitir desactivar el propio usuario
    if user_id == session.get('user_id'):
        flash(_('You cannot deactivate your own account'), 'danger')
        return redirect(url_for('auth.users_list'))

    try:
        User.deactivate(user_id)
        log_action('desactivar_usuario', 'usuario', user_id)
        flash(_('User deactivated successfully'), 'success')
    except Exception as e:
        flash(_('Could not deactivate the user: %(error)s', error=str(e)), 'danger')

    return redirect(url_for('auth.users_list'))

@auth_bp.route('/users/<int:user_id>/activate', methods=['POST'])
@login_required
def user_activate(user_id):
    """Activar usuario (solo para admins)"""
    if session.get('rol') != 'admin':
        flash(_('You do not have permission to activate users'), 'danger')
        return redirect(url_for('dashboard'))

    try:
        User.activate(user_id)
        log_action('activar_usuario', 'usuario', user_id)
        flash(_('User activated successfully'), 'success')
    except Exception as e:
        flash(_('Could not activate the user: %(error)s', error=str(e)), 'danger')

    return redirect(url_for('auth.users_list'))


# ==================== RUTAS OAUTH ====================

@auth_bp.route('/microsoft')
def microsoft_login():
    """Iniciar sesión con Microsoft"""
    # Verificar que las credenciales estén configuradas
    if not current_app.config['MICROSOFT_CLIENT_ID'] or not current_app.config['MICROSOFT_CLIENT_SECRET']:
        flash(_('Microsoft authentication is not configured'), 'danger')
        return redirect(url_for('auth.login'))

    # Crear cliente MSAL
    msal_app = msal.ConfidentialClientApplication(
        current_app.config['MICROSOFT_CLIENT_ID'],
        authority=current_app.config['MICROSOFT_AUTHORITY'],
        client_credential=current_app.config['MICROSOFT_CLIENT_SECRET']
    )

    # Generar state para CSRF protection
    state = secrets.token_urlsafe(32)
    session['oauth_state'] = state

    # Generar URL de autorización
    auth_url = msal_app.get_authorization_request_url(
        scopes=current_app.config['MICROSOFT_SCOPE'],
        state=state,
        redirect_uri=current_app.config['MICROSOFT_REDIRECT_URI']
    )

    return redirect(auth_url)


@auth_bp.route('/microsoft/callback')
def microsoft_callback():
    """Callback de Microsoft OAuth"""
    # Verificar state para CSRF protection
    if request.args.get('state') != session.get('oauth_state'):
        flash(_('Authentication error: invalid state'), 'danger')
        return redirect(url_for('auth.login'))

    # Limpiar state
    session.pop('oauth_state', None)

    # Verificar si hay error en la respuesta
    if 'error' in request.args:
        error_description = request.args.get('error_description') or _('Unknown error')
        flash(_('Microsoft authentication error: %(error_description)s', error_description=error_description), 'danger')
        return redirect(url_for('auth.login'))

    # Obtener código de autorización
    code = request.args.get('code')
    if not code:
        flash(_('Authentication error: no code received'), 'danger')
        return redirect(url_for('auth.login'))

    # Crear cliente MSAL
    msal_app = msal.ConfidentialClientApplication(
        current_app.config['MICROSOFT_CLIENT_ID'],
        authority=current_app.config['MICROSOFT_AUTHORITY'],
        client_credential=current_app.config['MICROSOFT_CLIENT_SECRET']
    )

    # Intercambiar código por token
    try:
        result = msal_app.acquire_token_by_authorization_code(
            code,
            scopes=current_app.config['MICROSOFT_SCOPE'],
            redirect_uri=current_app.config['MICROSOFT_REDIRECT_URI']
        )

        if 'error' in result:
            flash(_('Could not retrieve the token: %(error)s', error=result.get('error_description')), 'danger')
            return redirect(url_for('auth.login'))

        # Obtener información del usuario
        user_info = result.get('id_token_claims', {})
        oauth_id = user_info.get('oid') or user_info.get('sub')
        email = user_info.get('preferred_username') or user_info.get('email')
        nombre_completo = user_info.get('name', email)
        email_verified = user_info.get('email_verified', user_info.get('verified_primary_email'))

        if not oauth_id or not email:
            flash(_('Error: Could not retrieve user information'), 'danger')
            return redirect(url_for('auth.login'))

        # Verificar que el email esté verificado (equivalente al check de Google)
        if email_verified is False:
            flash(_('Error: The Microsoft email address is not verified'), 'danger')
            return redirect(url_for('auth.login'))

        # Buscar usuario existente por OAuth
        user = User.get_by_oauth('microsoft', oauth_id)

        # Si no existe, buscar por email
        if not user:
            user = User.get_by_email(email)
            if user:
                # Usuario existe con el mismo email pero sin OAuth - actualizar o informar
                flash(_('An account with this email address already exists. Please contact the administrator.'), 'warning')
                return redirect(url_for('auth.login'))

        # Si no existe, crear nuevo usuario
        if not user:
            user = User.create_oauth_user(
                email=email,
                nombre_completo=nombre_completo,
                oauth_provider='microsoft',
                oauth_id=oauth_id
            )

            if not user:
                flash(_('Could not create the user account'), 'danger')
                return redirect(url_for('auth.login'))

            flash(_('Account created successfully. Welcome, %(name)s!', name=nombre_completo), 'success')

        # Crear sesión
        session['user_id'] = user['id']
        session['username'] = user['username']
        session['nombre_completo'] = user['nombre_completo']
        session['rol'] = user['rol']

        User.update_last_access(user['id'])

        flash(_('Welcome, %(name)s!', name=user['nombre_completo']), 'success')
        return redirect(url_for('dashboard'))

    except Exception as e:
        flash(_('Authentication error: %(error)s', error=str(e)), 'danger')
        return redirect(url_for('auth.login'))


@auth_bp.route('/google')
def google_login():
    """Iniciar sesión con Google"""
    # Verificar que las credenciales estén configuradas
    if not current_app.config['GOOGLE_CLIENT_ID'] or not current_app.config['GOOGLE_CLIENT_SECRET']:
        flash(_('Google authentication is not configured'), 'danger')
        return redirect(url_for('auth.login'))

    # Generar state para CSRF protection
    state = secrets.token_urlsafe(32)
    session['oauth_state'] = state

    # Crear configuración del cliente OAuth
    client_config = {
        "web": {
            "client_id": current_app.config['GOOGLE_CLIENT_ID'],
            "client_secret": current_app.config['GOOGLE_CLIENT_SECRET'],
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [current_app.config['GOOGLE_REDIRECT_URI']]
        }
    }

    # Crear flow de OAuth
    flow = Flow.from_client_config(
        client_config=client_config,
        scopes=current_app.config['GOOGLE_SCOPE'],
        redirect_uri=current_app.config['GOOGLE_REDIRECT_URI']
    )

    # Generar URL de autorización
    auth_url, _state = flow.authorization_url(
        prompt='consent',
        state=state
    )

    return redirect(auth_url)


@auth_bp.route('/google/callback')
def google_callback():
    """Callback de Google OAuth"""
    # Verificar state para CSRF protection
    if request.args.get('state') != session.get('oauth_state'):
        flash(_('Authentication error: invalid state'), 'danger')
        return redirect(url_for('auth.login'))

    # Limpiar state
    session.pop('oauth_state', None)

    # Verificar si hay error en la respuesta
    if 'error' in request.args:
        error_description = request.args.get('error') or _('Unknown error')
        flash(_('Google authentication error: %(error_description)s', error_description=error_description), 'danger')
        return redirect(url_for('auth.login'))

    # Crear configuración del cliente OAuth
    client_config = {
        "web": {
            "client_id": current_app.config['GOOGLE_CLIENT_ID'],
            "client_secret": current_app.config['GOOGLE_CLIENT_SECRET'],
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [current_app.config['GOOGLE_REDIRECT_URI']]
        }
    }

    # Crear flow de OAuth
    flow = Flow.from_client_config(
        client_config=client_config,
        scopes=current_app.config['GOOGLE_SCOPE'],
        redirect_uri=current_app.config['GOOGLE_REDIRECT_URI']
    )

    try:
        # Intercambiar código por token
        flow.fetch_token(authorization_response=request.url)

        # Obtener credenciales
        credentials = flow.credentials

        # Verificar el ID token
        id_info = id_token.verify_oauth2_token(
            credentials.id_token,
            google_requests.Request(),
            current_app.config['GOOGLE_CLIENT_ID']
        )

        # Obtener información del usuario
        oauth_id = id_info.get('sub')
        email = id_info.get('email')
        nombre_completo = id_info.get('name', email)
        email_verified = id_info.get('email_verified', False)

        if not oauth_id or not email:
            flash(_('Error: Could not retrieve user information'), 'danger')
            return redirect(url_for('auth.login'))

        if not email_verified:
            flash(_('Error: The Google email address is not verified'), 'danger')
            return redirect(url_for('auth.login'))

        # Buscar usuario existente por OAuth
        user = User.get_by_oauth('google', oauth_id)

        # Si no existe, buscar por email
        if not user:
            user = User.get_by_email(email)
            if user:
                # Usuario existe con el mismo email pero sin OAuth - actualizar o informar
                flash(_('An account with this email address already exists. Please contact the administrator.'), 'warning')
                return redirect(url_for('auth.login'))

        # Si no existe, crear nuevo usuario
        if not user:
            user = User.create_oauth_user(
                email=email,
                nombre_completo=nombre_completo,
                oauth_provider='google',
                oauth_id=oauth_id
            )

            if not user:
                flash(_('Could not create the user account'), 'danger')
                return redirect(url_for('auth.login'))

            flash(_('Account created successfully. Welcome, %(name)s!', name=nombre_completo), 'success')

        # Crear sesión
        session['user_id'] = user['id']
        session['username'] = user['username']
        session['nombre_completo'] = user['nombre_completo']
        session['rol'] = user['rol']

        User.update_last_access(user['id'])

        flash(_('Welcome, %(name)s!', name=user['nombre_completo']), 'success')
        return redirect(url_for('dashboard'))

    except Exception as e:
        flash(_('Authentication error: %(error)s', error=str(e)), 'danger')
        return redirect(url_for('auth.login'))
