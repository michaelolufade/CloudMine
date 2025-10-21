import logging
import os
from datetime import datetime, timedelta, timezone
import subprocess

import bcrypt
import jwt
import magic
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, send_from_directory
from flask_cors import CORS
from werkzeug.utils import secure_filename

from classes import CloudMineUser, InviteStatus
from db import Database

# Load environment variables from .env file
load_dotenv()

# --- Flask App Setup ---
app = Flask(__name__)
app.logger.setLevel(logging.INFO)
CORS(app)

db = Database()

# --- Configuration ---
FILE_ROOT = os.getenv('CLOUD_MINE_DIR')
ACCESS_TOKEN = os.getenv('ACCESS_TOKEN')
MAX_FILE_SIZE = 1024 * 1024 * 1024 * 5  # 5 GB limit
SECRET_KEY = os.getenv('SECRET_KEY')

# Sanity check
if not os.path.isdir(FILE_ROOT):
    raise FileNotFoundError(
        f"Configured root directory not found: {FILE_ROOT}")


# --- Helper Functions ---
def error_response(message, code=400):
    """
    Standardized error response.
    :param message: Error message string
    :param code: HTTP status code
    :return: Flask response object with JSON error message
    """
    return jsonify({"error": message}), code


# Create a JWT token
def create_token(user_id):
    """
    Create a JWT token with user_id and expiration.
    :param user_id: Unique identifier for the user
    :return: Encoded JWT token as a string
    """
    payload = {
        'user_id': user_id,
        'exp': datetime.now(tz=timezone.utc) + timedelta(hours=1),
        'iat': datetime.now(tz=timezone.utc),  # Issued at
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm='HS256')
    return token


