"""Browser-based first version for the student score management system.

The server intentionally uses only Python's standard library. It can run as an
in-memory demo for quick presentation, or use MongoDB when ``--mongo`` is set.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import os
import uuid
from copy import deepcopy
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional
from urllib.parse import parse_qs, unquote, urlparse

import student_score_system as core


ROOT_DIR = Path(__file__).resolve().parent
STATIC_DIR = ROOT_DIR / "static"
AVATARS_DIR = STATIC_DIR / "avatars"
AVATARS_DIR.mkdir(exist_ok=True)


class ValidationError(Exception):
    """Raised when an API payload cannot be accepted."""


class NotFoundError(Exception):
    """Raised when a requested student does not exist."""


def to_jsonable(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, list):
        return [to_jsonable(item) for item in value]
    if isinstance(value, tuple):
        return [to_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {key: to_jsonable(item) for key, item in value.items() if key != "_id"}
    return value


def _clean_text(payload: Dict[str, Any], key: str, label: str) -> str:
    value = str(payload.get(key, "")).strip()
    if not value:
        raise ValidationError(f"{label}不能为空")
    return value


def normalize_scores(raw_scores: Any) -> core.ScoreDict:
    if raw_scores is None:
        return {}
    if not isinstance(raw_scores, dict):
        raise ValidationError("scores 必须是对象，例如 {\"Python\": 88}")

    scores: core.ScoreDict = {}
    for raw_subject, raw_score in raw_scores.items():
        subject = str(raw_subject).strip()
        if not subject:
            raise ValidationError("科目名称不能为空")
        scores[subject] = core.parse_score(str(raw_score))
    return scores


def normalize_exam_record(payload: Dict[str, Any]) -> Dict[str, Any]:
    subject = _clean_text(payload, "subject", "考试科目")
    exam_type = _clean_text(payload, "exam_type", "考试类型")
    term = _clean_text(payload, "term", "学期")
    score = core.parse_score(str(payload.get("score", "")))
    return core.build_exam_record(subject, score, exam_type, term)


def clone_student(student: core.StudentDocument) -> core.StudentDocument:
    return deepcopy(student)


def ensure_exam_record_ids(student: core.StudentDocument) -> tuple[core.StudentDocument, bool]:
    document = clone_student(student)
    records = []
    changed = False
    student_id = str(document.get("student_id", "student")).strip() or "student"
    for index, record in enumerate(document.get("exam_records", []) or [], 1):
        item = deepcopy(record)
        if not item.get("record_id"):
            item["record_id"] = f"exam_{student_id}_{index}"
            changed = True
        records.append(item)
    document["exam_records"] = records
    return document, changed


# ---------------------------------------------------------------------------
# Password hashing (stdlib only, no extra dependencies)
# ---------------------------------------------------------------------------

def generate_salt() -> str:
    return os.urandom(16).hex()


def hash_password(password: str, salt: str) -> str:
    return hashlib.sha256((salt + password).encode("utf-8")).hexdigest()


def verify_password(password: str, salt: str, password_hash: str) -> bool:
    return hash_password(password, salt) == password_hash


def build_user_document(username: str, password: str, role: str = "user") -> Dict[str, Any]:
    salt = generate_salt()
    return {
        "user_id": uuid.uuid4().hex,
        "username": username,
        "password_hash": hash_password(password, salt),
        "salt": salt,
        "role": role,
        "avatar": "",
        "created_at": datetime.now(),
        "last_login": None,
    }


def sanitize_user(user: Dict[str, Any]) -> Dict[str, Any]:
    """Return a copy of *user* with sensitive fields removed."""
    return {k: v for k, v in user.items() if k not in ("password_hash", "salt", "_id")}


ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}
MAX_AVATAR_BYTES = 5 * 1024 * 1024  # 5 MB


def parse_multipart(headers: Any, body: bytes) -> Dict[str, Any]:
    """Parse a multipart/form-data body. Returns {'field_name': value, ...}.

    For file fields the value is a dict: {'filename': ..., 'content_type': ..., 'data': bytes}.
    For text fields the value is a string.
    """
    content_type = headers.get("Content-Type", "")
    if "multipart/form-data" not in content_type:
        raise ValidationError("需要 multipart/form-data 请求")

    # Extract boundary
    boundary = None
    for part in content_type.split(";"):
        part = part.strip()
        if part.startswith("boundary="):
            boundary = part[len("boundary="):].strip().strip('"')
            break
    if not boundary:
        raise ValidationError("缺少 boundary")

    boundary_bytes = boundary.encode("utf-8")
    delimiter = b"--" + boundary_bytes
    result: Dict[str, Any] = {}

    # Split body by delimiter
    parts = body.split(delimiter)
    for part in parts:
        part = part.strip()
        if not part or part == b"--":
            continue
        # Split headers and content
        if b"\r\n\r\n" not in part:
            continue
        raw_headers, content = part.split(b"\r\n\r\n", 1)
        # Remove trailing \r\n
        if content.endswith(b"\r\n"):
            content = content[:-2]

        # Parse Content-Disposition
        disp_line = ""
        for line in raw_headers.decode("utf-8", errors="replace").split("\r\n"):
            if line.lower().startswith("content-disposition:"):
                disp_line = line
                break

        name = ""
        filename = None
        for segment in disp_line.split(";"):
            segment = segment.strip()
            if segment.startswith("name="):
                name = segment.split("=", 1)[1].strip().strip('"')
            elif segment.startswith("filename="):
                filename = segment.split("=", 1)[1].strip().strip('"')

        if not name:
            continue

        if filename is not None:
            # It's a file field
            ct_line = ""
            for line in raw_headers.decode("utf-8", errors="replace").split("\r\n"):
                if line.lower().startswith("content-type:"):
                    ct_line = line.split(":", 1)[1].strip()
                    break
            result[name] = {"filename": filename, "content_type": ct_line, "data": content}
        else:
            result[name] = content.decode("utf-8", errors="replace")

    return result


def save_avatar(user_id: str, file_info: Dict[str, Any]) -> str:
    """Save an uploaded avatar image and return the relative URL path."""
    filename = file_info.get("filename", "avatar.png")
    data = file_info.get("data", b"")
    if not data:
        raise ValidationError("未选择文件")
    if len(data) > MAX_AVATAR_BYTES:
        raise ValidationError("文件大小不能超过 5MB")

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError("仅支持 PNG、JPG、GIF、WebP、BMP 格式")

    # Remove old avatar files for this user
    for old_file in AVATARS_DIR.glob(f"{user_id}.*"):
        old_file.unlink(missing_ok=True)

    save_path = AVATARS_DIR / f"{user_id}{ext}"
    save_path.write_bytes(data)
    return f"/avatars/{user_id}{ext}"


# ---------------------------------------------------------------------------
# Session management (in-memory, per-server-process)
# ---------------------------------------------------------------------------

_sessions: Dict[str, Dict[str, Any]] = {}  # token -> {user_id, username, role, ...}


def create_session(user: Dict[str, Any], teacher_id: str = "", verified: bool = True) -> str:
    token = os.urandom(32).hex()
    _sessions[token] = {
        "user_id": user["user_id"],
        "username": user["username"],
        "role": user["role"],
        "avatar": user.get("avatar", ""),
        "teacher_id": teacher_id,
        "verified": verified,
    }
    return token


def get_session(token: str) -> Optional[Dict[str, Any]]:
    return _sessions.get(token)


def delete_session(token: str) -> None:
    _sessions.pop(token, None)


def parse_cookies(headers: Any) -> Dict[str, str]:
    cookie_header = headers.get("Cookie", "") if headers else ""
    cookies: Dict[str, str] = {}
    for item in cookie_header.split(";"):
        item = item.strip()
        if "=" in item:
            key, _, value = item.partition("=")
            cookies[key.strip()] = value.strip()
    return cookies


def set_cookie_header(name: str, value: str, max_age: int = 86400) -> str:
    parts = [f"{name}={value}", "Path=/", "HttpOnly", "SameSite=Lax"]
    if max_age > 0:
        parts.append(f"Max-Age={max_age}")
    else:
        parts.append("Max-Age=0")
    return "; ".join(parts)


# ---------------------------------------------------------------------------
# User stores
# ---------------------------------------------------------------------------

class InMemoryUserStore:
    def __init__(self) -> None:
        self._users: Dict[str, Dict[str, Any]] = {}  # user_id -> document

    def count(self) -> int:
        return len(self._users)

    def find_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        for user in self._users.values():
            if user["username"] == username:
                return user
        return None

    def find_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        return self._users.get(user_id)

    def create_user(self, username: str, password: str, role: str = "user") -> Dict[str, Any]:
        if not username or len(username) < 2:
            raise ValidationError("用户名至少需要 2 个字符")
        if not password or len(password) < 4:
            raise ValidationError("密码至少需要 4 个字符")
        if self.find_by_username(username):
            raise ValidationError("用户名已存在")
        document = build_user_document(username, password, role)
        self._users[document["user_id"]] = document
        return sanitize_user(document)

    def authenticate(self, username: str, password: str) -> Optional[Dict[str, Any]]:
        user = self.find_by_username(username)
        if not user:
            return None
        if not verify_password(password, user["salt"], user["password_hash"]):
            return None
        user["last_login"] = datetime.now()
        return sanitize_user(user)

    def update_user(self, user_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        user = self._users.get(user_id)
        if not user:
            raise NotFoundError("未找到用户")
        if "role" in payload:
            new_role = str(payload["role"]).strip()
            if new_role not in ("admin", "user"):
                raise ValidationError("角色只能是 admin 或 user")
            # Prevent demoting the last admin
            if user["role"] == "admin" and new_role == "user":
                admin_count = sum(1 for u in self._users.values() if u["role"] == "admin")
                if admin_count <= 1:
                    raise ValidationError("不能移除最后一个管理员")
            user["role"] = new_role
        return sanitize_user(user)

    def delete_user(self, user_id: str) -> bool:
        user = self._users.get(user_id)
        if not user:
            return False
        if user["role"] == "admin":
            admin_count = sum(1 for u in self._users.values() if u["role"] == "admin")
            if admin_count <= 1:
                raise ValidationError("不能删除最后一个管理员")
        del self._users[user_id]
        return True

    def list_users(self) -> List[Dict[str, Any]]:
        return [sanitize_user(u) for u in sorted(self._users.values(), key=lambda x: x["created_at"])]

    def update_avatar(self, user_id: str, avatar_url: str) -> Dict[str, Any]:
        user = self._users.get(user_id)
        if not user:
            raise NotFoundError("未找到用户")
        user["avatar"] = avatar_url
        return sanitize_user(user)


class MongoUserStore:
    def __init__(self, collection: Any) -> None:
        self.collection = collection
        try:
            self.collection.create_index("username", unique=True)
        except Exception:
            pass

    def count(self) -> int:
        return self.collection.count_documents({})

    def find_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        return self.collection.find_one({"username": username})

    def find_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        return self.collection.find_one({"user_id": user_id})

    def create_user(self, username: str, password: str, role: str = "user") -> Dict[str, Any]:
        _, _, _, DuplicateKeyError, _, _ = core._load_pymongo()
        if not username or len(username) < 2:
            raise ValidationError("用户名至少需要 2 个字符")
        if not password or len(password) < 4:
            raise ValidationError("密码至少需要 4 个字符")
        document = build_user_document(username, password, role)
        try:
            self.collection.insert_one(document)
        except DuplicateKeyError as exc:
            raise ValidationError("用户名已存在") from exc
        return sanitize_user(document)

    def authenticate(self, username: str, password: str) -> Optional[Dict[str, Any]]:
        user = self.collection.find_one({"username": username})
        if not user:
            return None
        if not verify_password(password, user["salt"], user["password_hash"]):
            return None
        self.collection.update_one(
            {"user_id": user["user_id"]},
            {"$set": {"last_login": datetime.now()}},
        )
        return sanitize_user(user)

    def update_user(self, user_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        user = self.collection.find_one({"user_id": user_id})
        if not user:
            raise NotFoundError("未找到用户")
        if "role" in payload:
            new_role = str(payload["role"]).strip()
            if new_role not in ("admin", "user"):
                raise ValidationError("角色只能是 admin 或 user")
            if user["role"] == "admin" and new_role == "user":
                admin_count = self.collection.count_documents({"role": "admin"})
                if admin_count <= 1:
                    raise ValidationError("不能移除最后一个管理员")
            self.collection.update_one({"user_id": user_id}, {"$set": {"role": new_role}})
        updated = self.collection.find_one({"user_id": user_id})
        return sanitize_user(updated) if updated else {}

    def delete_user(self, user_id: str) -> bool:
        user = self.collection.find_one({"user_id": user_id})
        if not user:
            return False
        if user["role"] == "admin":
            admin_count = self.collection.count_documents({"role": "admin"})
            if admin_count <= 1:
                raise ValidationError("不能删除最后一个管理员")
        return self.collection.delete_one({"user_id": user_id}).deleted_count > 0

    def list_users(self) -> List[Dict[str, Any]]:
        return [sanitize_user(u) for u in self.collection.find().sort("created_at", 1)]

    def update_avatar(self, user_id: str, avatar_url: str) -> Dict[str, Any]:
        user = self.collection.find_one({"user_id": user_id})
        if not user:
            raise NotFoundError("未找到用户")
        self.collection.update_one({"user_id": user_id}, {"$set": {"avatar": avatar_url}})
        updated = self.collection.find_one({"user_id": user_id})
        return sanitize_user(updated) if updated else {}


# ---------------------------------------------------------------------------
# Teacher stores
# ---------------------------------------------------------------------------

class InMemoryTeacherStore:
    def __init__(self) -> None:
        self._items: Dict[str, Dict[str, Any]] = {}

    def list_all(self) -> List[Dict[str, Any]]:
        return sorted(self._items.values(), key=lambda x: x.get("teacher_id", ""))

    def get_by_id(self, teacher_id: str) -> Optional[Dict[str, Any]]:
        return self._items.get(teacher_id)

    def get_by_user_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        for t in self._items.values():
            if t.get("user_id") == user_id:
                return t
        return None

    def create(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        teacher_id = _clean_text(payload, "teacher_id", "教师编号")
        if teacher_id in self._items:
            raise ValidationError("教师编号已存在")
        doc = core.build_teacher_document(
            teacher_id=teacher_id,
            user_id=str(payload.get("user_id", "")).strip(),
            name=_clean_text(payload, "name", "姓名"),
            employee_id=_clean_text(payload, "employee_id", "工号"),
            department=_clean_text(payload, "department", "院系"),
            phone=str(payload.get("phone", "")).strip(),
        )
        # Check unique employee_id
        for t in self._items.values():
            if t.get("employee_id") == doc["employee_id"]:
                raise ValidationError("工号已存在")
        self._items[teacher_id] = doc
        return to_jsonable(doc)

    def update(self, teacher_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        doc = self._items.get(teacher_id)
        if not doc:
            raise NotFoundError("未找到教师")
        if "name" in payload:
            doc["name"] = _clean_text(payload, "name", "姓名")
        if "department" in payload:
            doc["department"] = str(payload["department"]).strip()
        if "phone" in payload:
            doc["phone"] = str(payload["phone"]).strip()
        if "employee_id" in payload:
            new_eid = str(payload["employee_id"]).strip()
            for t in self._items.values():
                if t.get("employee_id") == new_eid and t.get("teacher_id") != teacher_id:
                    raise ValidationError("工号已存在")
            doc["employee_id"] = new_eid
        if "user_id" in payload:
            doc["user_id"] = payload["user_id"] or None
        return to_jsonable(doc)

    def delete(self, teacher_id: str) -> bool:
        return self._items.pop(teacher_id, None) is not None


class MongoTeacherStore:
    def __init__(self, collection: Any) -> None:
        self.collection = collection

    def list_all(self) -> List[Dict[str, Any]]:
        return [to_jsonable(d) for d in self.collection.find().sort("teacher_id", 1)]

    def get_by_id(self, teacher_id: str) -> Optional[Dict[str, Any]]:
        doc = self.collection.find_one({"teacher_id": teacher_id})
        return to_jsonable(doc) if doc else None

    def get_by_user_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        doc = self.collection.find_one({"user_id": user_id})
        return to_jsonable(doc) if doc else None

    def create(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        _, _, _, DuplicateKeyError, _, _ = core._load_pymongo()
        doc = core.build_teacher_document(
            teacher_id=_clean_text(payload, "teacher_id", "教师编号"),
            user_id=str(payload.get("user_id", "")).strip(),
            name=_clean_text(payload, "name", "姓名"),
            employee_id=_clean_text(payload, "employee_id", "工号"),
            department=_clean_text(payload, "department", "院系"),
            phone=str(payload.get("phone", "")).strip(),
        )
        try:
            self.collection.insert_one(doc)
        except DuplicateKeyError as exc:
            raise ValidationError("教师编号或工号已存在") from exc
        return to_jsonable(doc)

    def update(self, teacher_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        doc = self.collection.find_one({"teacher_id": teacher_id})
        if not doc:
            raise NotFoundError("未找到教师")
        update_data: Dict[str, Any] = {}
        if "name" in payload:
            update_data["name"] = _clean_text(payload, "name", "姓名")
        if "department" in payload:
            update_data["department"] = str(payload["department"]).strip()
        if "phone" in payload:
            update_data["phone"] = str(payload["phone"]).strip()
        if "employee_id" in payload:
            update_data["employee_id"] = str(payload["employee_id"]).strip()
        if "user_id" in payload:
            update_data["user_id"] = payload["user_id"] or None
        if update_data:
            self.collection.update_one({"teacher_id": teacher_id}, {"$set": update_data})
        updated = self.collection.find_one({"teacher_id": teacher_id})
        return to_jsonable(updated) if updated else {}

    def delete(self, teacher_id: str) -> bool:
        return self.collection.delete_one({"teacher_id": teacher_id}).deleted_count > 0


# ---------------------------------------------------------------------------
# Class stores
# ---------------------------------------------------------------------------

class InMemoryClassStore:
    def __init__(self) -> None:
        self._items: Dict[str, Dict[str, Any]] = {}

    def list_all(self) -> List[Dict[str, Any]]:
        return sorted(self._items.values(), key=lambda x: x.get("class_id", ""))

    def get_by_id(self, class_id: str) -> Optional[Dict[str, Any]]:
        return self._items.get(class_id)

    def create(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        class_id = _clean_text(payload, "class_id", "班级编号")
        if class_id in self._items:
            raise ValidationError("班级编号已存在")
        class_name = _clean_text(payload, "class_name", "班级名称")
        for c in self._items.values():
            if c.get("class_name") == class_name:
                raise ValidationError("班级名称已存在")
        doc = core.build_class_document(
            class_id=class_id,
            class_name=class_name,
            grade=_clean_text(payload, "grade", "年级"),
            head_teacher_id=str(payload.get("head_teacher_id", "")).strip(),
        )
        self._items[class_id] = doc
        return to_jsonable(doc)

    def update(self, class_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        doc = self._items.get(class_id)
        if not doc:
            raise NotFoundError("未找到班级")
        if "class_name" in payload:
            doc["class_name"] = _clean_text(payload, "class_name", "班级名称")
        if "grade" in payload:
            doc["grade"] = str(payload["grade"]).strip()
        if "head_teacher_id" in payload:
            doc["head_teacher_id"] = str(payload["head_teacher_id"]).strip()
        return to_jsonable(doc)

    def delete(self, class_id: str) -> bool:
        return self._items.pop(class_id, None) is not None


class MongoClassStore:
    def __init__(self, collection: Any) -> None:
        self.collection = collection

    def list_all(self) -> List[Dict[str, Any]]:
        return [to_jsonable(d) for d in self.collection.find().sort("class_id", 1)]

    def get_by_id(self, class_id: str) -> Optional[Dict[str, Any]]:
        doc = self.collection.find_one({"class_id": class_id})
        return to_jsonable(doc) if doc else None

    def create(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        _, _, _, DuplicateKeyError, _, _ = core._load_pymongo()
        doc = core.build_class_document(
            class_id=_clean_text(payload, "class_id", "班级编号"),
            class_name=_clean_text(payload, "class_name", "班级名称"),
            grade=_clean_text(payload, "grade", "年级"),
            head_teacher_id=str(payload.get("head_teacher_id", "")).strip(),
        )
        try:
            self.collection.insert_one(doc)
        except DuplicateKeyError as exc:
            raise ValidationError("班级编号或名称已存在") from exc
        return to_jsonable(doc)

    def update(self, class_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        doc = self.collection.find_one({"class_id": class_id})
        if not doc:
            raise NotFoundError("未找到班级")
        update_data: Dict[str, Any] = {}
        if "class_name" in payload:
            update_data["class_name"] = _clean_text(payload, "class_name", "班级名称")
        if "grade" in payload:
            update_data["grade"] = str(payload["grade"]).strip()
        if "head_teacher_id" in payload:
            update_data["head_teacher_id"] = str(payload["head_teacher_id"]).strip()
        if update_data:
            self.collection.update_one({"class_id": class_id}, {"$set": update_data})
        updated = self.collection.find_one({"class_id": class_id})
        return to_jsonable(updated) if updated else {}

    def delete(self, class_id: str) -> bool:
        return self.collection.delete_one({"class_id": class_id}).deleted_count > 0


# ---------------------------------------------------------------------------
# Subject stores
# ---------------------------------------------------------------------------

class InMemorySubjectStore:
    def __init__(self) -> None:
        self._items: Dict[str, Dict[str, Any]] = {}

    def list_all(self) -> List[Dict[str, Any]]:
        return sorted(self._items.values(), key=lambda x: x.get("subject_id", ""))

    def get_by_id(self, subject_id: str) -> Optional[Dict[str, Any]]:
        return self._items.get(subject_id)

    def create(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        subject_id = _clean_text(payload, "subject_id", "科目编号")
        if subject_id in self._items:
            raise ValidationError("科目编号已存在")
        subject_name = _clean_text(payload, "subject_name", "科目名称")
        for s in self._items.values():
            if s.get("subject_name") == subject_name:
                raise ValidationError("科目名称已存在")
        doc = core.build_subject_document(
            subject_id=subject_id,
            subject_name=subject_name,
            description=str(payload.get("description", "")).strip(),
            credit=float(payload.get("credit", 0) or 0),
        )
        self._items[subject_id] = doc
        return to_jsonable(doc)

    def update(self, subject_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        doc = self._items.get(subject_id)
        if not doc:
            raise NotFoundError("未找到科目")
        if "subject_name" in payload:
            doc["subject_name"] = _clean_text(payload, "subject_name", "科目名称")
        if "description" in payload:
            doc["description"] = str(payload["description"]).strip()
        if "credit" in payload:
            doc["credit"] = float(payload["credit"])
        return to_jsonable(doc)

    def delete(self, subject_id: str) -> bool:
        return self._items.pop(subject_id, None) is not None


class MongoSubjectStore:
    def __init__(self, collection: Any) -> None:
        self.collection = collection

    def list_all(self) -> List[Dict[str, Any]]:
        return [to_jsonable(d) for d in self.collection.find().sort("subject_id", 1)]

    def get_by_id(self, subject_id: str) -> Optional[Dict[str, Any]]:
        doc = self.collection.find_one({"subject_id": subject_id})
        return to_jsonable(doc) if doc else None

    def create(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        _, _, _, DuplicateKeyError, _, _ = core._load_pymongo()
        doc = core.build_subject_document(
            subject_id=_clean_text(payload, "subject_id", "科目编号"),
            subject_name=_clean_text(payload, "subject_name", "科目名称"),
            description=str(payload.get("description", "")).strip(),
            credit=float(payload.get("credit", 0) or 0),
        )
        try:
            self.collection.insert_one(doc)
        except DuplicateKeyError as exc:
            raise ValidationError("科目编号或名称已存在") from exc
        return to_jsonable(doc)

    def update(self, subject_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        doc = self.collection.find_one({"subject_id": subject_id})
        if not doc:
            raise NotFoundError("未找到科目")
        update_data: Dict[str, Any] = {}
        if "subject_name" in payload:
            update_data["subject_name"] = _clean_text(payload, "subject_name", "科目名称")
        if "description" in payload:
            update_data["description"] = str(payload["description"]).strip()
        if "credit" in payload:
            update_data["credit"] = float(payload["credit"])
        if update_data:
            self.collection.update_one({"subject_id": subject_id}, {"$set": update_data})
        updated = self.collection.find_one({"subject_id": subject_id})
        return to_jsonable(updated) if updated else {}

    def delete(self, subject_id: str) -> bool:
        return self.collection.delete_one({"subject_id": subject_id}).deleted_count > 0


def flatten_exam_records(
    students: Iterable[core.StudentDocument],
    query: str = "",
    class_name: str = "",
    subject: str = "",
    exam_type: str = "",
    term: str = "",
    min_score: Optional[float] = None,
) -> List[Dict[str, Any]]:
    query = query.strip().lower()
    class_name = class_name.strip()
    subject = subject.strip()
    exam_type = exam_type.strip()
    term = term.strip()

    rows: List[Dict[str, Any]] = []
    for student in students:
        student_id = str(student.get("student_id", ""))
        student_name = str(student.get("name", ""))
        student_class = str(student.get("class_name", ""))
        haystack = " ".join([student_id, student_name, student_class]).lower()

        if query and query not in haystack:
            continue
        if class_name and student_class != class_name:
            continue

        for record in student.get("exam_records", []) or []:
            record_subject = str(record.get("subject", ""))
            record_type = str(record.get("exam_type", ""))
            record_term = str(record.get("term", ""))
            record_score = float(record.get("score", 0) or 0)

            if subject and record_subject != subject:
                continue
            if exam_type and record_type != exam_type:
                continue
            if term and record_term != term:
                continue
            if min_score is not None and record_score < min_score:
                continue

            rows.append(
                {
                    "record_id": str(record.get("record_id", "")),
                    "student_id": student_id,
                    "student_name": student_name,
                    "class_name": student_class,
                    "subject": record_subject,
                    "score": record_score,
                    "exam_type": record_type,
                    "term": record_term,
                    "recorded_at": record.get("recorded_at"),
                }
            )

    return sorted(
        rows,
        key=lambda item: (
            str(item.get("term", "")),
            str(item.get("exam_type", "")),
            str(item.get("subject", "")),
            str(item.get("student_id", "")),
        ),
    )


def build_statistics(students: Iterable[core.StudentDocument]) -> Dict[str, Any]:
    student_list = list(students)
    rankings = []
    for rank, student in enumerate(
        sorted(student_list, key=lambda item: float(item.get("average", 0) or 0), reverse=True),
        1,
    ):
        rankings.append(
            {
                "rank": rank,
                "student_id": student.get("student_id", ""),
                "name": student.get("name", ""),
                "class_name": student.get("class_name", ""),
                "average": round(float(student.get("average", 0) or 0), 2),
                "subject_count": len(student.get("scores", {}) or {}),
            }
        )

    class_stats = []
    class_names = sorted({student.get("class_name", "") for student in student_list if student.get("class_name")})
    for item_class in class_names:
        class_students = [student for student in student_list if student.get("class_name") == item_class]
        averages = [float(student.get("average", 0) or 0) for student in class_students]
        passed_count = sum(1 for score in averages if score >= 60)
        class_stats.append(
            {
                "class_name": item_class,
                "student_count": len(class_students),
                "average": round(sum(averages) / len(averages), 2) if averages else 0.0,
                "max_average": round(max(averages), 2) if averages else 0.0,
                "min_average": round(min(averages), 2) if averages else 0.0,
                "pass_rate": round((passed_count / len(averages)) * 100, 2) if averages else 0.0,
            }
        )
    class_stats.sort(key=lambda item: (-item["average"], item["class_name"]))

    subject_scores: Dict[str, List[float]] = {}
    for student in student_list:
        for subject, score in (student.get("scores", {}) or {}).items():
            subject_scores.setdefault(subject, []).append(float(score))

    subject_stats = []
    for item_subject, scores in sorted(subject_scores.items()):
        passed_count = sum(1 for score in scores if score >= 60)
        subject_stats.append(
            {
                "subject": item_subject,
                "student_count": len(scores),
                "average": round(sum(scores) / len(scores), 2) if scores else 0.0,
                "max_score": round(max(scores), 2) if scores else 0.0,
                "min_score": round(min(scores), 2) if scores else 0.0,
                "pass_rate": round((passed_count / len(scores)) * 100, 2) if scores else 0.0,
            }
        )

    exam_records = flatten_exam_records(student_list)
    exam_type_counts: Dict[str, int] = {}
    term_counts: Dict[str, int] = {}
    for record in exam_records:
        exam_type_counts[record["exam_type"]] = exam_type_counts.get(record["exam_type"], 0) + 1
        term_counts[record["term"]] = term_counts.get(record["term"], 0) + 1

    return {
        "rankings": rankings,
        "class_stats": class_stats,
        "subject_stats": subject_stats,
        "exam_type_counts": exam_type_counts,
        "term_counts": term_counts,
    }


def build_summary(students: Iterable[core.StudentDocument]) -> Dict[str, Any]:
    student_list = list(students)
    total = len(student_list)
    classes = sorted({student.get("class_name", "") for student in student_list if student.get("class_name")})
    subjects = sorted(
        {
            subject
            for student in student_list
            for subject in student.get("scores", {}).keys()
        }
    )
    averages = [float(student.get("average", 0) or 0) for student in student_list]
    overall_average = round(sum(averages) / total, 2) if total else 0.0
    passed_count = sum(1 for score in averages if score >= 60)
    pass_rate = round((passed_count / total) * 100, 2) if total else 0.0

    band_counts = {"优秀": 0, "良好": 0, "及格": 0, "不及格": 0}
    for score in averages:
        band_counts[core.get_score_band(score)] += 1

    class_averages = []
    for class_name in classes:
        class_scores = [
            float(student.get("average", 0) or 0)
            for student in student_list
            if student.get("class_name") == class_name
        ]
        class_averages.append(
            {
                "class_name": class_name,
                "student_count": len(class_scores),
                "average": round(sum(class_scores) / len(class_scores), 2) if class_scores else 0.0,
            }
        )

    top_student = max(student_list, key=lambda item: float(item.get("average", 0) or 0), default=None)
    return {
        "total_students": total,
        "class_count": len(classes),
        "subject_count": len(subjects),
        "subjects": subjects,
        "classes": classes,
        "overall_average": overall_average,
        "passed_count": passed_count,
        "pass_rate": pass_rate,
        "band_counts": band_counts,
        "class_averages": class_averages,
        "top_student": to_jsonable(top_student) if top_student else None,
    }


class InMemoryStudentStore:
    def __init__(self, students: Optional[Iterable[core.StudentDocument]] = None):
        self._students: Dict[str, core.StudentDocument] = {}
        for student in students or []:
            document, _ = ensure_exam_record_ids(student)
            self._students[str(document["student_id"])] = document

    @classmethod
    def with_demo_data(cls) -> "InMemoryStudentStore":
        return cls(core.build_demo_students())

    def list_students(
        self,
        query: str = "",
        class_name: str = "",
        subject: str = "",
        min_score: Optional[float] = None,
    ) -> List[core.StudentDocument]:
        query = query.strip().lower()
        class_name = class_name.strip()
        subject = subject.strip()

        result = []
        for student in self._students.values():
            scores = student.get("scores", {})
            if query:
                haystack = " ".join(
                    [
                        str(student.get("student_id", "")),
                        str(student.get("name", "")),
                        str(student.get("class_name", "")),
                    ]
                ).lower()
                if query not in haystack:
                    continue
            if class_name and student.get("class_name") != class_name:
                continue
            if subject and subject not in scores:
                continue
            if min_score is not None:
                score_value = scores.get(subject) if subject else student.get("average", 0)
                if score_value is None or float(score_value) < min_score:
                    continue
            result.append(clone_student(student))

        return sorted(result, key=lambda item: str(item.get("student_id", "")))

    def get_student(self, student_id: str) -> Optional[core.StudentDocument]:
        student = self._students.get(student_id)
        return clone_student(student) if student else None

    def add_student(self, payload: Dict[str, Any]) -> core.StudentDocument:
        student_id = _clean_text(payload, "student_id", "学号")
        if student_id in self._students:
            raise ValidationError("学号已存在")

        document = core.build_student_document(
            student_id=student_id,
            name=_clean_text(payload, "name", "姓名"),
            class_name=_clean_text(payload, "class_name", "班级"),
            scores=normalize_scores(payload.get("scores", {})),
        )
        self._students[student_id] = document
        return clone_student(document)

    def update_student(self, student_id: str, payload: Dict[str, Any]) -> core.StudentDocument:
        document = self._students.get(student_id)
        if not document:
            raise NotFoundError("未找到学生")

        if "name" in payload:
            document["name"] = _clean_text(payload, "name", "姓名")
        if "class_name" in payload:
            document["class_name"] = _clean_text(payload, "class_name", "班级")
        if "scores" in payload:
            scores = normalize_scores(payload.get("scores", {}))
            document["scores"] = scores
            document["average"] = core.calculate_average(scores)
        document["updated_at"] = datetime.now()
        return clone_student(document)

    def delete_student(self, student_id: str) -> bool:
        return self._students.pop(student_id, None) is not None

    def add_exam_record(self, student_id: str, payload: Dict[str, Any]) -> core.StudentDocument:
        document = self._students.get(student_id)
        if not document:
            raise NotFoundError("未找到学生")
        document.setdefault("exam_records", []).append(normalize_exam_record(payload))
        document["updated_at"] = datetime.now()
        return clone_student(document)

    def list_exam_records(
        self,
        query: str = "",
        class_name: str = "",
        subject: str = "",
        exam_type: str = "",
        term: str = "",
        min_score: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        return flatten_exam_records(
            self._students.values(),
            query=query,
            class_name=class_name,
            subject=subject,
            exam_type=exam_type,
            term=term,
            min_score=min_score,
        )

    def delete_exam_record(self, student_id: str, record_id: str) -> core.StudentDocument:
        document = self._students.get(student_id)
        if not document:
            raise NotFoundError("未找到学生")

        original_count = len(document.get("exam_records", []) or [])
        document["exam_records"] = [
            record
            for record in document.get("exam_records", []) or []
            if str(record.get("record_id")) != record_id
        ]
        if len(document["exam_records"]) == original_count:
            raise NotFoundError("未找到考试记录")

        document["updated_at"] = datetime.now()
        return clone_student(document)

    def reset_demo_data(self) -> Dict[str, Any]:
        self._students = {}
        for student in core.build_demo_students():
            document, _ = ensure_exam_record_ids(student)
            self._students[document["student_id"]] = document
        return self.get_summary()

    def get_summary(self) -> Dict[str, Any]:
        return build_summary(self._students.values())

    def get_statistics(self) -> Dict[str, Any]:
        return build_statistics(self._students.values())

    def export_payload(self) -> Dict[str, Any]:
        return {
            "generated_at": datetime.now(),
            "mode": "memory",
            "summary": self.get_summary(),
            "statistics": self.get_statistics(),
            "students": self.list_students(),
            "exam_records": self.list_exam_records(),
            "indexes": core.get_index_specs(),
        }


class MongoStudentStore:
    def __init__(self, collection: Any):
        self.collection = collection

    def _normalize_student(self, student: Optional[core.StudentDocument]) -> Optional[core.StudentDocument]:
        if not student:
            return None

        document, changed = ensure_exam_record_ids(student)
        if changed:
            self.collection.update_one(
                {"student_id": document.get("student_id")},
                {"$set": {"exam_records": document.get("exam_records", [])}},
            )
        return to_jsonable(document)

    def list_students(
        self,
        query: str = "",
        class_name: str = "",
        subject: str = "",
        min_score: Optional[float] = None,
    ) -> List[core.StudentDocument]:
        mongo_query: Dict[str, Any] = {}
        if query:
            mongo_query["$or"] = [
                {"student_id": {"$regex": query, "$options": "i"}},
                {"name": {"$regex": query, "$options": "i"}},
                {"class_name": {"$regex": query, "$options": "i"}},
            ]
        if class_name:
            mongo_query["class_name"] = class_name
        if subject:
            mongo_query[f"scores.{subject}"] = {"$exists": True}
        if min_score is not None:
            score_field = f"scores.{subject}" if subject else "average"
            existing = mongo_query.get(score_field, {})
            existing["$gte"] = min_score
            mongo_query[score_field] = existing
        return [
            normalized
            for student in self.collection.find(mongo_query).sort("student_id", 1)
            if (normalized := self._normalize_student(student)) is not None
        ]

    def get_student(self, student_id: str) -> Optional[core.StudentDocument]:
        student = self.collection.find_one({"student_id": student_id})
        return self._normalize_student(student)

    def add_student(self, payload: Dict[str, Any]) -> core.StudentDocument:
        _, _, _, DuplicateKeyError, _, _ = core._load_pymongo()
        document = core.build_student_document(
            student_id=_clean_text(payload, "student_id", "学号"),
            name=_clean_text(payload, "name", "姓名"),
            class_name=_clean_text(payload, "class_name", "班级"),
            scores=normalize_scores(payload.get("scores", {})),
        )
        try:
            self.collection.insert_one(document)
        except DuplicateKeyError as exc:
            raise ValidationError("学号已存在") from exc
        return to_jsonable(document)

    def update_student(self, student_id: str, payload: Dict[str, Any]) -> core.StudentDocument:
        student = self.collection.find_one({"student_id": student_id})
        if not student:
            raise NotFoundError("未找到学生")

        update_data: Dict[str, Any] = {}
        if "name" in payload:
            update_data["name"] = _clean_text(payload, "name", "姓名")
        if "class_name" in payload:
            update_data["class_name"] = _clean_text(payload, "class_name", "班级")
        if "scores" in payload:
            scores = normalize_scores(payload.get("scores", {}))
            update_data["scores"] = scores
            update_data["average"] = core.calculate_average(scores)
        update_data["updated_at"] = datetime.now()

        self.collection.update_one({"student_id": student_id}, {"$set": update_data})
        return self.get_student(student_id) or {}

    def delete_student(self, student_id: str) -> bool:
        return self.collection.delete_one({"student_id": student_id}).deleted_count > 0

    def add_exam_record(self, student_id: str, payload: Dict[str, Any]) -> core.StudentDocument:
        if not self.collection.find_one({"student_id": student_id}):
            raise NotFoundError("未找到学生")
        self.collection.update_one(
            {"student_id": student_id},
            {"$push": {"exam_records": normalize_exam_record(payload)}, "$set": {"updated_at": datetime.now()}},
        )
        return self.get_student(student_id) or {}

    def list_exam_records(
        self,
        query: str = "",
        class_name: str = "",
        subject: str = "",
        exam_type: str = "",
        term: str = "",
        min_score: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        return flatten_exam_records(
            self.list_students(),
            query=query,
            class_name=class_name,
            subject=subject,
            exam_type=exam_type,
            term=term,
            min_score=min_score,
        )

    def delete_exam_record(self, student_id: str, record_id: str) -> core.StudentDocument:
        student = self.collection.find_one({"student_id": student_id})
        if not student:
            raise NotFoundError("未找到学生")

        document = self._normalize_student(student) or {}
        if not any(str(record.get("record_id")) == record_id for record in document.get("exam_records", []) or []):
            raise NotFoundError("未找到考试记录")

        self.collection.update_one(
            {"student_id": student_id},
            {"$pull": {"exam_records": {"record_id": record_id}}, "$set": {"updated_at": datetime.now()}},
        )
        return self.get_student(student_id) or {}

    def reset_demo_data(self) -> Dict[str, Any]:
        for document in core.build_demo_students():
            self.collection.update_one({"student_id": document["student_id"]}, {"$set": document}, upsert=True)
        return self.get_summary()

    def get_summary(self) -> Dict[str, Any]:
        return build_summary(self.list_students())

    def get_statistics(self) -> Dict[str, Any]:
        return build_statistics(self.list_students())

    def export_payload(self) -> Dict[str, Any]:
        return {
            "generated_at": datetime.now(),
            "mode": "mongo",
            "summary": self.get_summary(),
            "statistics": self.get_statistics(),
            "students": self.list_students(),
            "exam_records": self.list_exam_records(),
            "indexes": core.get_index_specs(),
        }


def parse_score_filter(value: str) -> Optional[float]:
    value = value.strip()
    if not value:
        return None
    return core.parse_score(value)


def build_handler(store: Any, user_store: Any, teacher_store: Any = None, class_store: Any = None, subject_store: Any = None):
    class StudentScoreRequestHandler(BaseHTTPRequestHandler):
        server_version = "StudentScoreWeb/1.0"

        def log_message(self, format: str, *args: Any) -> None:
            return

        # --- Auth helpers ---------------------------------------------------

        def get_current_user(self) -> Optional[Dict[str, Any]]:
            token = parse_cookies(self.headers).get("session_token", "")
            return get_session(token) if token else None

        def require_auth(self) -> Optional[Dict[str, Any]]:
            user = self.get_current_user()
            if not user:
                self.send_error_json("未登录，请先登录", HTTPStatus.UNAUTHORIZED)
                return None
            # Verify user still exists in store (handles deleted-user sessions)
            if user_store and not user_store.find_by_id(user["user_id"]):
                token = parse_cookies(self.headers).get("session_token", "")
                delete_session(token)
                self.send_error_json("账号已被删除，请重新登录", HTTPStatus.UNAUTHORIZED)
                return None
            # Admin is always verified; teacher must complete verification
            if user.get("role") != "admin" and not user.get("verified"):
                self.send_error_json("请先完成身份验证", HTTPStatus.FORBIDDEN)
                return None
            return user

        def require_admin(self) -> Optional[Dict[str, Any]]:
            user = self.require_auth()
            if user and user.get("role") != "admin":
                self.send_error_json("需要管理员权限", HTTPStatus.FORBIDDEN)
                return None
            return user

        def get_teacher_for_student(self, student_id: str) -> Optional[Dict[str, Any]]:
            """Get the teacher responsible for a given student."""
            student = store.get_student(student_id)
            if not student:
                return None
            tid = student.get("teacher_id", "")
            if not tid:
                return None
            return teacher_store.get_by_id(tid) if teacher_store else None

        def send_json_with_cookies(
            self, payload: Any, status: HTTPStatus = HTTPStatus.OK, extra_headers: Optional[Dict[str, str]] = None
        ) -> None:
            data = json.dumps(to_jsonable(payload), ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            if extra_headers:
                for key, value in extra_headers.items():
                    self.send_header(key, value)
            self.end_headers()
            self.wfile.write(data)

        # --- HTTP methods ---------------------------------------------------

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path.startswith("/api/"):
                self.handle_api_get(parsed.path, parse_qs(parsed.query))
                return
            # Redirect root to login if not authenticated
            if parsed.path in ("", "/"):
                token = parse_cookies(self.headers).get("session_token", "")
                if not get_session(token):
                    self.send_response(HTTPStatus.FOUND)
                    self.send_header("Location", "/login.html")
                    self.end_headers()
                    return
            self.serve_static(parsed.path)

        def do_POST(self) -> None:
            self.handle_write_request("POST")

        def do_PUT(self) -> None:
            self.handle_write_request("PUT")

        def do_DELETE(self) -> None:
            self.handle_write_request("DELETE")

        def read_json(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length == 0:
                return {}
            try:
                return json.loads(self.rfile.read(length).decode("utf-8"))
            except json.JSONDecodeError as exc:
                raise ValidationError("请求体必须是合法 JSON") from exc

        def send_json(self, payload: Any, status: HTTPStatus = HTTPStatus.OK) -> None:
            data = json.dumps(to_jsonable(payload), ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def send_error_json(self, message: str, status: HTTPStatus) -> None:
            self.send_json({"error": message}, status)

        def handle_api_get(self, path: str, params: Dict[str, List[str]]) -> None:
            try:
                if path == "/api/me":
                    user = self.get_current_user()
                    if not user:
                        self.send_error_json("未登录", HTTPStatus.UNAUTHORIZED)
                    else:
                        resp = dict(user)
                        # Attach teacher info if linked
                        if user.get("teacher_id") and teacher_store:
                            teacher = teacher_store.get_by_id(user["teacher_id"])
                            if teacher:
                                resp["teacher_name"] = teacher.get("name", "")
                                resp["teacher_employee_id"] = teacher.get("employee_id", "")
                        self.send_json(resp)
                elif path == "/api/admin/users":
                    admin = self.require_admin()
                    if admin:
                        self.send_json(user_store.list_users())
                elif path == "/api/summary":
                    self.send_json(store.get_summary())
                elif path == "/api/statistics":
                    self.send_json(store.get_statistics())
                elif path == "/api/students":
                    self.send_json(
                        store.list_students(
                            query=params.get("query", [""])[0],
                            class_name=params.get("class_name", [""])[0],
                            subject=params.get("subject", [""])[0],
                            min_score=parse_score_filter(params.get("min_score", [""])[0]),
                        )
                    )
                elif path == "/api/exam-records":
                    self.send_json(
                        store.list_exam_records(
                            query=params.get("query", [""])[0],
                            class_name=params.get("class_name", [""])[0],
                            subject=params.get("subject", [""])[0],
                            exam_type=params.get("exam_type", [""])[0],
                            term=params.get("term", [""])[0],
                            min_score=parse_score_filter(params.get("min_score", [""])[0]),
                        )
                    )
                elif path.startswith("/api/students/"):
                    student_id = unquote(path.removeprefix("/api/students/"))
                    student = store.get_student(student_id)
                    if not student:
                        raise NotFoundError("未找到学生")
                    self.send_json(student)
                elif path == "/api/indexes":
                    self.send_json(core.get_index_specs())
                elif path == "/api/export":
                    self.send_json(store.export_payload())
                # --- Teachers ---
                elif path == "/api/teachers":
                    self.send_json(teacher_store.list_all() if teacher_store else [])
                elif path.startswith("/api/teachers/"):
                    teacher_id = unquote(path.removeprefix("/api/teachers/"))
                    t = teacher_store.get_by_id(teacher_id) if teacher_store else None
                    if not t:
                        raise NotFoundError("未找到教师")
                    self.send_json(t)
                # --- Classes ---
                elif path == "/api/classes":
                    self.send_json(class_store.list_all() if class_store else [])
                elif path.startswith("/api/classes/"):
                    class_id = unquote(path.removeprefix("/api/classes/"))
                    c = class_store.get_by_id(class_id) if class_store else None
                    if not c:
                        raise NotFoundError("未找到班级")
                    self.send_json(c)
                # --- Subjects ---
                elif path == "/api/subjects":
                    self.send_json(subject_store.list_all() if subject_store else [])
                elif path.startswith("/api/subjects/"):
                    subject_id = unquote(path.removeprefix("/api/subjects/"))
                    s = subject_store.get_by_id(subject_id) if subject_store else None
                    if not s:
                        raise NotFoundError("未找到科目")
                    self.send_json(s)
                else:
                    self.send_error_json("接口不存在", HTTPStatus.NOT_FOUND)
            except ValidationError as exc:
                self.send_error_json(str(exc), HTTPStatus.BAD_REQUEST)
            except NotFoundError as exc:
                self.send_error_json(str(exc), HTTPStatus.NOT_FOUND)

        def handle_write_request(self, method: str) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            try:
                # --- Avatar upload (multipart, not JSON) --------------------
                if method == "POST" and path == "/api/avatar":
                    user = self.require_auth()
                    if not user:
                        return
                    content_type = self.headers.get("Content-Type", "")
                    if "multipart/form-data" not in content_type:
                        raise ValidationError("请使用表单上传文件")
                    length = int(self.headers.get("Content-Length", "0") or "0")
                    raw_body = self.rfile.read(length)
                    form = parse_multipart(self.headers, raw_body)
                    file_info = form.get("avatar")
                    if not file_info or not isinstance(file_info, dict):
                        raise ValidationError("请选择头像文件")
                    avatar_url = save_avatar(user["user_id"], file_info)
                    updated = user_store.update_avatar(user["user_id"], avatar_url)
                    # Update session avatar
                    token = parse_cookies(self.headers).get("session_token", "")
                    session = get_session(token)
                    if session:
                        session["avatar"] = avatar_url
                    self.send_json(updated)
                    return

                payload = self.read_json()

                # --- Auth routes (no login required) -----------------------
                if method == "POST" and path == "/api/register":
                    # Teacher registration: must link to a teacher record
                    teacher_id = _clean_text(payload, "teacher_id", "关联教师")
                    if not teacher_store or not teacher_store.get_by_id(teacher_id):
                        raise ValidationError("未找到该教师记录")
                    # Check if teacher already linked to an existing user
                    existing_user_id = teacher_store.get_by_id(teacher_id).get("user_id")
                    if existing_user_id and user_store.find_by_id(existing_user_id):
                        raise ValidationError("该教师已被其他账号关联")
                    user = user_store.create_user(
                        username=_clean_text(payload, "username", "用户名"),
                        password=_clean_text(payload, "password", "密码"),
                        role="user",
                    )
                    # Link teacher to user
                    teacher_store.update(teacher_id, {"user_id": user["user_id"]})
                    # Session: not verified yet (must confirm name + employee_id)
                    token = create_session(user, teacher_id=teacher_id, verified=False)
                    resp = dict(user)
                    resp["need_verify"] = True
                    resp["teacher_id"] = teacher_id
                    self.send_json_with_cookies(
                        resp, HTTPStatus.CREATED,
                        {"Set-Cookie": set_cookie_header("session_token", token)},
                    )
                    return

                if method == "POST" and path == "/api/login":
                    user = user_store.authenticate(
                        _clean_text(payload, "username", "用户名"),
                        _clean_text(payload, "password", "密码"),
                    )
                    if not user:
                        self.send_error_json("用户名或密码错误", HTTPStatus.UNAUTHORIZED)
                        return
                    # Find linked teacher
                    teacher = teacher_store.get_by_user_id(user["user_id"]) if teacher_store else None
                    teacher_id = teacher["teacher_id"] if teacher else ""
                    is_admin = user.get("role") == "admin"
                    verified = is_admin  # admin is always verified
                    token = create_session(user, teacher_id=teacher_id, verified=verified)
                    resp = dict(user)
                    resp["teacher_id"] = teacher_id
                    if not is_admin and not teacher:
                        resp["need_verify"] = False
                        resp["error"] = "您的账号未关联教师记录，请联系管理员"
                    elif not is_admin:
                        resp["need_verify"] = True
                    self.send_json_with_cookies(
                        resp, HTTPStatus.OK,
                        {"Set-Cookie": set_cookie_header("session_token", token)},
                    )
                    return

                if method == "POST" and path == "/api/verify":
                    # Teacher verification: check name + employee_id against teacher record
                    token = parse_cookies(self.headers).get("session_token", "")
                    session = get_session(token)
                    if not session:
                        self.send_error_json("未登录", HTTPStatus.UNAUTHORIZED)
                        return
                    if session.get("verified"):
                        self.send_json({"ok": True, "message": "已验证"})
                        return
                    teacher_id = session.get("teacher_id", "")
                    if not teacher_id or not teacher_store:
                        self.send_error_json("无关联教师记录", HTTPStatus.BAD_REQUEST)
                        return
                    teacher = teacher_store.get_by_id(teacher_id)
                    if not teacher:
                        self.send_error_json("未找到教师记录", HTTPStatus.BAD_REQUEST)
                        return
                    name = _clean_text(payload, "name", "真名")
                    employee_id = _clean_text(payload, "employee_id", "工号")
                    if name != teacher.get("name") or employee_id != teacher.get("employee_id"):
                        self.send_error_json("真名或工号不正确", HTTPStatus.UNAUTHORIZED)
                        return
                    # Mark as verified
                    session["verified"] = True
                    self.send_json({"ok": True, "message": "验证成功"})
                    return

                if method == "POST" and path == "/api/logout":
                    token = parse_cookies(self.headers).get("session_token", "")
                    if token:
                        delete_session(token)
                    self.send_json_with_cookies(
                        {"ok": True}, HTTPStatus.OK,
                        {"Set-Cookie": set_cookie_header("session_token", "", max_age=0)},
                    )
                    return

                # --- Admin routes (admin only) ------------------------------
                if method == "PUT" and path.startswith("/api/admin/users/"):
                    admin = self.require_admin()
                    if admin:
                        user_id = unquote(path.removeprefix("/api/admin/users/"))
                        result = user_store.update_user(user_id, payload)
                        self.send_json(result)
                    return

                if method == "DELETE" and path.startswith("/api/admin/users/"):
                    admin = self.require_admin()
                    if admin:
                        user_id = unquote(path.removeprefix("/api/admin/users/"))
                        # Clear teacher link before deleting user
                        if teacher_store:
                            teacher = teacher_store.get_by_user_id(user_id)
                            if teacher:
                                teacher_store.update(teacher["teacher_id"], {"user_id": ""})
                        if not user_store.delete_user(user_id):
                            raise NotFoundError("未找到用户")
                        self.send_json({"deleted": True})
                    return

                if method == "POST" and path == "/api/admin/create-teacher-user":
                    admin = self.require_admin()
                    if not admin:
                        return
                    teacher_id = _clean_text(payload, "teacher_id", "关联教师")
                    if not teacher_store or not teacher_store.get_by_id(teacher_id):
                        raise ValidationError("未找到该教师记录")
                    existing_user_id = teacher_store.get_by_id(teacher_id).get("user_id")
                    if existing_user_id and user_store.find_by_id(existing_user_id):
                        raise ValidationError("该教师已被其他账号关联")
                    username = _clean_text(payload, "username", "用户名")
                    password = _clean_text(payload, "password", "密码")
                    user = user_store.create_user(username=username, password=password, role="user")
                    teacher_store.update(teacher_id, {"user_id": user["user_id"]})
                    resp = dict(user)
                    resp["teacher_id"] = teacher_id
                    self.send_json(resp, HTTPStatus.CREATED)
                    return

                # --- Teacher / Class / Subject routes (admin only) -----------
                if (method == "POST" and path == "/api/teachers") or \
                   (method == "PUT" and path.startswith("/api/teachers/")) or \
                   (method == "DELETE" and path.startswith("/api/teachers/")) or \
                   (method == "POST" and path == "/api/classes") or \
                   (method == "PUT" and path.startswith("/api/classes/")) or \
                   (method == "DELETE" and path.startswith("/api/classes/")) or \
                   (method == "POST" and path == "/api/subjects") or \
                   (method == "PUT" and path.startswith("/api/subjects/")) or \
                   (method == "DELETE" and path.startswith("/api/subjects/")):
                    admin = self.require_admin()
                    if not admin:
                        return
                    # Teachers
                    if method == "POST" and path == "/api/teachers":
                        self.send_json(teacher_store.create(payload), HTTPStatus.CREATED)
                    elif method == "PUT" and path.startswith("/api/teachers/"):
                        tid = unquote(path.removeprefix("/api/teachers/"))
                        self.send_json(teacher_store.update(tid, payload))
                    elif method == "DELETE" and path.startswith("/api/teachers/"):
                        tid = unquote(path.removeprefix("/api/teachers/"))
                        if not teacher_store.delete(tid):
                            raise NotFoundError("未找到教师")
                        self.send_json({"deleted": True})
                    # Classes
                    elif method == "POST" and path == "/api/classes":
                        self.send_json(class_store.create(payload), HTTPStatus.CREATED)
                    elif method == "PUT" and path.startswith("/api/classes/"):
                        cid = unquote(path.removeprefix("/api/classes/"))
                        self.send_json(class_store.update(cid, payload))
                    elif method == "DELETE" and path.startswith("/api/classes/"):
                        cid = unquote(path.removeprefix("/api/classes/"))
                        if not class_store.delete(cid):
                            raise NotFoundError("未找到班级")
                        self.send_json({"deleted": True})
                    # Subjects
                    elif method == "POST" and path == "/api/subjects":
                        self.send_json(subject_store.create(payload), HTTPStatus.CREATED)
                    elif method == "PUT" and path.startswith("/api/subjects/"):
                        sid = unquote(path.removeprefix("/api/subjects/"))
                        self.send_json(subject_store.update(sid, payload))
                    elif method == "DELETE" and path.startswith("/api/subjects/"):
                        sid = unquote(path.removeprefix("/api/subjects/"))
                        if not subject_store.delete(sid):
                            raise NotFoundError("未找到科目")
                        self.send_json({"deleted": True})
                    return

                # --- Student routes (auth required, with ownership checks) --
                user = self.require_auth()
                if not user:
                    return

                # Admin can do everything; teacher has restrictions
                is_admin = user.get("role") == "admin"
                teacher_id = user.get("teacher_id", "")

                # Students CRUD
                if method == "POST" and path == "/api/students":
                    # Only admin can add students
                    if not is_admin:
                        self.send_error_json("需要管理员权限", HTTPStatus.FORBIDDEN)
                        return
                    self.send_json(store.add_student(payload), HTTPStatus.CREATED)
                elif method == "POST" and path == "/api/demo/reset":
                    if not is_admin:
                        self.send_error_json("需要管理员权限", HTTPStatus.FORBIDDEN)
                        return
                    self.send_json(store.reset_demo_data())
                elif method == "POST" and path.startswith("/api/students/") and path.endswith("/exam-records"):
                    # Teacher can add exam records for own students only
                    student_id = unquote(path.removeprefix("/api/students/").removesuffix("/exam-records").strip("/"))
                    if not is_admin:
                        student = store.get_student(student_id)
                        if not student or student.get("teacher_id") != teacher_id:
                            self.send_error_json("只能管理自己负责学生的考试记录", HTTPStatus.FORBIDDEN)
                            return
                    self.send_json(store.add_exam_record(student_id, payload), HTTPStatus.CREATED)
                elif method == "DELETE" and "/exam-records/" in path and path.startswith("/api/students/"):
                    # Only admin can delete exam records
                    if not is_admin:
                        self.send_error_json("需要管理员权限", HTTPStatus.FORBIDDEN)
                        return
                    suffix = path.removeprefix("/api/students/")
                    student_id, _, record_id = suffix.partition("/exam-records/")
                    self.send_json(store.delete_exam_record(unquote(student_id), unquote(record_id)))
                elif method == "PUT" and path.startswith("/api/students/"):
                    # Teacher can update scores for own students only
                    student_id = unquote(path.removeprefix("/api/students/"))
                    if not is_admin:
                        student = store.get_student(student_id)
                        if not student or student.get("teacher_id") != teacher_id:
                            self.send_error_json("只能修改自己负责学生的成绩", HTTPStatus.FORBIDDEN)
                            return
                    self.send_json(store.update_student(student_id, payload))
                elif method == "DELETE" and path.startswith("/api/students/"):
                    # Only admin can delete students
                    if not is_admin:
                        self.send_error_json("需要管理员权限", HTTPStatus.FORBIDDEN)
                        return
                    student_id = unquote(path.removeprefix("/api/students/"))
                    if not store.delete_student(student_id):
                        raise NotFoundError("未找到学生")
                    self.send_json({"deleted": True})
                else:
                    self.send_error_json("接口不存在", HTTPStatus.NOT_FOUND)
            except ValidationError as exc:
                self.send_error_json(str(exc), HTTPStatus.BAD_REQUEST)
            except NotFoundError as exc:
                self.send_error_json(str(exc), HTTPStatus.NOT_FOUND)

        def serve_static(self, path: str) -> None:
            target = "index.html" if path in ("", "/") else path.lstrip("/")
            file_path = (STATIC_DIR / target).resolve()
            if not str(file_path).startswith(str(STATIC_DIR.resolve())) or not file_path.exists() or file_path.is_dir():
                self.send_error(HTTPStatus.NOT_FOUND)
                return

            content = file_path.read_bytes()
            mime_type, _ = mimetypes.guess_type(str(file_path))
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mime_type or "application/octet-stream")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

    return StudentScoreRequestHandler


def run(host: str, port: int, use_mongo: bool) -> None:
    client = None
    db = None
    if use_mongo:
        client, db, students, teachers_col, admins_col, classes_col, subjects_col = core.connect_mongodb()
        store = MongoStudentStore(students)
        user_store = MongoUserStore(db["users"])
        teacher_store = MongoTeacherStore(teachers_col)
        class_store = MongoClassStore(classes_col)
        subject_store = MongoSubjectStore(subjects_col)
    else:
        store = InMemoryStudentStore.with_demo_data()
        user_store = InMemoryUserStore()
        teacher_store = InMemoryTeacherStore()
        class_store = InMemoryClassStore()
        subject_store = InMemorySubjectStore()

    # Seed default admin only if no admin user exists
    has_admin = any(u.get("role") == "admin" for u in user_store.list_users())
    if not has_admin:
        user_store.create_user("admin", "admin123", role="admin")
        print("已创建默认管理员账户：admin / admin123")

    # Seed demo data for new collections if empty
    if not teacher_store.list_all():
        for t in core.build_demo_teachers():
            teacher_store.create(t)
    if not class_store.list_all():
        for c in core.build_demo_classes():
            class_store.create(c)
    if not subject_store.list_all():
        for s in core.build_demo_subjects():
            subject_store.create(s)

    server = ThreadingHTTPServer(
        (host, port),
        build_handler(store, user_store, teacher_store, class_store, subject_store),
    )
    mode = "MongoDB" if use_mongo else "内存演示"
    print(f"学生成绩管理系统 Web 已启动：{mode}模式")
    print(f"访问地址：http://{host}:{port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止。")
    finally:
        server.server_close()
        if client is not None:
            client.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="学生成绩管理系统 Web 初版")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--mongo", action="store_true", help="使用 MongoDB 持久化数据，默认使用内存演示数据")
    args = parser.parse_args()
    run(args.host, args.port, args.mongo)


if __name__ == "__main__":
    main()
