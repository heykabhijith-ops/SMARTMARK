# SmartMark

SmartMark is a Django attendance system for teachers and students that combines:

- role-based sign-in and sign-up
- QR-based session attendance
- server-trusted network IP validation
- SQLite for local development
- Ganache/Web3.py blockchain logging
- attendance exports to PDF and Excel
- QR export to JPG
- leave application workflows
- password reset and email notifications
- admin-only one-click contract deployment

## Stack

- Python 3
- Django 6
- SQLite
- Web3.py
- Ganache

## Main workflow

1. Teachers and students create accounts with their role.
2. Teachers log in using `teacher_id`.
3. Students log in using `student_id`.
4. Teachers create a session with room, duration, date, time, QR expiry, and late limit.
5. SmartMark signs the payload and generates a QR code.
6. Teachers can download the QR as JPG or share it with students.
7. Students scan or upload the QR code.
8. Attendance is accepted only when the QR is signed, not expired, and the server-observed IP matches the stored session IP.
9. Blockchain audit events are written through Ganache/Web3.py when configured.

## Local setup

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## Email setup

By default, emails are printed to the console. To use SMTP, update `.env`:

```env
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=your-email@example.com
EMAIL_HOST_PASSWORD=your-password
EMAIL_USE_TLS=True
DEFAULT_FROM_EMAIL=smartmark@example.com
```

## Ganache setup

1. Start Ganache on `http://127.0.0.1:7545`.
2. Deploy [AttendanceRegistry.sol](contracts/AttendanceRegistry.sol).
3. Put the deployed contract address in `.env` as `CONTRACT_ADDRESS`.
4. Keep `CONTRACT_ABI_PATH=contracts/AttendanceRegistry.abi.json`.
5. Optionally set `GANACHE_DEFAULT_ACCOUNT` to one of Ganache's unlocked accounts, or deploy through `/admin/system-health/`.

## Important note on WiFi IP matching

This starter now validates against the server-observed client IP, which is much safer than trusting a form field. It still includes a same-subnet fallback for common private IPv4 lab networks. In a real campus deployment, you will usually want to replace this with a stronger network proof such as:

- gateway/public IP validation
- BSSID or access-point fingerprinting
- institution-managed network validation
- device + network attestation
