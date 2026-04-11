from flask import Flask, render_template, redirect, url_for, request, flash, jsonify, abort, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_socketio import SocketIO, emit, join_room, leave_room
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'mini-telegram-secret-key-2024'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///telegram.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SITE_URL'] = os.environ.get('SITE_URL', 'https://minitelegramuz.pythonanywhere.com').rstrip('/')
app.config['GOOGLE_SITE_VERIFICATION_FILE'] = os.environ.get('GOOGLE_SITE_VERIFICATION_FILE', 'google4f0ffe6fbf634ae9.html')
app.config['GOOGLE_SITE_VERIFICATION_META'] = os.environ.get('GOOGLE_SITE_VERIFICATION_META', '').strip()

# Avatar yuklash uchun sozlamalar
app.config['UPLOADED_AVATARS_DEST'] = 'static/avatars'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max

# Flask-Uploads o'rniga oddiy yuklash
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


SEO_DEFAULTS = {
    'site_name': 'MiniTelegramUZ',
    'author': 'MiniTelegramUZ Team',
    'description': (
        "MiniTelegramUZ - Flask va Socket.IO asosida yaratilgan O'zbekcha onlayn chat platformasi. "
        "Real vaqt xabar almashish, private chat, group chat va qulay messenger tajribasi."
    ),
    'keywords': (
        "chat app uzbekistan, online chat python flask, minitelegramuz chat, Ibrohim baxtiyorov project, "
        "uzbek chat app, flask chat application, socketio chat app, realtime messenger uzbekistan, "
        "web chat uz, mini telegram web app, private chat platform, group chat website, "
        "secure online chat, instant messaging app uzbekistan, flask socketio project, "
        "python chat website, social messaging uzbek, telegram clone flask, instagram style chat app, "
        "simple messenger web app, bepul chat ilovasi, ozbekcha chat tizimi, onlayn suhbat platformasi, "
        "tezkor xabar almashish, group messaging app, live chat web app, chat dasturi uzbek tilida, "
        "xavfsiz chat platforma, messenger loyiha python, modern web messenger, user to user chat, "
        "chatroom flask app, pythonanywhere flask app, mini telegram uz"
    ),
    'image': '/static/brand/logo-512.png',
    'robots': 'index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1',
}


SEO_BY_ENDPOINT = {
    'index': {
        'title': "MiniTelegramUZ - O'zbekcha Online Chat App",
        'description': (
            "MiniTelegramUZ - O'zbekistondagi foydalanuvchilar uchun Flask asosida yaratilgan tezkor online chat platformasi."
        ),
        'keywords': (
            "chat app uzbekistan, minitelegramuz chat, online chat python flask, realtime chat uzbek, "
            "flask messenger project, web chat uzbekistan"
        ),
        'changefreq': 'daily',
        'priority': '1.0',
    },
    'login': {
        'title': "Kirish - MiniTelegramUZ",
        'description': "MiniTelegramUZ akkauntingizga kiring va real vaqt chatdan foydalanishni boshlang.",
        'keywords': "login chat app, minitelegramuz kirish, flask authentication chat, online messenger login",
        'robots': 'noindex, follow',
    },
    'register': {
        'title': "Ro'yxatdan o'tish - MiniTelegramUZ",
        'description': "MiniTelegramUZ platformasida ro'yxatdan o'ting va O'zbekcha chat xizmatidan foydalaning.",
        'keywords': "register chat app, chat app signup uzbekistan, minitelegramuz royxatdan otish, flask user registration",
        'robots': 'noindex, follow',
    },
    'chat': {
        'title': "Chat Dashboard - MiniTelegramUZ",
        'description': "MiniTelegramUZ chat oynasi: private chat va group chat uchun tezkor realtime muloqot.",
        'keywords': "private chat dashboard, group chat realtime, socketio messenger, flask chat panel",
        'robots': 'noindex, nofollow',
    },
}


def absolute_url(path=''):
    base_url = app.config.get('SITE_URL') or request.url_root.rstrip('/')
    if not path:
        return base_url
    return f"{base_url}{path}"


