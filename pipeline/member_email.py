"""Send a bilingual welcome or goodbye email. Called by member-paid.yml.

Env: EVENT (member_paid | member_cancelled), MEMBER_EMAIL, MEMBER_NAME,
     SMTP_USER (your Gmail address), SMTP_APP_PASSWORD (Gmail app password), MEMBERS_URL.
"""
import os
import smtplib
import sys
from email.message import EmailMessage

event = os.environ["EVENT"]
to = os.environ["MEMBER_EMAIL"]
name = (os.environ.get("MEMBER_NAME") or "").split(" ")[0] or "Saathi"
url = os.environ.get("MEMBERS_URL", "")

if event == "member_paid":
    subject = "Welcome to AI Saathi / AI Saathi मा स्वागत छ"
    body = f"""Namaste {name},

Welcome to AI Saathi. Your membership is active.
Your members area: {url}
Every week you get new short lessons, a prompt pack and templates.

नमस्ते {name},

AI Saathi मा स्वागत छ। तपाईंको सदस्यता सुरु भयो।
सदस्य पेज: {url}
हरेक हप्ता नयाँ छोटा पाठ, प्रम्प्ट प्याक र टेम्प्लेट पाउनुहुनेछ।

Reply to this email if you need help. / सहयोग चाहिएमा यो इमेलमा जवाफ दिनुहोस्।
"""
elif event == "member_cancelled":
    subject = "Your AI Saathi membership has ended / सदस्यता समाप्त भयो"
    body = f"""Namaste {name},

Your AI Saathi membership has ended. Thank you for learning with us.
You can rejoin any time: {url}

नमस्ते {name},

तपाईंको AI Saathi सदस्यता समाप्त भयो। हामीसँग सिक्नुभएकोमा धन्यवाद।
जुनसुकै बेला फेरि जोडिन सक्नुहुन्छ: {url}
"""
else:
    sys.exit(f"Unknown event {event}")

msg = EmailMessage()
msg["From"] = f"AI Saathi <{os.environ['SMTP_USER']}>"
msg["To"] = to
msg["Subject"] = subject
msg.set_content(body)

with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
    s.login(os.environ["SMTP_USER"], os.environ["SMTP_APP_PASSWORD"])
    s.send_message(msg)
print(f"Sent {event} email")
