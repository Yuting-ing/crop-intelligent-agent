# 接口与目录规范

本目录保存 MVP 的 API 接口、输入输出格式、工具衔接约定和文件命名规范。

## 文档

- [API 接口规范](./API_SPEC.md)
- [数据格式与命名规范](./DATA_FORMATS_AND_NAMING.md)
- [M2-04 面积计算工具完成记录](./M2_04_AREA_CALCULATOR_RECORD.md)
- [M3 API 与工具冻结契约（m3-v1.0）](./M3_API_TOOL_CONTRACT_V1.md)
- [M3 机器契约与 JSON Schema](./contracts/m3_v1/README.md)

## MVP 接口范围

- `GET /api/v1/health`：健康检查
- `GET /api/v1/samples`：演示样本列表
- `POST /api/v1/tasks`：提交分析任务
- `GET /api/v1/tasks/{task_id}`：查询任务状态
- `GET /api/v1/tasks/{task_id}/segmentation`：查询分类/分割结果
- `GET /api/v1/tasks/{task_id}/area`：查询面积统计
- `GET /api/v1/tasks/{task_id}/report`：查询报告
- `GET /api/v1/tasks/{task_id}/files/{filename}`：下载结果文件
- `POST /api/v1/knowledge/query`：知识图谱预留接口（MVP 返回 501）

所有接口和文件格式均为首版冻结基线，后续修改需登记变更。
