import json
from pathlib import Path

from django.conf import settings
from django.utils import timezone
from solcx import compile_standard, get_installed_solc_versions, install_solc, set_solc_version
from web3 import Web3

from .models import BlockchainAuditLog


CONTRACT_SOLC_VERSION = "0.8.20"


def _contract_source_path():
    return Path(settings.BASE_DIR) / "contracts" / "AttendanceRegistry.sol"


def _contract_abi_path():
    return Path(settings.CONTRACT_ABI_PATH)


def ensure_solc(version=CONTRACT_SOLC_VERSION):
    installed_versions = {str(item) for item in get_installed_solc_versions()}
    if version not in installed_versions:
        install_solc(version)
    set_solc_version(version)


def compile_attendance_registry():
    source_path = _contract_source_path()
    source = source_path.read_text(encoding="utf-8")
    ensure_solc()
    compiled = compile_standard(
        {
            "language": "Solidity",
            "sources": {
                source_path.name: {
                    "content": source,
                }
            },
            "settings": {
                "evmVersion": "paris",
                "outputSelection": {
                    "*": {
                        "*": ["abi", "evm.bytecode.object"],
                    }
                }
            },
        }
    )
    contract = compiled["contracts"][source_path.name]["AttendanceRegistry"]
    abi = contract["abi"]
    bytecode = contract["evm"]["bytecode"]["object"]
    abi_path = _contract_abi_path()
    abi_path.write_text(json.dumps(abi, indent=2), encoding="utf-8")
    return {
        "abi": abi,
        "bytecode": bytecode,
        "abi_path": str(abi_path),
    }


def update_env_config(updates, env_path=None):
    env_path = Path(env_path or (Path(settings.BASE_DIR) / ".env"))
    existing_lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    remaining = dict(updates)
    new_lines = []

    for line in existing_lines:
        if "=" not in line or line.lstrip().startswith("#"):
            new_lines.append(line)
            continue
        key, _ = line.split("=", 1)
        key = key.strip()
        if key in remaining:
            new_lines.append(f"{key}={remaining.pop(key)}")
        else:
            new_lines.append(line)

    for key, value in remaining.items():
        new_lines.append(f"{key}={value}")

    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def deploy_attendance_registry(*, provider_uri, deployer_address, private_key, persist_config=True):
    artifacts = compile_attendance_registry()
    web3 = Web3(Web3.HTTPProvider(provider_uri))
    if not web3.is_connected():
        raise ValueError("Unable to connect to the blockchain provider.")

    checksum_address = Web3.to_checksum_address(deployer_address)
    account = web3.eth.account.from_key(private_key)
    if account.address != checksum_address:
        raise ValueError("The provided wallet address does not match the private key.")

    contract = web3.eth.contract(abi=artifacts["abi"], bytecode=artifacts["bytecode"])
    nonce = web3.eth.get_transaction_count(checksum_address)
    transaction = contract.constructor().build_transaction(
        {
            "from": checksum_address,
            "chainId": web3.eth.chain_id,
            "nonce": nonce,
            "gasPrice": web3.eth.gas_price,
        }
    )
    transaction["gas"] = int(web3.eth.estimate_gas(transaction) * 1.2)
    signed = account.sign_transaction(transaction)
    tx_hash = web3.eth.send_raw_transaction(signed.raw_transaction)
    receipt = web3.eth.wait_for_transaction_receipt(tx_hash)
    contract_address = receipt.contractAddress

    if persist_config:
        update_env_config(
            {
                "WEB3_PROVIDER_URI": provider_uri,
                "CONTRACT_ADDRESS": contract_address,
                "CONTRACT_ABI_PATH": settings.CONTRACT_ABI_PATH,
                "GANACHE_DEFAULT_ACCOUNT": checksum_address,
            }
        )

    settings.WEB3_PROVIDER_URI = provider_uri
    settings.CONTRACT_ADDRESS = contract_address
    settings.CONTRACT_ABI_PATH = settings.CONTRACT_ABI_PATH
    settings.GANACHE_DEFAULT_ACCOUNT = checksum_address

    return {
        "provider_uri": provider_uri,
        "contract_address": contract_address,
        "tx_hash": receipt.transactionHash.hex(),
        "abi_path": artifacts["abi_path"],
        "deployer_address": checksum_address,
    }


