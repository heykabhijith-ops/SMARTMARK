# SmartMark Database Documentation

## 1. Overview

This document describes the database used by the SmartMark Django project.

- Database engine: SQLite (`db.sqlite3`)
- Django settings timezone: `Asia/Kolkata`
- Custom auth model: `accounts.User`
- Total tables in the current database snapshot: `14`
- Schema snapshot date: `2026-03-22`
- Latest project changes reflected here:
- `accounts.0006` removed `TeacherStudentAssignment`
- `blockchain.0002` preserved audit logs when parent session/attendance rows are removed
- `sessions_app.0004` added `Session.semester`

### Project apps that persist data

- `accounts`
- `sessions_app`
- `attendance`
- `leave_management`
- `blockchain`
- Django framework tables from `auth`, `admin`, `contenttypes`, and `sessions`

### Important database notes

- The `core` app does not currently define database tables.
- File uploads are stored on disk in `media/`; the database stores only their relative paths.
- Business rules such as role validation, QR verification, late logic, and blockchain fallback behavior are enforced in Django models/services, not only at SQLite level.

## 2. Table Inventory

| Table | Category | Purpose |
| --- | --- | --- |
| `accounts_user` | Custom app | Stores all platform users: admin, teacher, student |
| `sessions_app_session` | Custom app | Stores teacher-created attendance sessions |
| `attendance_attendancerecord` | Custom app | Stores each student attendance event per session |
| `leave_management_leaveapplication` | Custom app | Stores student leave requests and teacher decisions |
| `blockchain_blockchainauditlog` | Custom app | Stores blockchain-related audit events and fallback logs |
| `accounts_user_groups` | Django auth bridge | Links custom users to auth groups |
| `accounts_user_user_permissions` | Django auth bridge | Links custom users to auth permissions |
| `auth_group` | Django auth | Stores role/group bundles for permissions |
| `auth_group_permissions` | Django auth bridge | Links groups to permissions |
| `auth_permission` | Django auth | Stores per-model permissions |
| `django_content_type` | Django framework | Stores app/model registry metadata |
| `django_admin_log` | Django admin | Stores admin CRUD history |
| `django_migrations` | Django framework | Tracks applied migrations |
| `django_session` | Django framework | Stores login/session state |

## 3. Domain Model Summary

At business level, SmartMark revolves around five main entities:

1. Users
2. Sessions
3. Attendance records
4. Leave applications
5. Blockchain audit logs

Supporting auth/system tables provide permissions, admin logging, migration history, and browser session persistence.

## 4. Table-by-Table Schema

### 4.1 `accounts_user`

Purpose: central identity table for teachers, students, and admins.

| Column | Type | Null | Key / Rule | Notes |
| --- | --- | --- | --- | --- |
| `id` | `INTEGER` | No | PK | Auto-increment primary key |
| `password` | `varchar(128)` | No |  | Django password hash |
| `last_login` | `datetime` | Yes |  | Last authenticated login time |
| `is_superuser` | `bool` | No |  | Django superuser flag |
| `username` | `varchar(150)` | No | Unique | Auto-set to teacher/student identifier in `save()` |
| `first_name` | `varchar(150)` | No |  | Inherited Django field |
| `last_name` | `varchar(150)` | No |  | Inherited Django field |
| `is_staff` | `bool` | No |  | Admin-site access flag |
| `is_active` | `bool` | No |  | Account active flag |
| `date_joined` | `datetime` | No |  | Django join timestamp |
| `role` | `varchar(20)` | No |  | Values: `admin`, `teacher`, `student` |
| `full_name` | `varchar(255)` | No |  | Main display name |
| `email` | `varchar(254)` | No | Unique | Email address |
| `phone` | `varchar(20)` | No |  | Contact number |
| `teacher_id` | `varchar(50)` | Yes | Unique | Required for teacher accounts |
| `student_id` | `varchar(50)` | Yes | Unique | Required for student accounts |

Relationships:

