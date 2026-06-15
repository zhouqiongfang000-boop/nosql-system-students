# 核心功能补齐说明

本次补齐围绕 Web 管理台的成绩管理闭环：学生档案、考试记录、统计分析和导出数据保持一致。

## 数据结构调整

`exam_records` 数组中的每条考试记录新增 `record_id` 字段：

```json
{
  "record_id": "exam_2026001_2",
  "subject": "数据库",
  "score": 92,
  "exam_type": "期末",
  "term": "2026春",
  "recorded_at": "datetime"
}
```

用途：

- 前端可以定位并删除单条考试记录。
- 旧 MongoDB 数据如果缺少 `record_id`，后端读取时会按学生学号和数组位置补齐并写回。
- 演示数据使用确定性的 `exam_<student_id>_<index>`，便于课堂展示和测试。

## 新增索引

| 索引 | 字段 | 用途 |
| --- | --- | --- |
| `idx_exam_record_id` | `exam_records.record_id` | 定位数组中的单条考试记录 |
| `idx_exam_lookup` | `exam_records.subject`, `exam_records.exam_type`, `exam_records.term` | 按科目、考试类型、学期组合筛选考试记录 |

原有学号唯一索引、班级索引、班级平均分复合索引和考试科目多键索引继续保留。

## 新增后端接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/api/statistics` | 返回综合排名、班级统计、科目统计、考试类型和学期分布 |
| `GET` | `/api/exam-records` | 展开查询所有考试记录，支持 `query`、`class_name`、`subject`、`exam_type`、`term`、`min_score` |
| `DELETE` | `/api/students/{student_id}/exam-records/{record_id}` | 删除指定学生的一条考试记录 |

`/api/export` 现在同时包含 `statistics` 和展开后的 `exam_records`，便于验收或备份。

## 前端页面调整

- 新增“考试”页面：支持按关键词、班级、科目、考试类型、学期和最低分筛选考试记录，并可删除单条记录。
- 强化“统计”页面：展示科目统计、综合排名和班级表现。
- 保持简洁后台风格：低装饰、高信息密度、清晰表格和稳定响应式布局。