class BlockchainService:
    def __init__(self):
        self.provider_uri = settings.WEB3_PROVIDER_URI
        self.contract_address = settings.CONTRACT_ADDRESS
        self.abi_path = Path(settings.CONTRACT_ABI_PATH)
        self.web3 = Web3(Web3.HTTPProvider(self.provider_uri))
        self.contract = self._load_contract()

    def _load_contract(self):
        if (
            not self.contract_address
            or not self.abi_path.exists()
            or not self.web3.is_connected()
            or not Web3.is_address(self.contract_address)
        ):
            return None
        with self.abi_path.open("r", encoding="utf-8") as abi_file:
            abi = json.load(abi_file)
        return self.web3.eth.contract(
            address=Web3.to_checksum_address(self.contract_address),
            abi=abi,
        )

    def _payload_hash(self, payload):
        return self.web3.keccak(text=json.dumps(payload, sort_keys=True)).hex()

    def _default_sender(self):
        return settings.GANACHE_DEFAULT_ACCOUNT or self.web3.eth.accounts[0]

    def _has_function(self, function_name):
        return bool(self.contract and hasattr(self.contract.functions, function_name))

    def _persist_log(
        self,
        *,
        event_type,
        actor=None,
        session=None,
        attendance_record=None,
        reference_code="",
        payload_snapshot="",
        payload_hash="",
        status="pending",
        tx_hash="",
        error_message="",
    ):
        return BlockchainAuditLog.objects.create(
            event_type=event_type,
            actor=actor,
            session=session,
            attendance_record=attendance_record,
            reference_code=reference_code,
            payload_snapshot=payload_snapshot,
            payload_hash=payload_hash,
            blockchain_status=status,
            tx_hash=tx_hash,
            error_message=error_message,
        )

    def record_event(
        self,
        *,
        event_type,
        payload,
        actor=None,
        session=None,
        attendance_record=None,
        reference_code="",
        actor_id="",
        actor_role="",
        status_label="recorded",
        recorded_at=None,
    ):
        payload_hash = self._payload_hash(payload)
        recorded_at = recorded_at or timezone.now().isoformat()
        payload_snapshot = json.dumps(payload, sort_keys=True)

        if not self.contract:
            log = self._persist_log(
                event_type=event_type,
                actor=actor,
                session=session,
                attendance_record=attendance_record,
                reference_code=reference_code,
                payload_snapshot=payload_snapshot,
                payload_hash=payload_hash,
                status="not_configured",
            )
            return {
                "status": "not_configured",
                "payload_hash": payload_hash,
                "audit_log": log,
            }

        try:
            sender = self._default_sender()
            if self._has_function("recordAuditEvent"):
                tx_hash = self.contract.functions.recordAuditEvent(
                    payload_hash,
                    event_type,
                    reference_code,
                    actor_id,
                    actor_role,
                    status_label,
                    recorded_at,
                ).transact({"from": sender})
            elif event_type == BlockchainAuditLog.ATTENDANCE_RECORDED and self._has_function("recordAttendance"):
                tx_hash = self.contract.functions.recordAttendance(
                    payload_hash,
                    reference_code,
                    actor_id,
                    status_label,
                    recorded_at,
                ).transact({"from": sender})
            else:
                log = self._persist_log(
                    event_type=event_type,
                    actor=actor,
                    session=session,
                    attendance_record=attendance_record,
                    reference_code=reference_code,
                    payload_snapshot=payload_snapshot,
                    payload_hash=payload_hash,
                    status="not_supported",
                    error_message="Configured contract does not expose the required audit function.",
                )
                return {
                    "status": "not_supported",
                    "payload_hash": payload_hash,
                    "audit_log": log,
                }

            receipt = self.web3.eth.wait_for_transaction_receipt(tx_hash)
            log = self._persist_log(
                event_type=event_type,
                actor=actor,
                session=session,
                attendance_record=attendance_record,
                reference_code=reference_code,
                payload_snapshot=payload_snapshot,
                payload_hash=payload_hash,
                status="recorded",
                tx_hash=receipt.transactionHash.hex(),
            )
            return {
                "status": "recorded",
                "tx_hash": receipt.transactionHash.hex(),
                "payload_hash": payload_hash,
                "audit_log": log,
            }
        except Exception as exc:
            log = self._persist_log(
                event_type=event_type,
                actor=actor,
                session=session,
                attendance_record=attendance_record,
                reference_code=reference_code,
                payload_snapshot=payload_snapshot,
                payload_hash=payload_hash,
                status="failed",
                error_message=str(exc),
            )
            return {
                "status": "failed",
                "payload_hash": payload_hash,
                "error": str(exc),
                "audit_log": log,
            }

    def record_session_created(self, session):
        payload = {
            "session_code": session.session_code,
            "semester": session.get_semester_display(),
            "teacher_id": session.teacher.login_id,
            "teacher_name": session.teacher.full_name,
            "room": session.room,
            "session_date": session.session_date.isoformat(),
            "start_time": session.start_time.isoformat(),
            "duration_minutes": session.duration_minutes,
            "wifi_ip": session.wifi_ip,
            "creation_ip": session.creation_ip,
            "created_at": session.created_at.isoformat(),
        }
        return self.record_event(
            event_type=BlockchainAuditLog.SESSION_CREATED,
            payload=payload,
            actor=session.teacher,
            session=session,
            reference_code=session.session_code,
            actor_id=session.teacher.login_id,
            actor_role=session.teacher.role,
            status_label="created",
            recorded_at=session.created_at.isoformat(),
        )

    def record_qr_issued(self, session):
        payload = {
            "session_code": session.session_code,
            "semester": session.get_semester_display(),
            "teacher_id": session.teacher.login_id,
            "qr_payload": session.qr_payload,
            "qr_expires_at": session.qr_expires_at.isoformat(),
            "late_cutoff_at": session.late_cutoff_at.isoformat(),
            "wifi_ip": session.wifi_ip,
            "updated_at": session.updated_at.isoformat(),
        }
        return self.record_event(
            event_type=BlockchainAuditLog.QR_ISSUED,
            payload=payload,
            actor=session.teacher,
            session=session,
            reference_code=session.session_code,
            actor_id=session.teacher.login_id,
            actor_role=session.teacher.role,
            status_label="issued",
            recorded_at=session.updated_at.isoformat(),
        )

    def record_attendance(self, record):
        payload = {
            "session_code": record.session.session_code,
            "student_id": record.student.login_id,
            "student_name": record.student.full_name,
            "status": record.status,
            "scan_timestamp": record.scan_timestamp.isoformat(),
            "wifi_ip": record.scanned_wifi_ip,
            "validation_notes": record.validation_notes,
        }
        return self.record_event(
            event_type=BlockchainAuditLog.ATTENDANCE_RECORDED,
            payload=payload,
            actor=record.student,
            session=record.session,
            attendance_record=record,
            reference_code=record.session.session_code,
            actor_id=record.student.login_id,
            actor_role=record.student.role,
            status_label=record.status,
            recorded_at=record.scan_timestamp.isoformat(),
        )