- One user can create many sessions as `teacher`
- One user can own many attendance records as `student`
- One user can submit many leave applications as `student`
- One user can review many leave applications as `teacher`
- One user can appear in many blockchain audit logs as `actor`
- One user can belong to many auth groups and permissions through bridge tables

Application-level rules:

- Superusers are forced to `role='admin'`
- Teachers must have `teacher_id`
- Students must have `student_id`
- Teacher accounts clear `student_id`
- Student accounts clear `teacher_id`

### 4.3 `sessions_app_session`

Purpose: stores attendance sessions created by teachers.

| Column | Type | Null | Key / Rule | Notes |
| --- | --- | --- | --- | --- |
| `id` | `INTEGER` | No | PK | Auto-increment primary key |
| `name` | `varchar(255)` | No |  | Session title |
| `session_code` | `varchar(20)` | No | Unique | Auto-generated like `SM-XXXXXXXX` |
| `room` | `varchar(100)` | No |  | Room/lab reference |
| `duration_minutes` | `integer unsigned` | No | Check >= 0 | Default `60` |
| `session_date` | `date` | No |  | Session calendar date |
| `start_time` | `time` | No |  | Session start time |
| `qr_expiry_minutes` | `integer unsigned` | No | Check >= 0 | Default `15` |
| `late_arrival_minutes` | `integer unsigned` | No | Check >= 0 | Default `10` |
| `wifi_ip` | `varchar(50)` | No |  | Expected network/IP used for validation |
| `qr_payload` | `TEXT` | No |  | Signed QR payload string |
| `qr_image` | `varchar(100)` | No |  | Stored image path under `media/qr_codes/` |
| `created_at` | `datetime` | No |  | Session creation timestamp |
| `updated_at` | `datetime` | No |  | Auto-updated timestamp |
| `teacher_id` | `bigint` | No | FK | References `accounts_user.id` |
| `creation_ip` | `varchar(50)` | No |  | IP detected when teacher created the session |
| `semester` | `varchar(20)` | No |  | Values: `semester_1`, `semester_2`, `semester_3`, `semester_4` |

Relationships:

- Many sessions belong to one teacher
- One session can have many attendance records
- One session can have many blockchain audit logs

Derived values used in code:

- `starts_at`
- `ends_at`
- `qr_expires_at`
- `late_cutoff_at`

Business rules in form/service layer:

- QR expiry cannot exceed session duration
- Late window cannot exceed session duration
- QR expiry must not be smaller than late-arrival limit

### 4.4 `attendance_attendancerecord`

Purpose: stores each student attendance attempt that passed QR parsing and reached persistence.

| Column | Type | Null | Key / Rule | Notes |
| --- | --- | --- | --- | --- |
| `id` | `INTEGER` | No | PK | Auto-increment primary key |
| `status` | `varchar(20)` | No |  | Values: `present`, `late`, `rejected` |
| `scanned_wifi_ip` | `varchar(50)` | No |  | Student request IP captured at scan time |
| `validation_notes` | `TEXT` | No |  | Human-readable validation outcome |
| `qr_payload_snapshot` | `TEXT` | No |  | Snapshot of decoded QR payload at attendance time |
| `scan_timestamp` | `datetime` | No |  | When the attendance was recorded |
| `blockchain_tx_hash` | `varchar(255)` | No |  | Blockchain transaction hash if recorded |
| `blockchain_status` | `varchar(30)` | No |  | Defaults to `pending`; may become `recorded`, `failed`, etc. |
| `low_attendance_alert_sent` | `bool` | No |  | Reserved flag for alerts |
| `late_alert_sent` | `bool` | No |  | Indicates late email sent |
| `session_id` | `bigint` | No | FK | References `sessions_app_session.id` |
| `student_id` | `bigint` | No | FK | References `accounts_user.id` |

Constraints:

- Unique pair constraint: `unique_attendance_per_student_per_session (session_id, student_id)`

Relationships:

- Many attendance records belong to one session
- Many attendance records belong to one student
- One attendance record can have many blockchain audit logs

### 4.5 `leave_management_leaveapplication`

Purpose: stores leave applications raised by students and reviewed by teachers.

| Column | Type | Null | Key / Rule | Notes |
| --- | --- | --- | --- | --- |
| `id` | `INTEGER` | No | PK | Auto-increment primary key |
| `title` | `varchar(200)` | No |  | Leave subject/title |
| `reason` | `TEXT` | No |  | Leave justification |
| `start_date` | `date` | No |  | Leave start |
| `end_date` | `date` | No |  | Leave end |
| `attachment` | `varchar(100)` | No |  | Uploaded file path under `media/leave_docs/`; blank stored as empty string |
| `status` | `varchar(20)` | No |  | Values: `pending`, `approved`, `rejected` |
| `reviewer_notes` | `TEXT` | No |  | Teacher remarks; blank allowed in Django model |
| `reviewed_at` | `datetime` | Yes |  | Timestamp of review |
| `created_at` | `datetime` | No |  | Submission time |
| `student_id` | `bigint` | No | FK | References `accounts_user.id` |
| `teacher_id` | `bigint` | No | FK | References `accounts_user.id` |

Relationships:

- Many leave applications belong to one student
- Many leave applications belong to one teacher reviewer

### 4.6 `blockchain_blockchainauditlog`

Purpose: stores blockchain audit events and local fallback status when blockchain is unavailable or unsupported.

| Column | Type | Null | Key / Rule | Notes |
| --- | --- | --- | --- | --- |
| `id` | `INTEGER` | No | PK | Auto-increment primary key |
| `event_type` | `varchar(40)` | No |  | Values: `session_created`, `qr_issued`, `attendance_recorded` |
| `reference_code` | `varchar(100)` | No |  | Usually session code |
| `payload_hash` | `varchar(255)` | No |  | Keccak hash of payload |
| `blockchain_status` | `varchar(30)` | No |  | `pending`, `recorded`, `failed`, `not_configured`, `not_supported` |
| `tx_hash` | `varchar(255)` | No |  | Blockchain transaction hash or empty string |
| `payload_snapshot` | `TEXT` | No |  | JSON payload snapshot |
| `error_message` | `TEXT` | No |  | Failure details when applicable |
| `created_at` | `datetime` | No |  | Log creation time |
| `actor_id` | `bigint` | Yes | FK | References `accounts_user.id` |
| `attendance_record_id` | `bigint` | Yes | FK | References `attendance_attendancerecord.id` |
| `session_id` | `bigint` | Yes | FK | References `sessions_app_session.id` |

Relationships:

- Many audit logs can point to one actor
- Many audit logs can point to one session
- Many audit logs can point to one attendance record

Design note:

- This table provides a durable audit trail even if the blockchain integration is offline.

### 4.7 `accounts_user_groups`

Purpose: Django-generated many-to-many bridge between custom users and auth groups.

| Column | Type | Null | Key / Rule | Notes |
| --- | --- | --- | --- | --- |
| `id` | `INTEGER` | No | PK | Auto-increment primary key |
| `user_id` | `bigint` | No | FK | References `accounts_user.id` |
| `group_id` | `INTEGER` | No | FK | References `auth_group.id` |

Constraint:

- Unique pair index on `(user_id, group_id)`

### 4.8 `accounts_user_user_permissions`

Purpose: Django-generated many-to-many bridge between custom users and individual permissions.

| Column | Type | Null | Key / Rule | Notes |
| --- | --- | --- | --- | --- |
| `id` | `INTEGER` | No | PK | Auto-increment primary key |
| `user_id` | `bigint` | No | FK | References `accounts_user.id` |
| `permission_id` | `INTEGER` | No | FK | References `auth_permission.id` |

Constraint:

- Unique pair index on `(user_id, permission_id)`

### 4.9 `auth_group`