@app.context_processor
def inject_seo_defaults():
    endpoint = request.endpoint
    endpoint_data = SEO_BY_ENDPOINT.get(endpoint, {})
    title = endpoint_data.get('title', SEO_DEFAULTS['site_name'])
    description = endpoint_data.get('description', SEO_DEFAULTS['description'])
    keywords = endpoint_data.get('keywords', SEO_DEFAULTS['keywords'])
    robots = endpoint_data.get('robots', SEO_DEFAULTS['robots'])
    canonical_url = absolute_url(request.path)
    og_image = endpoint_data.get('image', SEO_DEFAULTS['image'])
    if og_image.startswith('/'):
        og_image = absolute_url(og_image)

    schema_data = {
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": SEO_DEFAULTS['site_name'],
        "url": absolute_url('/'),
        "description": SEO_DEFAULTS['description'],
        "logo": absolute_url('/static/brand/logo-512.png'),
        "author": {
            "@type": "Person",
            "name": SEO_DEFAULTS['author'],
        },
        "inLanguage": "uz-UZ",
    }

    return {
        'site_name': SEO_DEFAULTS['site_name'],
        'seo_title': title,
        'seo_description': description,
        'seo_keywords': keywords,
        'seo_robots': robots,
        'seo_author': SEO_DEFAULTS['author'],
        'seo_canonical': canonical_url,
        'seo_og_image': og_image,
        'seo_schema_data': schema_data,
        'google_site_verification_meta': app.config.get('GOOGLE_SITE_VERIFICATION_META', ''),
    }


NON_INDEXABLE_ENDPOINTS = {
    'chat',
    'get_messages',
    'get_group_messages',
    'create_group',
    'update_avatar',
}


@app.after_request
def apply_seo_headers(response):
    endpoint = request.endpoint
    if endpoint in NON_INDEXABLE_ENDPOINTS:
        response.headers['X-Robots-Tag'] = 'noindex, nofollow, noarchive'
    elif endpoint in {'login', 'register'}:
        response.headers['X-Robots-Tag'] = 'noindex, follow'
    return response

db = SQLAlchemy(app)
socketio = SocketIO(app, cors_allowed_origins="*")
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# Avatar papkasini yaratish
os.makedirs(app.config['UPLOADED_AVATARS_DEST'], exist_ok=True)

# Foydalanuvchi modeli
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    avatar = db.Column(db.String(200), default='default.png')
    status = db.Column(db.String(20), default='online')
    last_seen = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Munosabatlar
    sent_messages = db.relationship('Message', foreign_keys='Message.sender_id', backref='sender', lazy=True)
    received_messages = db.relationship('Message', foreign_keys='Message.receiver_id', backref='receiver', lazy=True)
    groups_created = db.relationship('Group', backref='creator', lazy=True)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def avatar_url(self):
        return url_for('static', filename=f'avatars/{self.avatar}')

# Xabar modeli
class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    receiver_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    file_url = db.Column(db.String(200))
    
    def to_dict(self):
        sender = User.query.get(self.sender_id)
        receiver = User.query.get(self.receiver_id)
        return {
            'id': self.id,
            'content': self.content,
            'timestamp': self.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
            'sender_id': self.sender_id,
            'sender_name': sender.username if sender else 'Unknown',
            'sender_avatar': sender.avatar_url() if sender else url_for('static', filename='avatars/default.png'),
            'receiver_id': self.receiver_id,
            'receiver_name': receiver.username if receiver else 'Unknown',
            'is_read': self.is_read,
            'file_url': self.file_url
        }