# Decode and verify a token
def verify_token(token):
    """
    Verify and decode a JWT token.
    :param token: JWT token string
    :return: Decoded payload if valid, error message string if invalid
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
        return payload
    except jwt.ExpiredSignatureError:
        return 'Token expired ❌'
    except jwt.InvalidTokenError:
        return 'Invalid token ❌'


class Server:
    """
    Flask-based file server with authentication and file management APIs.
    1. Authentication: /api/authenticate
    2. File Browsing: /api/browse
    3. File Downloading: /api/download
    4. File Uploading: /api/upload
    5. Folder Creation: /api/create-folder
    6. User Registration: /api/register
    """
    def __init__(self, host, port=5000):
        self.host = host
        self.port = port

    def run(self):
        """
        Start the Flask server.
        """
        app.run(host=self.host, port=self.port)

    @app.route('/')
    def index():
        return render_template('index.html')

    @app.route('/api/authenticate', methods=['POST'])
    def authenticate():
        """
        Authenticate user and return a JWT token.
        """
        data = request.get_json()
        username = data.get('username')
        password = data.get('password')
        app.logger.info(f"Authentication attempt for user: {username}")

        message = "Invalid username or password"
        users = db.users
        if username not in users:
            app.logger.warning("username not found")
            return error_response(message, 401)
        stored_hashed_password = users[username]['password']
        if not bcrypt.checkpw(password.encode('utf-8'),
                              stored_hashed_password.encode('utf-8')):
            app.logger.warning("password incorrect")
            return error_response(message, 401)
        token = create_token(username)
        return jsonify({"token": token,
                        "message": "Authentication successful"}), 201

    @app.route('/api/create-folder', methods=['POST'])
    def create_folder():
        """
        Create an empty directory onto the server
        """
        auth_error = validate_token()
        if auth_error:
            return auth_error


        full_path = safe_requested_dir(request, "body")
        if type(full_path) == tuple:
            return full_path



        folder_name = request.get_json().get('folder_name', '')
        if not folder_name:
            return error_response("Folder name is required", 400)

        app.logger.info(f"Create folder request at path: {full_path} "
                        f"with name: {folder_name}")
        new_folder_path = safe_path_join(full_path, secure_filename(folder_name))
        create_error = _create_new_folder(new_folder_path)
        if create_error:
            return create_error
        return jsonify(
            {"message": f"Folder '{folder_name}' created successfully.",
             "success": "Success"}), 201

    @app.route('/api/browse', methods=['GET'])
    def browse_files():
        """
        Browse files and directories
        """
        auth_error = validate_token()
        if auth_error:
            return auth_error

        # ... (path logic)
        user_base_dir = safe_path_join(FILE_ROOT,
                                       request.args.get('username', ""))
        full_path = safe_path_join(user_base_dir, request.args.get('path', ''))
        app.logger.info(full_path)
        if full_path is None or not os.path.isdir(full_path) \
            or os.path.commonpath([full_path, user_base_dir]) != user_base_dir:
            return error_response("Invalid directory path", 419)

        items = []

        # 1. Reads the directory contents
        for item_name in os.listdir(full_path):
            item_path = os.path.join(full_path, item_name)
            stat = os.stat(item_path)

            # 2. Creates a list of file metadata objects
            items.append({
                "name": item_name,
                "type": "folder" if os.path.isdir(item_path) else "file",
                "size": stat.st_size,
                "modified": stat.st_mtime
            })

        # 3. Sends the data as JSON
        return jsonify(items)

    @app.route('/api/download', methods=['GET', 'POST'])
    def download_file():
        """
        Download files from the server
        """
        auth_error = validate_token()
        if auth_error:
            return auth_error

        full_path = safe_requested_dir(request, "args")
        if type(full_path) == tuple:
            return full_path

        attachment = request.args.get("attachment").lower() == 'true'

        # Use Flask's safe sending mechanism
        directory = os.path.dirname(full_path)
        filename = os.path.basename(full_path)

        mime_type = magic.from_file(full_path, mime=True)
        print(f"mimetype is {mime_type}")
        MEDIA_MIME_TYPES = {
            'image/png',
            'image/jpeg',
            'image/gif',
            'image/webp',
            'image/svg+xml',
            'image/x-adobe-dng',
            'image/x-dng',
            'image/tiff',
            'video/mp4',
            'video/webm',
            'video/ogg',
            'video/quicktime',
            'audio/mpeg',
            'audio/ogg',
            'audio/wav',
            'application/pdf',
            'image/x-canon-cr2'
        }

        if not mime_type or mime_type not in MEDIA_MIME_TYPES:
            app.logger.info(f"Mime type is {mime_type}, "
                            "defaulting to text/plain")
            mime_type = 'text/plain'

        response = send_from_directory(directory,
                                       secure_filename(filename),
                                       mimetype=mime_type,
                                       as_attachment=attachment)
        return response

    @app.route('/api/upload', methods=['POST'])
    def upload_file():
        """
        Upload files to the server
        """
        auth_error = validate_token()
        if auth_error:
            return auth_error

        # Checks if the post request has the file part
        if 'file' not in request.files:
            return error_response("No file part in the request")

        file = request.files['file']

        # Sanitize the filename and destination path
        if not file.filename:
            return error_response("No selected file")
        safe_filename = secure_filename(file.filename)

        full_dest_dir = safe_requested_dir(request, "form")
        if type(full_dest_dir) == dict:
            return full_dest_dir

        final_path = os.path.join(full_dest_dir, safe_filename)
        app.logger.info("final path")
        app.logger.info(final_path)

        try:
            if request.content_length > MAX_FILE_SIZE:
                return error_response(
                    "File size exceeds the maximum limit", 413)
            # Writes the file stream to the server's disk
            file.save(final_path)
            return jsonify({"message": f"File '{safe_filename}' "
                            "uploaded successfully.",
                            "success": "Success"}), 201
        except Exception as e:
            return error_response(f"Failed to upload file: {str(e)}", 500)

    @app.route('/api/register', methods=['POST'])
    def register_user():
        """
        Register new users
        """
        db.load_db()
        data = request.get_json()
        invite_code = data.get('inviteCode')
        username = data.get('username').lower()
        password = data.get('password')
        email = data.get('email').lower()

        if not username or not password or not email or not invite_code:
            return error_response(
                "Username, password, email and the invite code are required",
                400)

        stored_token = db.invites.get(email)
        if not is_valid_invite_code(stored_token, invite_code):
            return error_response(
                ("The provided code does not exist in our record! "
                 "Please contact Admin."), 404)

        app.logger.info("Attempting to register user")
        app.logger.info(f"Registered new user: {username}")

        if username in db.users:
            return error_response(
                "Username has been taken, please try another", 400)
        if email in db.emails:
            return error_response(
                "Email has been used, please try another", 400)

        hashed_password = bcrypt.hashpw(password.encode('utf-8'),
                                        bcrypt.gensalt())
        user = CloudMineUser(
            username=username,
            email=email,
            hashed_password=hashed_password.decode('utf-8')
        )

        # Create new user directory
        user_base_path = safe_path_join(FILE_ROOT, username)
        create_error = _create_new_folder(user_base_path)
        if create_error:
            return create_error


        db.add_user(user)
        stored_token["status"] = InviteStatus.USED



        db.save()
        return jsonify({"success":
                        f"Successfully registered User {username}"}), 201


def safe_requested_dir(request, _type):
    if _type == "args":
        request_prop = request.args
    elif _type == "form":
        request_prop = request.form
    else:
        request_prop = request.get_json()
    username = request_prop.get('username')
    destination_path = request_prop.get('path', '/')
    user_base_dir = safe_path_join(FILE_ROOT, username)
    full_dest_dir = safe_path_join(user_base_dir, destination_path)
    if full_dest_dir is None or not os.path.exists(full_dest_dir) \
        or os.path.commonpath([full_dest_dir, user_base_dir]) != user_base_dir:
        return error_response("Invalid directory path", 419)
    else:
        return full_dest_dir



def _create_new_folder(folder_path):
    if os.path.commonpath([folder_path, FILE_ROOT]) != FILE_ROOT:
        return error_response({"error": "User registration failed"}, 419)

    try:
        # try to create the directory directly (preferred)
        os.makedirs(folder_path, exist_ok=False)
    except FileExistsError as err:
        app.logger.info(str(err))
        return error_response("Directory already exists", 409)
    except PermissionError:
        # fallback: attempt to create with sudo
        try:
            subprocess.run(["sudo", "mkdir", "-m", "755", folder_path], check=True)
        except subprocess.CalledProcessError:
            return error_response({"error": "User registration failed"}, 419)
    except OSError:
        # catch other filesystem-related errors
        return error_response("User registration failed", 419)


def is_valid_invite_code(stored_token, code):
    if not stored_token:
        return False
    token = stored_token.get("code").upper()
    status = stored_token.get("status")
    expiration = datetime.strptime(
        stored_token.get("expiration"),
        "%m/%d/%y %I:%M:%S %p %Z").replace(tzinfo=timezone.utc)
    if token != code.upper() or status == InviteStatus.USED or \
            expiration <= datetime.now(tz=timezone.utc):
        app.logger.info("invalid token")
        return False
    return True


def validate_token():
    auth_header = request.headers.get('Authorization-Token') or \
        request.form.get('Authorization-Token')
    if not auth_header:
        return error_response("Missing Authorization-Token header", 401)
    token = auth_header.split(" ")[-1]  # Expecting format "Bearer <token>"
    verification_result = verify_token(token)
    if isinstance(verification_result, str):
        return error_response(verification_result, 401)
    return None  # Token is valid


def safe_path_join(base, requested_path):
    # 1. Sanitize the path for common traversal attempts
    sanitized_path = os.path.normpath(requested_path).lstrip('/')
    full_path = os.path.join(base, sanitized_path)

    # CRITICAL: Check if the resulting path is still INSIDE the root
    if not os.path.commonpath([base, full_path]) == base:
        return None  # Path traversal attempt detected

    return full_path


if __name__ == '__main__':
    app.debug = True
    server = Server(host="0.0.0.0")
    server.run()