Purpose: Django permission group catalog.

| Column | Type | Null | Key / Rule | Notes |
| --- | --- | --- | --- | --- |
| `id` | `INTEGER` | No | PK | Auto-increment primary key |
| `name` | `varchar(150)` | No | Unique | Group name |

### 4.10 `auth_group_permissions`

Purpose: bridge table between groups and permissions.

| Column | Type | Null | Key / Rule | Notes |
| --- | --- | --- | --- | --- |
| `id` | `INTEGER` | No | PK | Auto-increment primary key |
| `group_id` | `INTEGER` | No | FK | References `auth_group.id` |
| `permission_id` | `INTEGER` | No | FK | References `auth_permission.id` |

Constraint:

- Unique pair index on `(group_id, permission_id)`

### 4.11 `auth_permission`

Purpose: Django permission registry.

| Column | Type | Null | Key / Rule | Notes |
| --- | --- | --- | --- | --- |
| `id` | `INTEGER` | No | PK | Auto-increment primary key |
| `content_type_id` | `INTEGER` | No | FK | References `django_content_type.id` |
| `codename` | `varchar(100)` | No |  | Machine-readable permission code |
| `name` | `varchar(255)` | No |  | Human-readable permission name |

Constraint:

- Unique pair index on `(content_type_id, codename)`

### 4.12 `django_content_type`

Purpose: Django registry of installed app models used by permissions and admin logging.

| Column | Type | Null | Key / Rule | Notes |
| --- | --- | --- | --- | --- |
| `id` | `INTEGER` | No | PK | Auto-increment primary key |
| `app_label` | `varchar(100)` | No |  | App name |
| `model` | `varchar(100)` | No |  | Model name |

Constraint:

- Unique pair index on `(app_label, model)`

### 4.13 `django_admin_log`

Purpose: stores admin-site actions.

| Column | Type | Null | Key / Rule | Notes |
| --- | --- | --- | --- | --- |
| `id` | `INTEGER` | No | PK | Auto-increment primary key |
| `object_id` | `TEXT` | Yes |  | Target object PK as text |
| `object_repr` | `varchar(200)` | No |  | Target object display text |
| `action_flag` | `smallint unsigned` | No | Check >= 0 | Add/change/delete marker |
| `change_message` | `TEXT` | No |  | Admin change summary |
| `content_type_id` | `INTEGER` | Yes | FK | References `django_content_type.id` |
| `user_id` | `bigint` | No | FK | References `accounts_user.id` |
| `action_time` | `datetime` | No |  | Log timestamp |

### 4.14 `django_migrations`

Purpose: records every applied migration.

| Column | Type | Null | Key / Rule | Notes |
| --- | --- | --- | --- | --- |
| `id` | `INTEGER` | No | PK | Auto-increment primary key |
| `app` | `varchar(255)` | No |  | App label |
| `name` | `varchar(255)` | No |  | Migration name |
| `applied` | `datetime` | No |  | Applied timestamp |

### 4.15 `django_session`

Purpose: stores authenticated browser sessions.

| Column | Type | Null | Key / Rule | Notes |
| --- | --- | --- | --- | --- |
| `session_key` | `varchar(40)` | No | PK | Session identifier |
| `session_data` | `TEXT` | No |  | Encoded Django session payload |
| `expire_date` | `datetime` | No | Indexed | Session expiry timestamp |

## 5. Key Relationships

### Primary business relationships

- One `accounts_user` teacher creates many `sessions_app_session` rows
- One `sessions_app_session` has many `attendance_attendancerecord` rows
- One `accounts_user` student has many `attendance_attendancerecord` rows
- One `sessions_app_session` has many `blockchain_blockchainauditlog` rows
- One `attendance_attendancerecord` may have many `blockchain_blockchainauditlog` rows
- One `accounts_user` student submits many `leave_management_leaveapplication` rows
- One `accounts_user` teacher reviews many `leave_management_leaveapplication` rows
### Security and framework relationships