# Guruh modeli
class Group(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    avatar = db.Column(db.String(200), default='group.png')
    
    def avatar_url(self):
        return url_for('static', filename=f'avatars/{self.avatar}')

# Guruh a'zolari
class GroupMember(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    group_id = db.Column(db.Integer, db.ForeignKey('group.id'), nullable=False)
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)
    role = db.Column(db.String(20), default='member')
    
    user = db.relationship('User', backref='group_memberships')
    group = db.relationship('Group', backref='members')

# Guruh xabarlari
class GroupMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    group_id = db.Column(db.Integer, db.ForeignKey('group.id'), nullable=False)
    file_url = db.Column(db.String(200))
    
    def to_dict(self):
        user = User.query.get(self.user_id)
        return {
            'id': self.id,
            'content': self.content,
            'timestamp': self.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
            'user_id': self.user_id,
            'username': user.username if user else 'Unknown',
            'user_avatar': user.avatar_url() if user else url_for('static', filename='avatars/default.png'),
            'group_id': self.group_id,
            'file_url': self.file_url
        }

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Ma'lumotlar bazasini yaratish
with app.app_context():
    db.create_all()
    
    # Test ma'lumotlari
    if User.query.count() == 0:
        users = [
            ('test', 'test@test.com', 'test123'),
            ('ali', 'ali@test.com', 'ali123'),
            ('ibrohim', 'ibrohim@test.com', 'ibrohim123')
        ]
        for username, email, password in users:
            user = User(username=username, email=email)
            user.set_password(password)
            db.session.add(user)
        db.session.commit()

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/favicon.ico')
def favicon():
    return send_from_directory('static/brand', 'favicon.ico')

@app.route('/google4f0ffe6fbf634ae9.html')
def google_verification():
    return send_from_directory('static', app.config['GOOGLE_SITE_VERIFICATION_FILE'])
@app.route('/robots.txt')
def robots_txt():
    robots_content = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /chat\n"
        "Disallow: /logout\n"
        "Disallow: /create_group\n"
        "Disallow: /update_avatar\n"
        "Disallow: /get_messages/\n"
        "Disallow: /get_group_messages/\n"
        f"Sitemap: {absolute_url('/sitemap.xml')}\n"
    )
    return app.response_class(robots_content, mimetype='text/plain')


