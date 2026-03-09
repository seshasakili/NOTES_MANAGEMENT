from itsdangerous import URLSafeTimedSerializer
from flask import current_app, url_for
from flask_mail import Message
from app import mail   # works if mail is defined in app.py


def generate_reset_token(email):
    serializer = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    return serializer.dumps(email, salt='password-reset')


def send_reset_email(email):
    token = generate_reset_token(email)

    reset_url = url_for(
        'reset_password',
        token=token,
        _external=True
    )

    msg = Message(
        subject="Password Reset Request",
        recipients=[email],
        body=f"""Hello,

Click the link below to reset your password:
{reset_url}

If you didn’t request this, ignore this email.
"""
    )

    mail.send(msg)
