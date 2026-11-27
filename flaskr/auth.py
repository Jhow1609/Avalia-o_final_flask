import os
import uuid
from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for, current_app
from sqlalchemy import select
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from flaskr.models import db, User

bp = Blueprint('auth', __name__, url_prefix='/auth')

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
AVATAR_OPTIONS = [
    {'value': 'avatars/avatar_blue.svg', 'label': 'Azul'},
    {'value': 'avatars/avatar_green.svg', 'label': 'Verde'},
    {'value': 'avatars/avatar_purple.svg', 'label': 'Roxo'},
    {'value': 'avatars/avatar_orange.svg', 'label': 'Laranja'},
]


def allowed_file(filename: str) -> bool:
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@bp.route('/register', methods=('GET', 'POST'))
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        avatar_file = request.files.get('avatar')
        avatar_choice = request.form.get('avatar_choice', AVATAR_OPTIONS[0]['value'])
        error = None

        if not username:
            error = 'E-mail é obrigatório.'
        elif '@' not in username:
            error = 'Informe um endereço de e-mail válido.'
        elif not password:
            error = 'Senha é obrigatória.'
        elif avatar_choice not in {option['value'] for option in AVATAR_OPTIONS}:
            error = 'Selecione um avatar válido.'
        elif db.session.execute(
            select(User).where(User.username == username)
        ).scalar_one_or_none():
            error = f'O e-mail {username} já está cadastrado.'

        avatar_filename = avatar_choice
        if error is None and avatar_file and avatar_file.filename:
            raw_filename = avatar_file.filename
            if allowed_file(raw_filename):
                filename = secure_filename(raw_filename)
                safe_username = secure_filename(username)
                unique_id = uuid.uuid4().hex[:8]
                stored_filename = f"user_{safe_username}_{unique_id}_{filename}"
                avatar_filename = f"uploads/{stored_filename}"
                avatar_file.save(os.path.join(current_app.config['UPLOAD_FOLDER'], stored_filename))
            else:
                error = 'Formato de avatar inválido. Use PNG, JPG, JPEG, GIF ou WEBP.'

        if error is None:
            new_user = User()
            new_user.username = username
            new_user.password = generate_password_hash(password)
            new_user.avatar = avatar_filename

            db.session.add(new_user)
            db.session.commit()
            flash('Cadastro realizado com sucesso! Faça login.', 'success')
            return redirect(url_for('auth.login'))

        flash(error, 'danger')

    return render_template('auth/register.html', avatar_options=AVATAR_OPTIONS)


@bp.route('/login', methods=('GET', 'POST'))
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        remember_me = request.form.get('remember_me') == 'on'

        user = db.session.execute(
            select(User).where(User.username == username)
        ).scalar_one_or_none()

        if user is not None and check_password_hash(user.password, password):
            session.clear()
            session['user_id'] = user.id
            session.permanent = remember_me
            return redirect(url_for('calculos.painel', pagina='irpf'))

        flash('E-mail ou senha incorretos.', 'danger')

    return render_template('auth/login.html')


@bp.before_app_request
def load_logged_in_user():
    user_id = session.get('user_id')
    if user_id is None:
        g.user = None
    else:
        g.user = db.session.get(User, user_id)


@bp.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('auth.login'))
