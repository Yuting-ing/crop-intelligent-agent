# 接口与目录规范

本目录用于保存工具接口、后端 API、输入输出格式、文件命名、任务状态和错误码规范。以下内容仅作为阶段一调研起点，尚未冻结。

## 候选工具接口

- `inspect_image`
- `preprocess_image`
- `segment_crops`
- `calculate_area`

## 候选业务能力

- 提交任务
- 查询任务状态
- 查询分割结果
- 查询面积统计
- 查询知识图谱
- 下载报告

## 候选任务状态

`CREATED → VALIDATING → NEED_USER_INPUT / PLANNING → PREPROCESSING → SEGMENTING → CALCULATING → REPORTING → COMPLETED / FAILED`

## 待冻结内容

- 每个接口的输入、输出、字段类型和示例
- 影像格式、分类掩膜格式、面积结果格式
- 数据、模型、任务和结果文件命名规范
- 异步任务、日志、错误码和重试机制
- 接口版本与兼容性规则
