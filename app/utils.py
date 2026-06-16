import os
import uuid
from functools import wraps

from flask import current_app, abort
from flask_login import current_user
from werkzeug.utils import secure_filename

ALLOWED_IMAGE_EXT = {"png", "jpg", "jpeg", "gif", "webp"}


def role_required(*roles):
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                abort(401)
            if current_user.role not in roles and current_user.role != "admin":
                abort(403)
            return view_func(*args, **kwargs)
        return wrapped
    return decorator


def save_uploaded_photo(file_storage, subfolder=""):
    """Save an uploaded image and return the relative path stored under static/uploads."""
    if not file_storage or file_storage.filename == "":
        return None
    filename = secure_filename(file_storage.filename)
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_IMAGE_EXT:
        return None
    unique_name = f"{uuid.uuid4().hex}.{ext}"
    folder = os.path.join(current_app.config["UPLOAD_FOLDER"], subfolder)
    os.makedirs(folder, exist_ok=True)
    file_storage.save(os.path.join(folder, unique_name))
    rel_path = f"{subfolder}/{unique_name}" if subfolder else unique_name
    return rel_path


def save_signature_data_url(data_url, subfolder="signatures"):
    """Decode a base64 data URL (from the signature pad) and save it as a PNG."""
    if not data_url or "," not in data_url:
        return None
    import base64
    header, encoded = data_url.split(",", 1)
    folder = os.path.join(current_app.config["UPLOAD_FOLDER"], subfolder)
    os.makedirs(folder, exist_ok=True)
    unique_name = f"{uuid.uuid4().hex}.png"
    path = os.path.join(folder, unique_name)
    with open(path, "wb") as f:
        f.write(base64.b64decode(encoded))
    return f"{subfolder}/{unique_name}"
