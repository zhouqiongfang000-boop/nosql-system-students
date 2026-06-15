"""学生成绩管理系统：Python + MongoDB 命令行版本。

该文件既可以直接运行进入菜单，也暴露一组纯函数，便于测试核心规则。
"""

from __future__ import annotations

import json
import uuid
from copy import deepcopy
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional


DEFAULT_MONGO_URI = "mongodb://localhost:27017/"
DATABASE_NAME = "student_score_system"
COLLECTION_NAME = "students"
TEACHERS_COLLECTION = "teachers"
ADMINS_COLLECTION = "admins"
CLASSES_COLLECTION = "classes"
SUBJECTS_COLLECTION = "subjects"


ScoreDict = Dict[str, float]
StudentDocument = Dict[str, Any]


def calculate_average(scores: ScoreDict) -> float:
    """根据成绩字典计算平均分，空成绩返回 0.0。"""
    if not scores:
        return 0.0
    return round(sum(float(score) for score in scores.values()) / len(scores), 2)


def parse_score(raw_value: str) -> float:
    """解析并校验 0 到 100 的成绩。"""
    value = raw_value.strip()
    if not value:
        raise ValueError("成绩不能为空")

    try:
        score = float(value)
    except ValueError as exc:
        raise ValueError("成绩必须是数字") from exc

    if score < 0 or score > 100:
        raise ValueError("成绩必须在 0 到 100 之间")
    return score


def get_score_band(score: float) -> str:
    """返回成绩分段名称。"""
    if score >= 90:
        return "优秀"
    if score >= 80:
        return "良好"
    if score >= 60:
        return "及格"
    return "不及格"


def build_student_document(
    student_id: str,
    name: str,
    class_name: str,
    scores: ScoreDict,
    exam_records: Optional[List[Dict[str, Any]]] = None,
    now: Optional[datetime] = None,
    teacher_id: str = "",
) -> StudentDocument:
    """构造学生文档，统一维护 average 和时间字段。"""
    timestamp = now or datetime.now()
    normalized_scores = {subject: float(score) for subject, score in scores.items()}
    return {
        "student_id": student_id.strip(),
        "name": name.strip(),
        "class_name": class_name.strip(),
        "teacher_id": teacher_id.strip(),
        "scores": normalized_scores,
        "exam_records": exam_records or [],
        "average": calculate_average(normalized_scores),
        "created_at": timestamp,
        "updated_at": timestamp,
    }


def build_exam_record(
    subject: str,
    score: float,
    exam_type: str,
    term: str,
    record_id: Optional[str] = None,
    recorded_at: Optional[datetime] = None,
) -> Dict[str, Any]:
    """构造一次考试记录，用于 exam_records 数组字段。"""
    return {
        "record_id": record_id or f"exam_{uuid.uuid4().hex[:12]}",
        "subject": subject.strip(),
        "score": float(score),
        "exam_type": exam_type.strip(),
        "term": term.strip(),
        "recorded_at": recorded_at or datetime.now(),
    }


