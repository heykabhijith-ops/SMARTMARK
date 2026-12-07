// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract AttendanceRegistry {
    struct AttendanceEntry {
        string payloadHash;
        string sessionCode;
        string studentId;
        string status;
        string scannedAt;
        address recordedBy;
    }

    AttendanceEntry[] public entries;

    struct AuditEntry {
        string payloadHash;
        string eventType;
        string sessionCode;
        string actorId;
        string actorRole;
        string status;
        string recordedAt;
        address recordedBy;
    }

    AuditEntry[] public auditEntries;

    event AttendanceRecorded(
        string payloadHash,
        string sessionCode,
        string studentId,
        string status,
        string scannedAt,
        address recordedBy
    );

    event AuditEventRecorded(
        string payloadHash,
        string eventType,
        string sessionCode,
        string actorId,
        string actorRole,
        string status,
        string recordedAt,
        address recordedBy
    );

    function _recordAuditEvent(
        string memory payloadHash,
        string memory eventType,
        string memory sessionCode,
        string memory actorId,
        string memory actorRole,
        string memory status,
        string memory recordedAt
    ) internal {
        auditEntries.push(
            AuditEntry(
                payloadHash,
                eventType,
                sessionCode,
                actorId,
                actorRole,
                status,
                recordedAt,
                msg.sender
            )
        );
        emit AuditEventRecorded(
            payloadHash,
            eventType,
            sessionCode,
            actorId,
            actorRole,
            status,
            recordedAt,
            msg.sender
        );
    }

    function recordAuditEvent(
        string memory payloadHash,
        string memory eventType,
        string memory sessionCode,
        string memory actorId,
        string memory actorRole,
        string memory status,
        string memory recordedAt
    ) public {
        _recordAuditEvent(
            payloadHash,
            eventType,
            sessionCode,
            actorId,
            actorRole,
            status,
            recordedAt
        );
    }

    function recordAttendance(
        string memory payloadHash,
        string memory sessionCode,
        string memory studentId,
        string memory status,
        string memory scannedAt
    ) public {
        entries.push(
            AttendanceEntry(
                payloadHash,
                sessionCode,
                studentId,
                status,
                scannedAt,
                msg.sender
            )
        );
        emit AttendanceRecorded(
            payloadHash,
            sessionCode,
            studentId,
            status,
            scannedAt,
            msg.sender
        );
        _recordAuditEvent(
            payloadHash,
            "attendance_recorded",
            sessionCode,
            studentId,
            "student",
            status,
            scannedAt
        );
    }

    function getAttendanceCount() public view returns (uint256) {
        return entries.length;
    }

    function getAuditCount() public view returns (uint256) {
        return auditEntries.length;
    }
}