- `accounts_user` connects to `auth_group` through `accounts_user_groups`
- `accounts_user` connects to `auth_permission` through `accounts_user_user_permissions`
- `auth_group` connects to `auth_permission` through `auth_group_permissions`
- `auth_permission` connects to `django_content_type`
- `django_admin_log` connects to both `accounts_user` and `django_content_type`

## 6. ER Diagram

The ER diagram below includes both domain tables and key Django system tables.

```mermaid
erDiagram
    ACCOUNTS_USER ||--o{ SESSIONS_APP_SESSION : creates
    ACCOUNTS_USER ||--o{ ATTENDANCE_ATTENDANCERECORD : marks
    ACCOUNTS_USER ||--o{ LEAVE_MANAGEMENT_LEAVEAPPLICATION : submits
    ACCOUNTS_USER ||--o{ LEAVE_MANAGEMENT_LEAVEAPPLICATION : reviews
    ACCOUNTS_USER ||--o{ BLOCKCHAIN_BLOCKCHAINAUDITLOG : acts_in
    SESSIONS_APP_SESSION ||--o{ ATTENDANCE_ATTENDANCERECORD : contains
    SESSIONS_APP_SESSION ||--o{ BLOCKCHAIN_BLOCKCHAINAUDITLOG : logged_for
    ATTENDANCE_ATTENDANCERECORD ||--o{ BLOCKCHAIN_BLOCKCHAINAUDITLOG : audited_by
    ACCOUNTS_USER ||--o{ ACCOUNTS_USER_GROUPS : has
    AUTH_GROUP ||--o{ ACCOUNTS_USER_GROUPS : contains
    ACCOUNTS_USER ||--o{ ACCOUNTS_USER_USER_PERMISSIONS : has
    AUTH_PERMISSION ||--o{ ACCOUNTS_USER_USER_PERMISSIONS : grants
    AUTH_GROUP ||--o{ AUTH_GROUP_PERMISSIONS : has
    AUTH_PERMISSION ||--o{ AUTH_GROUP_PERMISSIONS : grants
    DJANGO_CONTENT_TYPE ||--o{ AUTH_PERMISSION : classifies
    DJANGO_CONTENT_TYPE ||--o{ DJANGO_ADMIN_LOG : describes
    ACCOUNTS_USER ||--o{ DJANGO_ADMIN_LOG : performs

    ACCOUNTS_USER {
        int id PK
        string username UK
        string role
        string full_name
        string email UK
        string teacher_id UK
        string student_id UK
    }

    SESSIONS_APP_SESSION {
        int id PK
        int teacher_id FK
        string name
        string semester
        string session_code UK
        string room
        date session_date
        time start_time
        int duration_minutes
        int qr_expiry_minutes
        int late_arrival_minutes
        string wifi_ip
        string creation_ip
    }

    ATTENDANCE_ATTENDANCERECORD {
        int id PK
        int session_id FK
        int student_id FK
        string status
        string scanned_wifi_ip
        datetime scan_timestamp
        string blockchain_status
    }

    LEAVE_MANAGEMENT_LEAVEAPPLICATION {
        int id PK
        int student_id FK
        int teacher_id FK
        string title
        date start_date
        date end_date
        string status
        datetime reviewed_at
    }

    BLOCKCHAIN_BLOCKCHAINAUDITLOG {
        int id PK
        int actor_id FK
        int session_id FK
        int attendance_record_id FK
        string event_type
        string reference_code
        string blockchain_status
        string tx_hash
        datetime created_at
    }

    ACCOUNTS_USER_GROUPS {
        int id PK
        int user_id FK
        int group_id FK
    }

    ACCOUNTS_USER_USER_PERMISSIONS {
        int id PK
        int user_id FK
        int permission_id FK
    }

    AUTH_GROUP {
        int id PK
        string name UK
    }

    AUTH_GROUP_PERMISSIONS {
        int id PK
        int group_id FK
        int permission_id FK
    }

    AUTH_PERMISSION {
        int id PK
        int content_type_id FK
        string codename
        string name
    }

    DJANGO_CONTENT_TYPE {
        int id PK
        string app_label
        string model
    }

    DJANGO_ADMIN_LOG {
        int id PK
        int user_id FK
        int content_type_id FK
        string object_id
        int action_flag
        datetime action_time
    }
```