@app.route('/sitemap.xml')
def sitemap_xml():
    now = datetime.utcnow().date().isoformat()
    public_endpoints = ['index']
    urls = []

    for endpoint in public_endpoints:
        endpoint_data = SEO_BY_ENDPOINT.get(endpoint, {})
        url = absolute_url(url_for(endpoint))
        urls.append({
            'loc': url,
            'lastmod': now,
            'changefreq': endpoint_data.get('changefreq', 'weekly'),
            'priority': endpoint_data.get('priority', '0.8')
        })

    xml = render_template('sitemap.xml', urls=urls)
    return app.response_class(xml, mimetype='application/xml')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        
        # Avatar yuklash
        avatar_filename = 'default.png'
        if 'avatar' in request.files:
            file = request.files['avatar']
            if file and file.filename and allowed_file(file.filename):
                # Fayl nomini xavfsiz qilish
                filename = secure_filename(f"{username}_{file.filename}")
                # Faylni saqlash
                file.save(os.path.join(app.config['UPLOADED_AVATARS_DEST'], filename))
                avatar_filename = filename
        
        if User.query.filter_by(username=username).first():
            flash('Bu username allaqachon mavjud')
            return redirect(url_for('register'))
        
        if User.query.filter_by(email=email).first():
            flash('Bu email allaqachon mavjud')
            return redirect(url_for('register'))
        
        user = User(
            username=username, 
            email=email,
            avatar=avatar_filename
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        flash('Muvaffaqiyatli ro\'yxatdan o\'tdingiz!')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            user.status = 'online'
            user.last_seen = datetime.utcnow()
            db.session.commit()
            return redirect(url_for('chat'))
        
        flash('Username yoki parol noto\'g\'ri')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    current_user.status = 'offline'
    current_user.last_seen = datetime.utcnow()
    db.session.commit()
    logout_user()
    return redirect(url_for('index'))

@app.route('/chat')
@login_required
def chat():
    users = User.query.filter(User.id != current_user.id).all()
    groups = Group.query.join(GroupMember).filter(GroupMember.user_id == current_user.id).all()
    return render_template('chat.html', users=users, groups=groups)

@app.route('/get_messages/<int:user_id>')
@login_required
def get_messages(user_id):
    messages = Message.query.filter(
        ((Message.sender_id == current_user.id) & (Message.receiver_id == user_id)) |
        ((Message.sender_id == user_id) & (Message.receiver_id == current_user.id))
    ).order_by(Message.timestamp).all()
    
    for msg in messages:
        if msg.receiver_id == current_user.id and not msg.is_read:
            msg.is_read = True
    
    db.session.commit()
    return jsonify([msg.to_dict() for msg in messages])

@app.route('/get_group_messages/<int:group_id>')
@login_required
def get_group_messages(group_id):
    messages = GroupMessage.query.filter_by(group_id=group_id).order_by(GroupMessage.timestamp).all()
    return jsonify([msg.to_dict() for msg in messages])

@app.route('/create_group', methods=['POST'])
@login_required
def create_group():
    group_name = request.form.get('group_name')
    
    if not group_name:
        return jsonify({'error': 'Guruh nomi kiritilmagan'}), 400
    
    group = Group(name=group_name, created_by=current_user.id)
    db.session.add(group)
    db.session.flush()
    
    member = GroupMember(user_id=current_user.id, group_id=group.id, role='admin')
    db.session.add(member)
    db.session.commit()
    
    return jsonify({'success': True, 'group_id': group.id, 'group_name': group.name})

@app.route('/update_avatar', methods=['POST'])
@login_required
def update_avatar():
    if 'avatar' not in request.files:
        return jsonify({'error': 'Fayl yuklanmadi'}), 400
    
    file = request.files['avatar']
    if file.filename == '':
        return jsonify({'error': 'Fayl tanlanmadi'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': 'Faqat rasm fayllari yuklash mumkin (png, jpg, jpeg, gif)'}), 400
    
    # Eski avatarni o'chirish (default bo'lmasa)
    if current_user.avatar != 'default.png':
        old_avatar_path = os.path.join(app.config['UPLOADED_AVATARS_DEST'], current_user.avatar)
        if os.path.exists(old_avatar_path):
            os.remove(old_avatar_path)
    
    # Yangi avatarni saqlash
    filename = secure_filename(f"{current_user.username}_{file.filename}")
    file.save(os.path.join(app.config['UPLOADED_AVATARS_DEST'], filename))
    
    current_user.avatar = filename
    db.session.commit()
    
    return jsonify({
        'success': True, 
        'avatar_url': current_user.avatar_url()
    })

# WebSocket event handlers
@socketio.on('connect')
def handle_connect():
    if current_user.is_authenticated:
        current_user.status = 'online'
        current_user.last_seen = datetime.utcnow()
        db.session.commit()

@socketio.on('disconnect')
def handle_disconnect():
    if current_user.is_authenticated:
        current_user.status = 'offline'
        current_user.last_seen = datetime.utcnow()
        db.session.commit()

@socketio.on('join')
def handle_join():
    if current_user.is_authenticated:
        join_room(f"user_{current_user.id}")
        
        memberships = GroupMember.query.filter_by(user_id=current_user.id).all()
        for m in memberships:
            join_room(f"group_{m.group_id}")

@socketio.on('send_message')
def handle_message(data):
    if not current_user.is_authenticated:
        return
    
    content = data.get('content', '').strip()
    receiver_id = data.get('receiver_id')
    
    if not content or not receiver_id:
        return
    
    msg = Message(
        content=content,
        sender_id=current_user.id,
        receiver_id=receiver_id
    )
    db.session.add(msg)
    db.session.commit()
    
    message_data = {
        'id': msg.id,
        'content': content,
        'sender_id': current_user.id,
        'sender_name': current_user.username,
        'sender_avatar': current_user.avatar_url(),
        'receiver_id': receiver_id,
        'timestamp': msg.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
        'is_read': False
    }
    
    # Qabul qiluvchiga yuborish
    emit('new_message', message_data, room=f"user_{receiver_id}")

@socketio.on('send_group_message')
def handle_group_message(data):
    if not current_user.is_authenticated:
        return
    
    content = data.get('content', '').strip()
    group_id = data.get('group_id')
    
    if not content or not group_id:
        return
    
    member = GroupMember.query.filter_by(user_id=current_user.id, group_id=group_id).first()
    if not member:
        return
    
    msg = GroupMessage(
        content=content,
        user_id=current_user.id,
        group_id=group_id
    )
    db.session.add(msg)
    db.session.commit()
    
    message_data = {
        'id': msg.id,
        'content': content,
        'user_id': current_user.id,
        'username': current_user.username,
        'user_avatar': current_user.avatar_url(),
        'group_id': group_id,
        'timestamp': msg.timestamp.strftime('%Y-%m-%d %H:%M:%S')
    }
    
    # Guruhdagi hammaga yuborish
    emit('new_group_message', message_data, room=f"group_{group_id}")

@socketio.on('typing')
def handle_typing(data):
    if not current_user.is_authenticated:
        return
    
    receiver_id = data.get('receiver_id')
    is_typing = data.get('is_typing', True)
    
    if receiver_id:
        emit('user_typing', {
            'user_id': current_user.id,
            'username': current_user.username,
            'is_typing': is_typing
        }, room=f"user_{receiver_id}")

if __name__ == '__main__':
    socketio.run(app, debug=True, port=5000)
