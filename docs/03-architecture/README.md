# 系统总体架构

本目录保存系统总体架构、模块边界、部署方案和大模型 API 验证方案。

## 文档

- [简易网页版总体架构](./OVERALL_ARCHITECTURE.md)
- [大模型 API 验证方案](./LLM_API_VALIDATION_PLAN.md)
- [第 4 步标注、验证与技术路线](../05-annotation/STEP4_ANNOTATION_VALIDATION_TECH_ROUTE.md)

## 当前 MVP 架构要点

- 本地单机部署：Flask + HTML/CSS/JavaScript；
- 后台任务：单进程 Worker + SQLite 持久化任务状态；
- 模型：随机森林基线；
- 工具链：样本/特征加载 → 分类 → 面积计算 → 报告；
- 大模型：DeepSeek `deepseek-flash` 可选，Mock 离线兜底；
- 知识图谱：首版不启用，接口预留；
- 接口与格式见 [API 规范](../04-interfaces/API_SPEC.md) 和 [数据格式与命名规范](../04-interfaces/DATA_FORMATS_AND_NAMING.md)。