### ER Diagram explanation

- `accounts_user` is the hub entity.
- `sessions_app_session` is the main operational record for attendance.
- `attendance_attendancerecord` is a child of both session and student.
- `blockchain_blockchainauditlog` acts like an audit/event table attached to session and optionally to attendance.
- `leave_management_leaveapplication` is a student-to-teacher workflow table.
- Django auth tables supply optional authorization structure around the custom user model.

## 7. DFD Diagram

The DFD below is split into a context view and a level-1 operational view.

### 7.1 Context-Level DFD

```mermaid
flowchart LR
    Teacher[Teacher]
    Student[Student]
    Admin[Admin]
    SmartMark[SmartMark System]
    Blockchain[Blockchain Network]
    Email[Email Service]

    Teacher -->|create session, view reports, review leave| SmartMark
    Student -->|scan QR, mark attendance, submit leave| SmartMark
    Admin -->|manage via admin panel| SmartMark

    SmartMark -->|session QR, reports, dashboards| Teacher
    SmartMark -->|attendance result, history, leave status| Student
    SmartMark -->|admin logs, system health| Admin

    SmartMark -->|audit events| Blockchain
    Blockchain -->|tx hash / status| SmartMark

    SmartMark -->|attendance and late emails| Email
    Email -->|delivery outcome| SmartMark
```

### 7.2 Level-1 DFD

```mermaid
flowchart TD
    Teacher[Teacher]
    Student[Student]
    Admin[Admin]

    P1["1.0 User Authentication & Role Routing"]
    P2["2.0 Session Creation & QR Generation"]
    P3["3.0 Attendance Validation & Recording"]
    P4["4.0 Leave Application Workflow"]
    P5["5.0 Blockchain Audit Logging"]
    P6["6.0 Reporting, History & Dashboard Metrics"]

    D1[("D1 Users & Permissions")]
    D2[("D2 Session Registry")]
    D3[("D3 Attendance Ledger")]
    D4[("D4 Leave Records")]
    D5[("D5 Blockchain Audit Log")]
    D6[("D6 Django Sessions / Admin / Migrations")]
    EXT1[Blockchain Network]
    EXT2[Email Service]

    Teacher --> P1
    Student --> P1
    Admin --> P1
    P1 <--> D1
    P1 <--> D6

    Teacher --> P2
    P2 <--> D2
    P2 --> P5
    P5 <--> D5
    P5 <--> EXT1

    Student --> P3
    P3 <--> D2
    P3 <--> D3
    P3 --> P5
    P3 --> EXT2

    Student --> P4
    Teacher --> P4
    P4 <--> D4
    P4 <--> D1

    Teacher --> P6
    Student --> P6
    Admin --> P6
    P6 <--> D2
    P6 <--> D3
    P6 <--> D4
    P6 <--> D5
    P6 <--> D1
```

### DFD explanation

#### Process 1.0 User Authentication & Role Routing

- Reads `accounts_user`
- Uses Django session storage in `django_session`
- Uses permission structures in `auth_group`, `auth_permission`, and bridge tables
- Sends admins to `/admin/` and teachers/students to their dashboards

#### Process 2.0 Session Creation & QR Generation

- Teacher submits a session form
- System writes to `sessions_app_session`
- System records the creator IP as both `creation_ip` and initial `wifi_ip`
- System signs QR payload and stores `qr_payload` plus `qr_image`
- System now stores selected `semester` for every session
- Session creation and QR issuance generate blockchain audit events

#### Process 3.0 Attendance Validation & Recording

