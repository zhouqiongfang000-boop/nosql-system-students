# 数据库设计说明

## 数据库与集合

- 数据库名称：`student_score_system`
- 集合名称：`students`

系统采用单集合设计，每一条 MongoDB 文档对应一名学生。这样可以把学生基本信息、当前成绩和多次考试记录保存在同一个文档中，便于展示文档型数据库的灵活结构。

## 文档结构

```json
{
  "student_id": "2026001",
  "name": "张三",
  "class_name": "大数据一班",
  "scores": {
    "Python": 88,
    "数据库": 92,
    "数学": 85
  },
  "exam_records": [
    {
      "subject": "数据库",
      "score": 92,
      "exam_type": "期末",
      "term": "2026春",
      "recorded_at": "datetime"
    }
  ],
  "average": 88.33,
  "created_at": "datetime",
  "updated_at": "datetime"
}
```

## 字段说明

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `student_id` | String | 学号，学生唯一标识 |
| `name` | String | 学生姓名 |
| `class_name` | String | 班级名称 |
| `scores` | Object | 当前成绩嵌套文档，科目名作为动态字段 |
| `exam_records` | Array | 多次考试记录数组，每项是一个嵌套文档 |
| `average` | Number | 当前成绩平均分，由程序自动计算 |
| `created_at` | Date | 创建时间 |
| `updated_at` | Date | 更新时间 |

## MongoDB 特性体现

1. 动态字段  
   `scores` 中的科目字段不是固定的。不同学生可以保存不同科目，例如有的学生有 `数据库` 和 `Python`，有的学生有 `机器学习` 和 `深度学习`。

2. 嵌套文档  
   `scores` 是嵌套文档，适合保存一个学生的多科当前成绩。

3. 数组字段  
   `exam_records` 是数组，保存多次考试记录。系统可以通过 `$elemMatch` 查询某个学生是否有指定科目、考试类型或学期的考试记录。

4. 聚合统计  
   系统使用 MongoDB aggregation pipeline 完成班级平均分、科目平均分、分数段分布、及格率等统计。

5. 索引优化  
   系统启动时自动创建常用索引，提升学号查询、班级查询、排名和考试记录查询效率。

## 索引设计

| 索引名 | 字段 | 类型 | 用途 |
| --- | --- | --- | --- |
| `idx_student_id_unique` | `student_id` | 唯一索引 | 防止学号重复，加速按学号查询 |
| `idx_class_name` | `class_name` | 普通索引 | 加速按班级查询 |
| `idx_class_average` | `class_name`, `average` | 复合索引 | 支持班级内平均分排序 |
| `idx_exam_subject` | `exam_records.subject` | 多键索引 | 加速考试记录数组中的科目查询 |

## 查询示例

按学号查询：

```python
students.find_one({"student_id": "2026001"})
```

按动态科目查询：

```python
students.find({"scores.数据库": {"$exists": True}})
```

按分数区间查询：

```python
students.find({"scores.数据库": {"$gte": 90}})
```

按考试记录数组查询：

```python
students.find({
    "exam_records": {
        "$elemMatch": {
            "subject": "数据库",
            "exam_type": "期末",
            "term": "2026春"
        }
    }
})
```

班级平均分聚合：

```python
students.aggregate([
    {
        "$group": {
            "_id": "$class_name",
            "student_count": {"$sum": 1},
            "average_score": {"$avg": "$average"}
        }
    }
])
```
