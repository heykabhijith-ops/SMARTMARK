# SmartMark Windows Setup

This guide is the current setup flow for SmartMark on Windows.
It matches the current codebase:

- teacher and student use the website
- admin uses Django admin only
- attendance does not require roster assignment
- blockchain uses Ganache + Web3.py
- contract deployment can be done from Django admin in one click

## 1. Requirements

Install these first:

- Windows 10 or 11
- Python 3.12+
- Git
- Ganache

Optional:

- VS Code

## 2. Open the project

```powershell
cd "C:\Users\Abhi's\Desktop\parent\version five - Copy"
```

## 3. Create and activate the virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\activate
```

If PowerShell blocks activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\activate
```

## 4. Install dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 5. Create `.env`

```powershell
Copy-Item .env.example .env
```

Keep these blockchain defaults unless you want a different Ganache port:

```env
WEB3_PROVIDER_URI=http://127.0.0.1:7545
CONTRACT_ADDRESS=
CONTRACT_ABI_PATH=contracts/AttendanceRegistry.abi.json
GANACHE_DEFAULT_ACCOUNT=
```

## 6. Run migrations

```powershell
python manage.py makemigrations
python manage.py migrate
```

## 7. Create the Django superuser

The project is configured so `createsuperuser` should ask only for:

- username
- password

Run:

```powershell
python manage.py createsuperuser
```

Admin logs in only through:

- [http://127.0.0.1:8000/admin/](http://127.0.0.1:8000/admin/)

## 8. Run the server

```powershell
python manage.py runserver
```

Open:

- [http://127.0.0.1:8000/](http://127.0.0.1:8000/)

## 9. Website flow

### Public website users

Only these roles use the website:

- teacher
- student

### Signup flow

1. Open `Create Account`
2. Choose a role first
3. Enter only the matching role details
4. Submit the form

### Teacher flow

1. Sign in as teacher
2. Create a session
3. SmartMark automatically captures the network IP
4. SmartMark generates the QR code
5. Teacher can download the QR as JPG
6. Teacher can export attendance as PDF and Excel

### Student flow

1. Sign in as student
2. Open `Mark Attendance`
3. Scan the QR or upload the QR image
4. SmartMark validates:
   - signed QR payload
   - session identity
   - expiry
   - late window
   - network IP
5. Attendance is recorded

## 10. Ganache + Web3.py blockchain setup

SmartMark uses:

- Ganache as the blockchain node
- Web3.py in Django
- `AttendanceRegistry.sol` as the contract

### Start Ganache

1. Open Ganache
2. Start a workspace or quickstart chain
3. Confirm the RPC URL is:

```text
http://127.0.0.1:7545
```

### One-click contract deployment from Django admin

This is the easiest method.

1. Log in to Django admin
2. Open:

```text
/admin/system-health/
```

3. In `One-Click Blockchain Deployment`, enter:
   - provider URI
   - wallet address
   - private key
4. Click `Deploy Contract`

What happens automatically:

1. SmartMark compiles `contracts/AttendanceRegistry.sol`
2. SmartMark deploys the contract using Web3.py
3. SmartMark updates `.env`
4. SmartMark starts using the new contract address

The following values are written into `.env`:

- `WEB3_PROVIDER_URI`
- `CONTRACT_ADDRESS`
- `CONTRACT_ABI_PATH`
- `GANACHE_DEFAULT_ACCOUNT`

Security note:

- the private key is used only for that deployment request
- it is not stored in the database
- use Ganache/test wallets only

### Manual connection check

After deployment:

1. Create a teacher session
2. Open session detail
3. Confirm blockchain audit events appear
4. Mark attendance as a student
5. Reopen the session detail page
6. Confirm new audit entries are visible

## 11. Exports

The teacher can export:

- attendance PDF
- attendance Excel
- QR code as JPG

PDF and Excel exports contain attendance records.

## 12. Admin capabilities

The Django admin superuser can manage:

- users
- sessions
- attendance
- leave applications
- blockchain audit logs
- system health

System health page:

- `/admin/system-health/`

## 13. Useful commands

Run server:

```powershell
python manage.py runserver
```

Run checks:

```powershell
python manage.py check
```

Run tests:

```powershell
python manage.py test
```

Create migrations:

```powershell
python manage.py makemigrations
python manage.py migrate
```

## 14. Current expected setup order

1. Activate `.venv`
2. Install requirements
3. Create `.env`
4. Migrate database
5. Run `createsuperuser`
6. Start Ganache
7. Run Django
8. Open `/admin/system-health/`
9. Deploy the blockchain contract
10. Create teacher and student accounts from the website
11. Create a teacher session
12. Share or download the QR
13. Scan as student

At that point, SmartMark is ready for local Windows use.