- Student submits QR payload or uploads a QR image
- System decodes and verifies signature
- System checks session existence, expiry, late threshold, duplicate attendance, and IP/network match
- Valid attendance writes to `attendance_attendancerecord`
- Attendance event may trigger blockchain logging and email notifications

#### Process 4.0 Leave Application Workflow

- Student creates a leave request and selects a teacher
- System writes request to `leave_management_leaveapplication`
- Teacher later approves or rejects the request
- Review timestamps and statuses are updated in the same table

#### Process 5.0 Blockchain Audit Logging

- Used by both session creation and attendance recording flows
- Writes durable fallback records to `blockchain_blockchainauditlog`
- If blockchain is configured, stores `tx_hash` and `recorded` status
- If blockchain is unavailable, still stores local audit evidence using `not_configured`, `failed`, or `not_supported`

#### Process 6.0 Reporting, History & Dashboard Metrics

- Teacher dashboards aggregate sessions, attendance totals, late counts, and pending leaves
- Student dashboards aggregate attendance rate, streaks, and leave counts
- Session detail pages read from sessions, attendance, and blockchain tables together

## 8. Data Lifecycle by Feature

### 8.1 User lifecycle

1. User signs up or is created.
2. Record is stored in `accounts_user`.
3. Optional permissions are linked through Django auth bridge tables.
4. Authentication state is persisted in `django_session`.

### 8.2 Session lifecycle

1. Teacher creates session.
2. Row is inserted into `sessions_app_session`.
3. QR payload and image are generated and stored back on the same session row.
4. Session creation and QR issuance events are inserted into `blockchain_blockchainauditlog`.

### 8.3 Attendance lifecycle

1. Student submits QR data.
2. System validates QR signature, time window, duplicate status, and IP/network.
3. Successful attempt is inserted into `attendance_attendancerecord`.
4. Attendance blockchain event is inserted into `blockchain_blockchainauditlog`.
5. Late attendance can trigger email notification and set `late_alert_sent`.

### 8.4 Leave lifecycle

1. Student submits leave application.
2. Row is inserted into `leave_management_leaveapplication` with status `pending`.
3. Teacher approves or rejects it.
4. Same row is updated with final status and `reviewed_at`.

## 9. Integrity Rules and Constraints

### Hard database constraints

- `accounts_user.username` is unique
- `accounts_user.email` is unique
- `accounts_user.teacher_id` is unique
- `accounts_user.student_id` is unique
- `sessions_app_session.session_code` is unique
- `attendance_attendancerecord (session_id, student_id)` is unique
- Django auth bridge tables enforce unique relationship pairs

### Application-level integrity rules

- Teachers and students must carry the correct identifier field
- Only teachers can create sessions
- Only students can scan attendance
- Only students can submit leave requests
- Only the teacher selected on the leave request can review it
- Attendance is rejected when QR is stale, expired, premature, duplicate, or on the wrong network
- Session `semester` must be one of the four configured values

## 10. Security and Design Observations

- Attendance trust depends on a signed QR payload plus server-observed client IP.
- SQLite gives simple local persistence for development but does not enforce all business semantics by itself.
- Blockchain integration is implemented as an augmentation layer, not the primary source of truth.
- Audit resilience is improved by always writing to `blockchain_blockchainauditlog`, even if external blockchain connectivity is missing.
- Uploaded artifacts such as QR PNGs and leave attachments are referenced by path from the database rather than stored as BLOBs.

## 11. Recommended Future Improvements

- Add explicit database indexes for the most frequent reporting filters such as `session_date`, `status`, and `reviewed_at`.
- Add check constraints for role-dependent fields if the project later moves to PostgreSQL or another stronger relational engine.
- Consider splitting teacher and student profiles if role-specific fields continue to grow.
- Add archival strategy if blockchain log volume or attendance history grows significantly.
- If production deployment is planned, consider moving from SQLite to PostgreSQL for concurrency, stronger constraint support, and easier analytics.