def build_teacher_document(
    teacher_id: str,
    user_id: str,
    name: str,
    employee_id: str,
    department: str,
    phone: str = "",
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """构造教师文档。"""
    doc: Dict[str, Any] = {
        "teacher_id": teacher_id.strip(),
        "name": name.strip(),
        "employee_id": employee_id.strip(),
        "department": department.strip(),
        "phone": phone.strip(),
        "created_at": now or datetime.now(),
    }
    # Only include user_id when set, so sparse unique index allows multiple without it
    if user_id and user_id.strip():
        doc["user_id"] = user_id.strip()
    return doc


def build_admin_document(
    admin_id: str,
    user_id: str,
    name: str,
    permission_level: str = "normal",
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """构造管理员文档。"""
    doc: Dict[str, Any] = {
        "admin_id": admin_id.strip(),
        "name": name.strip(),
        "permission_level": permission_level.strip(),
        "created_at": now or datetime.now(),
    }
    if user_id and user_id.strip():
        doc["user_id"] = user_id.strip()
    return doc


def build_class_document(
    class_id: str,
    class_name: str,
    grade: str,
    head_teacher_id: str = "",
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """构造班级文档。"""
    return {
        "class_id": class_id.strip(),
        "class_name": class_name.strip(),
        "grade": grade.strip(),
        "head_teacher_id": head_teacher_id.strip(),
        "created_at": now or datetime.now(),
    }


def build_subject_document(
    subject_id: str,
    subject_name: str,
    description: str = "",
    credit: float = 0.0,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """构造科目文档。"""
    return {
        "subject_id": subject_id.strip(),
        "subject_name": subject_name.strip(),
        "description": description.strip(),
        "credit": float(credit),
        "created_at": now or datetime.now(),
    }


def build_demo_teachers() -> List[Dict[str, Any]]:
    """生成演示教师数据。"""
    fixed_time = datetime(2026, 5, 27, 9, 0, 0)
    return [
        build_teacher_document("T001", "", "李明", "EMP001", "计算机科学系", "13800001111", fixed_time),
        build_teacher_document("T002", "", "王芳", "EMP002", "数据科学系", "13800002222", fixed_time),
        build_teacher_document("T003", "", "张伟", "EMP003", "人工智能系", "13800003333", fixed_time),
    ]


def build_demo_classes() -> List[Dict[str, Any]]:
    """生成演示班级数据。"""
    fixed_time = datetime(2026, 5, 27, 9, 0, 0)
    return [
        build_class_document("C001", "大数据一班", "2026级", "T001", fixed_time),
        build_class_document("C002", "大数据二班", "2026级", "T002", fixed_time),
        build_class_document("C003", "人工智能一班", "2026级", "T003", fixed_time),
    ]


def build_demo_subjects() -> List[Dict[str, Any]]:
    """生成演示科目数据。"""
    fixed_time = datetime(2026, 5, 27, 9, 0, 0)
    return [
        build_subject_document("S001", "Python", "Python程序设计基础", 4.0, fixed_time),
        build_subject_document("S002", "数据库", "关系数据库原理与应用", 3.5, fixed_time),
        build_subject_document("S003", "数学", "高等数学", 5.0, fixed_time),
        build_subject_document("S004", "英语", "大学英语", 3.0, fixed_time),
        build_subject_document("S005", "数据挖掘", "数据挖掘技术与应用", 3.5, fixed_time),
        build_subject_document("S006", "机器学习", "机器学习原理与实践", 4.0, fixed_time),
        build_subject_document("S007", "深度学习", "深度学习与神经网络", 4.0, fixed_time),
        build_subject_document("S008", "数据结构", "数据结构与算法", 4.5, fixed_time),
        build_subject_document("S009", "算法", "算法设计与分析", 3.5, fixed_time),
    ]


def build_demo_students() -> List[StudentDocument]:
    """生成演示数据，刻意保留不同学生的不同科目组合。"""
    fixed_time = datetime(2026, 5, 27, 9, 0, 0)
    raw_students = [
        (
            "2026001",
            "张三",
            "大数据一班",
            "T001",
            {"Python": 88, "数据库": 92, "数学": 85},
            [
                {"subject": "数据库", "score": 90, "exam_type": "期中", "term": "2026春"},
                {"subject": "数据库", "score": 92, "exam_type": "期末", "term": "2026春"},
            ],
        ),
        (
            "2026002",
            "李四",
            "大数据一班",
            "T001",
            {"Python": 76, "数据库": 81, "英语": 79},
            [
                {"subject": "Python", "score": 74, "exam_type": "期中", "term": "2026春"},
                {"subject": "Python", "score": 76, "exam_type": "期末", "term": "2026春"},
            ],
        ),
        (
            "2026003",
            "王五",
            "大数据二班",
            "T002",
            {"数据库": 95, "数据挖掘": 91, "机器学习": 89},
            [
                {"subject": "机器学习", "score": 86, "exam_type": "期中", "term": "2026春"},
                {"subject": "机器学习", "score": 89, "exam_type": "期末", "term": "2026春"},
            ],
        ),
        (
            "2026004",
            "赵六",
            "大数据二班",
            "T002",
            {"Python": 59, "数据库": 66, "数学": 62},
            [
                {"subject": "数据库", "score": 58, "exam_type": "期中", "term": "2026春"},
                {"subject": "数据库", "score": 66, "exam_type": "补考", "term": "2026春"},
            ],
        ),
        (
            "2026005",
            "钱七",
            "人工智能一班",
            "T003",
            {"机器学习": 93, "深度学习": 96, "Python": 90},
            [
                {"subject": "深度学习", "score": 94, "exam_type": "期中", "term": "2026春"},
                {"subject": "深度学习", "score": 96, "exam_type": "期末", "term": "2026春"},
            ],
        ),
        (
            "2026006",
            "孙八",
            "人工智能一班",
            "T003",
            {"数据结构": 84, "算法": 87, "英语": 82},
            [
                {"subject": "算法", "score": 85, "exam_type": "期中", "term": "2026春"},
                {"subject": "算法", "score": 87, "exam_type": "期末", "term": "2026春"},
            ],
        ),
    ]

    students: List[StudentDocument] = []
    for student_id, name, class_name, teacher_id, scores, records in raw_students:
        normalized_records = []
        for index, record in enumerate(records, 1):
            normalized_records.append(
                build_exam_record(
                    record["subject"],
                    record["score"],
                    record["exam_type"],
                    record["term"],
                    record_id=f"exam_{student_id}_{index}",
                    recorded_at=fixed_time,
                )
            )
        students.append(
            build_student_document(student_id, name, class_name, scores, normalized_records, fixed_time, teacher_id)
        )
    return students


def get_index_specs() -> List[Dict[str, Any]]:
    """返回索引规划；方向用字符串表示，便于无 PyMongo 环境下测试。"""
    return [
        # --- students 集合索引 ---
        {
            "collection": "students",
            "name": "idx_student_id_unique",
            "keys": [("student_id", "asc")],
            "unique": True,
            "description": "保证学号唯一，并加速按学号查询。",
        },
        {
            "collection": "students",
            "name": "idx_class_name",
            "keys": [("class_name", "asc")],
            "unique": False,
            "description": "加速按班级查询和班级统计。",
        },
        {
            "collection": "students",
            "name": "idx_teacher_id",
            "keys": [("teacher_id", "asc")],
            "unique": False,
            "description": "加速按负责教师查询学生。",
        },
        {
            "collection": "students",
            "name": "idx_class_average",
            "keys": [("class_name", "asc"), ("average", "desc")],
            "unique": False,
            "description": "支持班级内按平均分排序和排名。",
        },
        {
            "collection": "students",
            "name": "idx_exam_subject",
            "keys": [("exam_records.subject", "asc")],
            "unique": False,
            "description": "多键索引，加速考试记录数组中的科目查询。",
        },
        {
            "collection": "students",
            "name": "idx_exam_record_id",
            "keys": [("exam_records.record_id", "asc")],
            "unique": False,
            "description": "定位数组中的单条考试记录，支持前端记录删除和后续维护。",
        },
        {
            "collection": "students",
            "name": "idx_exam_lookup",
            "keys": [
                ("exam_records.subject", "asc"),
                ("exam_records.exam_type", "asc"),
                ("exam_records.term", "asc"),
            ],
            "unique": False,
            "description": "按科目、考试类型和学期组合筛选考试记录。",
        },
        # --- teachers 集合索引 ---
        {
            "collection": "teachers",
            "name": "idx_teacher_id_unique",
            "keys": [("teacher_id", "asc")],
            "unique": True,
            "description": "保证教师编号唯一。",
        },
        {
            "collection": "teachers",
            "name": "idx_teacher_user_id",
            "keys": [("user_id", "asc")],
            "unique": True,
            "sparse": True,
            "description": "教师与用户一对一关联，仅对已关联用户建立唯一约束。",
        },
        {
            "collection": "teachers",
            "name": "idx_teacher_employee_id",
            "keys": [("employee_id", "asc")],
            "unique": True,
            "description": "保证工号唯一。",
        },
        # --- admins 集合索引 ---
        {
            "collection": "admins",
            "name": "idx_admin_id_unique",
            "keys": [("admin_id", "asc")],
            "unique": True,
            "description": "保证管理员编号唯一。",
        },
        {
            "collection": "admins",
            "name": "idx_admin_user_id",
            "keys": [("user_id", "asc")],
            "unique": True,
            "sparse": True,
            "description": "管理员与用户一对一关联，允许空值。",
        },
        # --- classes 集合索引 ---
        {
            "collection": "classes",
            "name": "idx_class_id_unique",
            "keys": [("class_id", "asc")],
            "unique": True,
            "description": "保证班级编号唯一。",
        },
        {
            "collection": "classes",
            "name": "idx_class_name_unique",
            "keys": [("class_name", "asc")],
            "unique": True,
            "description": "保证班级名称唯一。",
        },
        # --- subjects 集合索引 ---
        {
            "collection": "subjects",
            "name": "idx_subject_id_unique",
            "keys": [("subject_id", "asc")],
            "unique": True,
            "description": "保证科目编号唯一。",
        },
        {
            "collection": "subjects",
            "name": "idx_subject_name_unique",
            "keys": [("subject_name", "asc")],
            "unique": True,
            "description": "保证科目名称唯一。",
        },
    ]


def build_score_exists_query(subject: str) -> Dict[str, Any]:
    return {f"scores.{subject.strip()}": {"$exists": True}}


def build_score_threshold_query(subject: str, min_score: float) -> Dict[str, Any]:
    return {f"scores.{subject.strip()}": {"$gte": float(min_score)}}


def build_exam_record_query(
    subject: str,
    exam_type: Optional[str] = None,
    term: Optional[str] = None,
) -> Dict[str, Any]:
    elem_match: Dict[str, Any] = {"subject": subject.strip()}
    if exam_type:
        elem_match["exam_type"] = exam_type.strip()
    if term:
        elem_match["term"] = term.strip()
    return {"exam_records": {"$elemMatch": elem_match}}


def build_class_average_pipeline() -> List[Dict[str, Any]]:
    return [
        {
            "$group": {
                "_id": "$class_name",
                "student_count": {"$sum": 1},
                "average_score": {"$avg": "$average"},
                "max_average": {"$max": "$average"},
                "min_average": {"$min": "$average"},
            }
        },
        {"$sort": {"_id": 1}},
    ]


def build_subject_average_pipeline(subject: str) -> List[Dict[str, Any]]:
    field_name = f"scores.{subject.strip()}"
    field_ref = f"${field_name}"
    return [
        {"$match": {field_name: {"$exists": True}}},
        {
            "$group": {
                "_id": subject.strip(),
                "student_count": {"$sum": 1},
                "average_score": {"$avg": field_ref},
                "max_score": {"$max": field_ref},
                "min_score": {"$min": field_ref},
            }
        },
    ]


def build_score_band_pipeline(subject_or_average: str) -> List[Dict[str, Any]]:
    score_ref = "$average" if subject_or_average == "average" else f"$scores.{subject_or_average.strip()}"
    return [
        {
            "$project": {
                "score": score_ref,
                "band": {
                    "$switch": {
                        "branches": [
                            {"case": {"$gte": [score_ref, 90]}, "then": "优秀"},
                            {"case": {"$gte": [score_ref, 80]}, "then": "良好"},
                            {"case": {"$gte": [score_ref, 60]}, "then": "及格"},
                        ],
                        "default": "不及格",
                    }
                },
            }
        },
        {"$match": {"score": {"$ne": None}}},
        {"$group": {"_id": "$band", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
    ]


def build_pass_rate_pipeline(subject_or_average: str) -> List[Dict[str, Any]]:
    score_ref = "$average" if subject_or_average == "average" else f"$scores.{subject_or_average.strip()}"
    return [
        {
            "$project": {
                "score": score_ref,
                "passed": {"$cond": [{"$gte": [score_ref, 60]}, 1, 0]},
            }
        },
        {"$match": {"score": {"$ne": None}}},
        {
            "$group": {
                "_id": None,
                "student_count": {"$sum": 1},
                "passed_count": {"$sum": "$passed"},
            }
        },
        {
            "$project": {
                "_id": 0,
                "student_count": 1,
                "passed_count": 1,
                "pass_rate": {
                    "$cond": [
                        {"$eq": ["$student_count", 0]},
                        0,
                        {"$multiply": [{"$divide": ["$passed_count", "$student_count"]}, 100]},
                    ]
                },
            }
        },
    ]


def _load_pymongo():
    try:
        from pymongo import ASCENDING, DESCENDING, MongoClient
        from pymongo.errors import DuplicateKeyError, PyMongoError, ServerSelectionTimeoutError
    except ImportError as exc:
        raise RuntimeError("未安装 PyMongo，请先运行：pip install pymongo") from exc
    return MongoClient, ASCENDING, DESCENDING, DuplicateKeyError, PyMongoError, ServerSelectionTimeoutError


def create_indexes(collection: Any, collection_name: str) -> None:
    """为指定集合创建索引。"""
    _, ascending, descending, _, _, _ = _load_pymongo()
    direction_map = {"asc": ascending, "desc": descending}
    for spec in get_index_specs():
        if spec.get("collection") == collection_name:
            keys = [(field, direction_map[direction]) for field, direction in spec["keys"]]
            kwargs: Dict[str, Any] = {"name": spec["name"], "unique": spec["unique"]}
            if spec.get("sparse"):
                kwargs["sparse"] = True
            collection.create_index(keys, **kwargs)


def connect_mongodb(uri: str = DEFAULT_MONGO_URI):
    MongoClient, _, _, _, _, ServerSelectionTimeoutError = _load_pymongo()
    client = MongoClient(uri, serverSelectionTimeoutMS=3000)
    try:
        client.admin.command("ping")
    except ServerSelectionTimeoutError as exc:
        raise RuntimeError("MongoDB 连接失败，请确认本地 MongoDB 服务已启动。") from exc

    db = client[DATABASE_NAME]
    students = db[COLLECTION_NAME]
    teachers = db[TEACHERS_COLLECTION]
    admins_collection = db[ADMINS_COLLECTION]
    classes = db[CLASSES_COLLECTION]
    subjects = db[SUBJECTS_COLLECTION]

    create_indexes(students, "students")
    create_indexes(teachers, "teachers")
    create_indexes(admins_collection, "admins")
    create_indexes(classes, "classes")
    create_indexes(subjects, "subjects")

    return client, db, students, teachers, admins_collection, classes, subjects


def input_non_empty(prompt: str) -> str:
    while True:
        value = input(prompt).strip()
        if value:
            return value
        print("输入不能为空，请重新输入。")


def input_score(prompt: str = "请输入成绩（0-100）：") -> float:
    while True:
        try:
            return parse_score(input(prompt))
        except ValueError as exc:
            print(exc)


def input_scores() -> ScoreDict:
    print("开始录入当前成绩。科目名输入 q 结束。")
    scores: ScoreDict = {}
    while True:
        subject = input("请输入科目名称：").strip()
        if subject.lower() == "q":
            break
        if not subject:
            print("科目名称不能为空。")
            continue
        scores[subject] = input_score(f"请输入 {subject} 成绩：")

    if not scores:
        print("未录入成绩，平均分将为 0。")
    return scores


def format_score(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def format_student(student: StudentDocument) -> str:
    scores = student.get("scores", {})
    score_text = "，".join(f"{subject}:{format_score(score)}" for subject, score in scores.items()) or "暂无成绩"
    return (
        f"学号：{student.get('student_id')} | 姓名：{student.get('name')} | "
        f"班级：{student.get('class_name')} | 平均分：{format_score(student.get('average', 0))}\n"
        f"当前成绩：{score_text}"
    )


def print_student(student: Optional[StudentDocument]) -> None:
    if not student:
        print("未找到学生。")
        return
    print(format_student(student))
    exam_records = student.get("exam_records", [])
    if exam_records:
        print("考试记录：")
        for record in exam_records:
            print(
                f"  - {record.get('term')} {record.get('exam_type')} "
                f"{record.get('subject')}：{format_score(record.get('score'))}"
            )


def add_student(students: Any) -> None:
    _, _, _, DuplicateKeyError, _, _ = _load_pymongo()
    student_id = input_non_empty("请输入学号：")
    name = input_non_empty("请输入姓名：")
    class_name = input_non_empty("请输入班级：")
    scores = input_scores()
    document = build_student_document(student_id, name, class_name, scores)
    try:
        students.insert_one(document)
        print("学生添加成功。")
    except DuplicateKeyError:
        print("添加失败：学号已存在。")


def show_all_students(students: Any) -> None:
    result = list(students.find().sort("student_id", 1))
    if not result:
        print("暂无学生数据。")
        return
    for student in result:
        print_student(student)
        print("-" * 60)


def find_student(students: Any) -> Optional[StudentDocument]:
    student_id = input_non_empty("请输入要查询的学号：")
    student = students.find_one({"student_id": student_id})
    print_student(student)
    return student


def find_students_by_class(students: Any) -> None:
    class_name = input_non_empty("请输入班级名称：")
    result = list(students.find({"class_name": class_name}).sort("student_id", 1))
    if not result:
        print("该班级暂无学生。")
        return
    for student in result:
        print_student(student)
        print("-" * 60)


def update_student_info(students: Any) -> None:
    student_id = input_non_empty("请输入要修改的学号：")
    student = students.find_one({"student_id": student_id})
    if not student:
        print("未找到学生。")
        return

    print("当前信息：")
    print_student(student)
    new_name = input("请输入新姓名（直接回车表示不修改）：").strip()
    new_class = input("请输入新班级（直接回车表示不修改）：").strip()

    update_data: Dict[str, Any] = {}
    if new_name:
        update_data["name"] = new_name
    if new_class:
        update_data["class_name"] = new_class

    if not update_data:
        print("没有输入修改内容。")
        return

    update_data["updated_at"] = datetime.now()
    students.update_one({"student_id": student_id}, {"$set": update_data})
    print("学生基本信息修改成功。")


def update_current_score(students: Any) -> None:
    student_id = input_non_empty("请输入要修改成绩的学号：")
    student = students.find_one({"student_id": student_id})
    if not student:
        print("未找到学生。")
        return

    print_student(student)
    subject = input_non_empty("请输入要修改的科目：")
    score = input_score(f"请输入 {subject} 新成绩：")
    scores = dict(student.get("scores", {}))
    scores[subject] = score
    average = calculate_average(scores)

    students.update_one(
        {"student_id": student_id},
        {"$set": {"scores": scores, "average": average, "updated_at": datetime.now()}},
    )
    print(f"成绩修改成功，新的平均分为 {average:.2f}。")


def add_exam_record(students: Any) -> None:
    student_id = input_non_empty("请输入要添加考试记录的学号：")
    student = students.find_one({"student_id": student_id})
    if not student:
        print("未找到学生。")
        return

    subject = input_non_empty("请输入考试科目：")
    exam_type = input_non_empty("请输入考试类型（如期中/期末/补考）：")
    term = input_non_empty("请输入学期（如2026春）：")
    score = input_score(f"请输入 {subject} {exam_type} 成绩：")
    record = build_exam_record(subject, score, exam_type, term)

    students.update_one(
        {"student_id": student_id},
        {"$push": {"exam_records": record}, "$set": {"updated_at": datetime.now()}},
    )
    print("考试记录添加成功。")


def delete_student(students: Any) -> None:
    student_id = input_non_empty("请输入要删除的学号：")
    student = students.find_one({"student_id": student_id})
    if not student:
        print("未找到学生。")
        return

    print_student(student)
    confirm = input("确认删除该学生？输入 y 确认：").strip().lower()
    if confirm != "y":
        print("已取消删除。")
        return

    students.delete_one({"student_id": student_id})
    print("学生删除成功。")


def show_top_n(students: Any) -> None:
    raw_n = input("请输入 Top N 数量（默认 5）：").strip() or "5"
    try:
        limit = max(1, int(raw_n))
    except ValueError:
        print("数量必须是整数。")
        return

    result = list(students.find().sort("average", -1).limit(limit))
    if not result:
        print("暂无学生数据。")
        return
    for index, student in enumerate(result, 1):
        print(f"{index}. {student.get('name')}（{student.get('student_id')}）平均分：{format_score(student.get('average'))}")


def show_class_average(students: Any) -> None:
    result = list(students.aggregate(build_class_average_pipeline()))
    if not result:
        print("暂无统计数据。")
        return
    for item in result:
        print(
            f"班级：{item['_id']} | 人数：{item['student_count']} | "
            f"平均分：{item['average_score']:.2f} | "
            f"最高平均分：{item['max_average']:.2f} | 最低平均分：{item['min_average']:.2f}"
        )


def show_subject_average(students: Any) -> None:
    subject = input_non_empty("请输入科目名称：")
    result = list(students.aggregate(build_subject_average_pipeline(subject)))
    if not result:
        print("没有该科目的成绩数据。")
        return
    item = result[0]
    print(
        f"科目：{subject} | 人数：{item['student_count']} | "
        f"平均分：{item['average_score']:.2f} | 最高分：{item['max_score']:.2f} | 最低分：{item['min_score']:.2f}"
    )


def choose_stat_target() -> str:
    target = input("统计对象输入科目名，或输入 average 统计平均分（默认 average）：").strip()
    return target or "average"


def show_score_band_distribution(students: Any) -> None:
    target = choose_stat_target()
    result = list(students.aggregate(build_score_band_pipeline(target)))
    if not result:
        print("暂无统计数据。")
        return
    for item in result:
        print(f"{item['_id']}：{item['count']} 人")


def show_pass_rate(students: Any) -> None:
    target = choose_stat_target()
    result = list(students.aggregate(build_pass_rate_pipeline(target)))
    if not result:
        print("暂无统计数据。")
        return
    item = result[0]
    print(
        f"统计对象：{target} | 总人数：{item['student_count']} | "
        f"及格人数：{item['passed_count']} | 及格率：{item['pass_rate']:.2f}%"
    )


def query_by_subject_or_exam_record(students: Any) -> None:
    print("1. 查询拥有某科当前成绩的学生")
    print("2. 查询某科成绩不低于指定分数的学生")
    print("3. 查询拥有某科考试记录的学生")
    choice = input("请选择查询类型：").strip()

    subject = input_non_empty("请输入科目名称：")
    if choice == "1":
        query = build_score_exists_query(subject)
    elif choice == "2":
        min_score = input_score("请输入最低分：")
        query = build_score_threshold_query(subject, min_score)
    elif choice == "3":
        exam_type = input("请输入考试类型（可选）：").strip() or None
        term = input("请输入学期（可选）：").strip() or None
        query = build_exam_record_query(subject, exam_type, term)
    else:
        print("无效选择。")
        return

    result = list(students.find(query).sort("student_id", 1))
    print(f"MongoDB 查询条件：{json.dumps(query, ensure_ascii=False)}")
    if not result:
        print("没有匹配数据。")
        return
    for student in result:
        print_student(student)
        print("-" * 60)


def add_test_data(students: Any) -> None:
    count = 0
    for document in build_demo_students():
        students.update_one(
            {"student_id": document["student_id"]},
            {"$set": document},
            upsert=True,
        )
        count += 1
    print(f"测试数据写入完成，共准备 {count} 名学生。")


def clear_all_data(students: Any) -> None:
    confirm = input("该操作会清空所有学生数据。请输入 yes 确认：").strip()
    if confirm != "yes":
        print("已取消清空。")
        return
    result = students.delete_many({})
    print(f"已清空 {result.deleted_count} 条学生记录。")


def show_index_information() -> None:
    print("系统启动时会创建以下索引：")
    current_collection = ""
    for spec in get_index_specs():
        coll = spec.get("collection", "students")
        if coll != current_collection:
            current_collection = coll
            print(f"\n  [{coll} 集合]")
        key_text = ", ".join(f"{field}:{direction}" for field, direction in spec["keys"])
        unique_text = "，唯一索引" if spec["unique"] else ""
        print(f"  - {spec['name']} ({key_text}{unique_text})：{spec['description']}")


def print_menu() -> None:
    print("\n========== 学生成绩管理系统 ==========")
    print("1. 添加学生")
    print("2. 查看所有学生")
    print("3. 按学号查询学生")
    print("4. 按班级查询学生")
    print("5. 修改学生基本信息")
    print("6. 修改当前成绩")
    print("7. 添加考试记录")
    print("8. 删除学生")
    print("9. 成绩排名 Top N")
    print("10. 班级平均分统计")
    print("11. 科目平均分统计")
    print("12. 分数段统计")
    print("13. 及格率统计")
    print("14. 按科目/考试记录查询")
    print("15. 添加测试数据")
    print("16. 清空所有数据")
    print("17. 查看索引设计说明")
    print("0. 退出")


def menu(students: Any) -> None:
    actions = {
        "1": add_student,
        "2": show_all_students,
        "3": find_student,
        "4": find_students_by_class,
        "5": update_student_info,
        "6": update_current_score,
        "7": add_exam_record,
        "8": delete_student,
        "9": show_top_n,
        "10": show_class_average,
        "11": show_subject_average,
        "12": show_score_band_distribution,
        "13": show_pass_rate,
        "14": query_by_subject_or_exam_record,
        "15": add_test_data,
        "16": clear_all_data,
    }

    while True:
        print_menu()
        choice = input("请选择功能编号：").strip()
        if choice == "0":
            print("系统已退出。")
            break
        if choice == "17":
            show_index_information()
            continue

        action = actions.get(choice)
        if not action:
            print("无效选择，请重新输入。")
            continue

        try:
            action(students)
        except RuntimeError as exc:
            print(exc)
        except Exception as exc:  # 保持命令行演示不中断，同时展示可理解错误。
            print(f"操作失败：{exc}")


def main() -> None:
    try:
        client, _, students, _, _, _, _ = connect_mongodb()
    except RuntimeError as exc:
        print(exc)
        return

    print("MongoDB 连接成功，索引初始化完成。")
    try:
        menu(students)
    finally:
        client.close()


if __name__ == "__main__":
    main()
