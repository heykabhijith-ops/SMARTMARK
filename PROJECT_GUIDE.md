# SmartMark Project Guide

## Overview

SmartMark is a Django attendance platform for:

- teachers
- students
- one admin superuser through Django admin

The public site is only for teacher and student accounts.
The admin uses `/admin/`.

The current project includes:

- role-first signup
- ID-based login
- QR-based attendance
- automatic network IP capture
- leave management
- PDF and Excel attendance export
- QR JPG export
- Ganache + Web3.py blockchain audit logging

## Roles

### Admin

The admin is only the Django superuser.
The admin does not use the teacher/student website flow.

The admin can manage:

- users
- sessions
- attendance records
- leave requests
- blockchain audit logs
- system health
- blockchain deployment from `/admin/system-health/`

Important:

- passwords are hashed
- plaintext passwords are not visible in Django admin

### Teacher

Teachers can:

- sign up as teacher
- sign in with teacher ID and password
- create sessions
- generate QR-based attendance
- share QR images
- export attendance PDF and Excel
- review leave requests
- see their own teaching streak

### Student

Students can:

- sign up as student
- sign in with student ID and password
- scan or upload QR
- mark attendance
- view attendance history
- submit leave applications
- see their attendance streak

## Current Workflow

### Signup

1. User opens `Create Account`
2. User selects role first
3. The form shows role-specific fields
4. User completes signup

### Teacher session flow

1. Teacher creates a session
2. SmartMark captures the teacher network IP automatically
3. SmartMark builds a signed QR payload
4. SmartMark generates the QR image
5. Teacher can download the QR as JPG
6. Teacher can export session attendance as PDF or Excel

### Student attendance flow

1. Student opens the attendance page
2. Student scans the QR or uploads the QR image
3. SmartMark validates:
   - QR signature
   - session identity
   - expiry
   - late window
   - network IP
4. SmartMark records attendance
5. Blockchain audit logging can store the event

### Leave flow

1. Student submits a leave application
2. Teacher reviews the request
3. Teacher approves or rejects the request

## Streaks

### Student streak

Student streak is the number of consecutive eligible sessions attended.

### Teacher streak

Teacher streak is the number of consecutive teaching days with created sessions.

## Blockchain

The blockchain integration uses:

- Ganache
- Web3.py
- `contracts/AttendanceRegistry.sol`

The admin can deploy the contract directly from:

- `/admin/system-health/`

Inputs required:

1. provider URI
2. wallet address
3. private key

Deployment result:

1. contract is compiled
2. contract is deployed
3. `.env` is updated
4. SmartMark starts using the new contract address

## Project Structure

### `accounts/`

- custom user model
- signup/login forms
- authentication backend
- profile and auth views

### `attendance/`

- attendance record model
- QR scan/upload attendance flow
- attendance validation service

### `sessions_app/`

- session model
- QR payload generation
- QR image generation
- session detail and exports

### `leave_management/`

- leave application model
- student leave submission
- teacher leave review

### `blockchain/`

- blockchain audit log model
- Ganache/Web3.py integration
- contract deployment helpers

### `core/`

- dashboards
- metrics
- teacher/student streak logic
- admin system health view

### `templates/`

- public website templates
- teacher pages
- student pages
- admin custom templates

### `static/`

- CSS
- JavaScript
- image assets

## Main Admin Pages

- `/admin/`
- `/admin/system-health/`

## Best Starting Points

1. `README.md`
2. `WINDOWS_SETUP.md`
3. `PROJECT_GUIDE.md`
4. `accounts/models.py`
5. `core/services.py`
6. `sessions_app/services.py`
7. `attendance/services.py`
8. `blockchain/services.py`
