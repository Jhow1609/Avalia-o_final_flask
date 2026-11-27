import os
import uuid
from flask import Blueprint, flash, g, redirect, render_template, request, url_for, current_app
from werkzeug.exceptions import abort
from werkzeug.utils import secure_filename
from flaskr.models import db, Post

bp = Blueprint('blog', __name__)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}


def allowed_file(filename: str) -> bool:
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def get_post(id: int, check_author: bool = True) -> Post:
    post = db.session.get(Post, id)
    if post is None:
        abort(404, f"Post id {id} não existe.")
    if check_author and post.author_id != g.user.id:
        abort(403)
    return post


@bp.route('/')
def index():
    posts = Post.query.order_by(Post.created.desc()).all()
    return render_template('blog/index.html', posts=posts)


@bp.route('/create', methods=('GET', 'POST'))
def create():
    if g.user is None:
        return redirect(url_for('auth.login'))

    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        body = request.form.get('body', '').strip()
        image_file = request.files.get('imagem_post')
        error = None

        if not title:
            error = 'Título é obrigatório.'
        elif not body:
            error = 'Texto é obrigatório.'

        imagem_filename = None
        if error is None and image_file and image_file.filename:
            raw_filename = image_file.filename
            if allowed_file(raw_filename):
                filename = secure_filename(raw_filename)
                unique_id = uuid.uuid4().hex[:8]
                imagem_filename = f"post_{g.user.id}_{unique_id}_{filename}"
                image_file.save(os.path.join(current_app.config['UPLOAD_FOLDER'], imagem_filename))
            else:
                error = 'Formato de imagem inválido. Use PNG, JPG, JPEG, GIF ou WEBP.'

        if error is None:
            post = Post()
            post.title = title
            post.body = body
            post.author_id = g.user.id
            post.imagem_post = imagem_filename

            db.session.add(post)
            db.session.commit()
            flash('Post publicado com sucesso!', 'success')
            return redirect(url_for('blog.index'))

        flash(error, 'danger')

    return render_template('blog/create.html')


@bp.route('/<int:id>/update', methods=('GET', 'POST'))
def update(id: int):
    if g.user is None:
        return redirect(url_for('auth.login'))

    post = get_post(id)

    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        body = request.form.get('body', '').strip()
        image_file = request.files.get('imagem_post')
        error = None

        if not title:
            error = 'Título é obrigatório.'
        elif not body:
            error = 'Texto é obrigatório.'

        if error is None and image_file and image_file.filename:
            raw_filename = image_file.filename
            if allowed_file(raw_filename):
                filename = secure_filename(raw_filename)
                unique_id = uuid.uuid4().hex[:8]
                imagem_filename = f"post_{g.user.id}_{unique_id}_{filename}"
                image_file.save(os.path.join(current_app.config['UPLOAD_FOLDER'], imagem_filename))
                post.imagem_post = imagem_filename
            else:
                error = 'Formato de imagem inválido. Use PNG, JPG, JPEG, GIF ou WEBP.'

        if error is None:
            post.title = title
            post.body = body
            db.session.commit()
            flash('Post atualizado com sucesso!', 'success')
            return redirect(url_for('blog.index'))

        flash(error, 'danger')

    return render_template('blog/update.html', post=post)


@bp.route('/<int:id>/delete', methods=('POST',))
def delete(id: int):
    if g.user is None:
        return redirect(url_for('auth.login'))

    post = get_post(id)
    db.session.delete(post)
    db.session.commit()
    flash('Post excluído.', 'info')
    return redirect(url_for('blog.index'))