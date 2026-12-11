# 特性规格

## 概述

| 字段 | 内容 |
|---|---|
| 特性名称 | DragEvent GetSummary 文件后缀名获取 NDK C API |
| 特性编号 | Func-03-04-02-Feat-07 |
| 优先级 | P1 |
| 目标版本 | OpenHarmony-7.1-Release（API 26.0.1） |
| 状态 | Draft |
| 复杂度 | 标准 |

## 本次变更范围（Delta）

| 类型 | 内容 | 说明 |
|---|---|---|
| ADDED | NDK C API `OH_ArkUI_DragEvent_GetSummary()` | 获取拖拽事件的统一数据摘要；`OH_UDMF_Summary` 类型由 UDMF 定义（含文件后缀 `filenameExtensions`）；`@since 26.0.1` |
| ADDED | UDMF `Summary` 类型新增 `filenameExtensions` 字段 | 由 UDMF 侧定义并解析，ArkUI 透传至 NDK |
| MODIFIED | 内部 `DragSummaryInfo` 新增 `filenameExtensions` 字段并整体传递 | `InteractionInterface::GetDragSummary` 签名收敛为结构体（仓内接口） |

## 输入文档

- `specs/03-engine-framework/04-event-framework/02-drag-framework/design.md`
- design-docs 归档：`codespec/changes/arkui_ace_engine/20260911000912/`（[MR#335](https://gitcode.com/OpenHarmonyAI/design-docs/merge_requests/335)）
- `<OH_ROOT>/interface_sdk_c/arkui/ace_engine/native/drag_and_drop.h`
- UDMF 仓 `unified_types.h`（Summary 结构与 `filenameExtensions` 字段）

## 用户故事

### US-1: 通过 NDK GetSummary 获取拖拽文件后缀名

**作为** 应用开发者，
**我想要** 在 NDK 拖拽事件中通过 `GetSummary` 获取拖拽文件的后缀名，
**以便** 判断是否接受该拖拽文件，无需额外解析 UDMF 数据。

**验收标准（AC, Acceptance Criteria）：**

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | Given 拖拽数据中包含文件，WHEN 应用通过 NDK 调用 `OH_ArkUI_DragEvent_GetSummary`，THEN 返回的摘要对象包含对应文件后缀名信息（filenameExtensions） | 正常 |
| AC-1.2 | Given 拖拽数据中不包含文件（如纯文本拖拽），WHEN 应用通过 NDK 调用 `OH_ArkUI_DragEvent_GetSummary`，THEN 摘要对象的 `filenameExtensions` 字段为空，返回 `ARKUI_ERROR_CODE_NO_ERROR`（不崩溃） | 边界 |
| AC-1.3 | Given 应用在拖拽事件回调上下文中调用 `OH_ArkUI_DragEvent_GetSummary`，WHEN 传入的 event 或 summary 指针为空，THEN 返回 `ARKUI_ERROR_CODE_PARAM_INVALID`，不崩溃 | 异常 |
| AC-1.4 | Given 拖拽会话处于 onDragEnter / onDragMove / onDragLeave / onDrop 任一事件回调，WHEN 应用通过 `OH_ArkUI_DragEvent_GetSummary` 获取文件后缀，THEN 获取的文件后缀与拖拽数据构造一致（含文件→后缀正确；无文件→为空），与 UDMF 解析结果一致 | 正常 |
| AC-1.5 | Given 同一拖拽会话依次经历各事件阶段，WHEN 应用在 onDragEnter / onDragMove / onDragLeave / onDrop 各事件回调中分别调用 `OH_ArkUI_DragEvent_GetSummary`，THEN 各事件阶段读取结果一致（会话级数据不变） | 正常 |
| AC-1.6 | Given 非框架拖拽事件回调上下文构造的事件对象（事件未携带摘要数据），WHEN 应用通过 NDK 调用 `OH_ArkUI_DragEvent_GetSummary`，THEN 返回 `ARKUI_ERROR_CODE_INTERNAL_ERROR`，不崩溃 | 异常 |

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|-----------|----------|------|
| AC-1.1 | R-1 | TASK-1, TASK-2 | C API unittest | `test/unittest/interfaces/drag_and_drop_test.cpp` |
| AC-1.2 | R-2 | TASK-1, TASK-2 | C API unittest | `test/unittest/interfaces/drag_and_drop_test.cpp` |
| AC-1.3 | R-3 | TASK-2 | C API unittest | `test/unittest/interfaces/drag_and_drop_test.cpp` |
| AC-1.4 | R-1, R-4 | TASK-1 | C API unittest + 组件级拖拽场景 | XTS 用例（onDragEnter/onDragMove/onDragLeave/onDrop 回调读取断言） |
| AC-1.5 | R-4 | TASK-1 | C API unittest + 组件级拖拽场景 | XTS 用例（各事件阶段读取结果一致性断言） |
| AC-1.6 | R-3 | TASK-2 | C API unittest | `test/unittest/interfaces/drag_and_drop_test.cpp` |

## 规则定义

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | 拖拽数据已发布，UDMF Summary 包含 `filenameExtensions` 字段 | `OH_ArkUI_DragEvent_GetSummary` 返回的摘要对象中包含该字段 | 后缀信息由 UDMF 解析（如 `.txt`），ArkUI 仅透传；内容与 UDMF Summary 一致 | AC-1.1, AC-1.4 |
| R-2 | 边界 | 拖拽数据中无文件类型（如纯文本拖拽） | 摘要对象的 `filenameExtensions` 字段为空，调用返回成功 | 不崩溃，不抛异常 | AC-1.2 |
| R-3 | 异常 | 调用时 event 指针为空 / 已失效，或 summary 指针为空；或事件对象未携带摘要数据（非框架拖拽事件回调上下文构造的事件） | 指针为空返回 `ARKUI_ERROR_CODE_PARAM_INVALID`；事件未携带摘要数据返回 `ARKUI_ERROR_CODE_INTERNAL_ERROR`；UDMF 转换失败时 `E_INVALID_PARAMETERS` 映射 `ARKUI_ERROR_CODE_PARAM_INVALID`、其余映射 `ARKUI_ERROR_CODE_INTERNAL_ERROR` | 调用方应检查指针有效性；summary 对象由调用方创建与销毁 | AC-1.3, AC-1.6 |
| R-4 | 行为 | 后缀信息传递链 | 文件后缀信息经由 UDMF → MSDP → 拖拽管理器 → 拖拽事件 → NDK 完整传递，与摘要主数据同路径；同一拖拽会话内各事件阶段读取结果一致 | 若传递链中任一环节缺失后缀数据，结果为空但不中断拖拽 | AC-1.4, AC-1.5 |

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1, AC-1.1 | NDK 接口测试 | 有文件后缀时正确返回 |
| VM-2 | R-2, AC-1.2 | NDK 接口测试 | 无文件后缀时返回空字段 |
| VM-3 | R-3, AC-1.3 | NDK 接口测试 | 空指针返回参数错误码 |
| VM-4 | R-4, AC-1.4, AC-1.5 | 分层接口测试 + 日志 | 端到端后缀传递一致性 |
| VM-5 | R-3, AC-1.6 | NDK 接口测试 | 事件未携带摘要数据时返回内部错误码 |

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `OH_ArkUI_DragEvent_GetSummary` | Public（`@since 26.0.1`） | `ArkUI_DragEvent* event` [in]、`OH_UDMF_Summary* summary` [out] | `int32_t` | `ARKUI_ERROR_CODE_NO_ERROR` / `ARKUI_ERROR_CODE_PARAM_INVALID` / `ARKUI_ERROR_CODE_INTERNAL_ERROR` | 获取拖拽事件的统一数据摘要（含数据类型统计与文件后缀信息）；summary 类型由 UDMF 仓统一声明，调用方创建与销毁 | AC-1.1, AC-1.2, AC-1.3, AC-1.4, AC-1.5, AC-1.6 |

### 变更/废弃 API

无。仅新增 API；ArkTS `getSummary` 返回值随 UDMF 类型扩展自然携带新字段，无 ArkUI 侧接口签名变化。

## 接口规格

### 接口定义

| 属性 | 值 |
|------|-----|
| 函数签名 | `int32_t OH_ArkUI_DragEvent_GetSummary(ArkUI_DragEvent* event, OH_UDMF_Summary* summary)` |
| 返回值 | `int32_t` — 成功返回 `ARKUI_ERROR_CODE_NO_ERROR`，失败返回错误码 |
| 开放范围 | Public，`@since 26.0.1` |
| 错误码 | `ARKUI_ERROR_CODE_PARAM_INVALID`（参数错误）；`ARKUI_ERROR_CODE_INTERNAL_ERROR`（内部错误，含事件未携带摘要数据） |
| 关联 AC | AC-1.1, AC-1.2, AC-1.3, AC-1.4, AC-1.5, AC-1.6 |

**参数约束**

| 参数 | 类型 | 必填 | 约束条件 |
|------|------|------|---------|
| event | `ArkUI_DragEvent*` | 是 | 必须为有效拖拽事件指针；空指针返回 `ARKUI_ERROR_CODE_PARAM_INVALID` |
| summary | `OH_UDMF_Summary*` | 是 | 调用方先通过 UDMF 接口创建、用后销毁；空指针返回 `ARKUI_ERROR_CODE_PARAM_INVALID`；失败时内容不保证有效 |

**数据解析职责边界**

- 文件后缀信息由 UDMF 解析拖拽数据后生成，写入 `Summary.filenameExtensions`
- ArkUI 从内部 `DragSummaryInfo` 读取后缀信息，经 UDMF NDK 转换填充到 `OH_UDMF_Summary`
- 调用方通过 UDMF 提供的访问方法读取后缀详情；ArkUI 不提供后缀独立接口、不解析后缀数据

## 兼容性声明

- **已有 API 行为变更:** 否。仅新增 API。ArkTS `getSummary` 与 ANI 侧返回值随 UDMF 类型扩展自然携带新字段。
- **配置/数据存储格式变更:** 否。数据由 UDMF 持有，字段扩展在 UDMF Summary 类型内。
- **最低支持版本:** OpenHarmony-7.1-Release；新增 API 标注 `@since 26.0.1`。

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| UDMF 边界 | ArkUI 传输 key/摘要/文件后缀，UDMF 持有实际数据 | AC-1.1, AC-1.4 |
| 传递链 | 后缀信息随摘要主数据同路径传递（UDMF → MSDP → 拖拽管理器 → 拖拽事件 → NDK），不新增独立数据通道 | AC-1.4, AC-1.5 |
| 空时安全 | 无后缀数据时返回空字段；无效指针返回错误码，不得崩溃 | AC-1.2, AC-1.3 |
| 数据不解析 | ArkUI 不解析文件后缀数据，仅透传 UDMF 已解析的结果 | AC-1.1 |
| 回调上下文边界 | GetSummary 有效上下文为目标侧 onDragEnter / onDragMove / onDragLeave / onDrop 回调（事件经框架 SetSummaryInfo 携带会话摘要数据）；onDragEnd 为起拖组件回调，其事件对象由框架新建、不携带会话摘要（调用返回 `ARKUI_ERROR_CODE_NO_ERROR` 但摘要恒为空），明确排除在本特性验收范围外 | AC-1.4, AC-1.5 |

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 |
|------|-----------|----------|
| 可靠性 | 无后缀/无效指针不崩溃 | 接口测试 |
| 性能 | 后缀信息随摘要同包传递，不增加拖拽主流程额外跨进程调用或延迟 | 实现方案审查 + 链路日志 |
| 可测试性 | 新增 C API 具备正常/边界/异常场景的自动化测试覆盖 | 接口测试 |

## 多设备适配声明

无差异。文件后缀信息属于 UDMF 解析结果，不依赖设备类型。

## 全局特性影响

| 特性 | 适用？ | 结论 |
|------|--------|------|
| 无障碍 | 否 | 文件后缀获取不涉及无障碍交互 |
| 大字体 / 深色模式 | 否 | 不涉及 UI 渲染 |
| 多窗口/分屏 / 多用户 | 否 | 摘要数据不依赖窗口属性与用户身份 |
| 版本升级 | 否 | 新增 API，无存量迁移 |
| 生态兼容 | 是 | 新增 NDK Public API，已同步接口声明与中英文文档 |

## 行为场景（Gherkin）

```gherkin
Feature: 拖拽事件获取统一数据摘要（含文件后缀）
  Scenario: 拖拽数据包含文件
    Given 拖拽数据中包含文件且 UDMF 摘要含 filenameExtensions
    When 应用在拖拽事件回调中调用 OH_ArkUI_DragEvent_GetSummary
    Then 返回 ARKUI_ERROR_CODE_NO_ERROR
    And 摘要对象包含对应文件后缀名

  Scenario: 拖拽数据不含文件
    Given 拖拽数据为纯文本（无文件后缀）
    When 应用调用 OH_ArkUI_DragEvent_GetSummary
    Then 返回 ARKUI_ERROR_CODE_NO_ERROR
    And filenameExtensions 为空

  Scenario: 无效参数
    Given event 或 summary 指针为空
    When 应用调用 OH_ArkUI_DragEvent_GetSummary
    Then 返回 ARKUI_ERROR_CODE_PARAM_INVALID
    And 进程不崩溃

  Scenario: 事件未携带摘要数据
    Given 非框架拖拽事件回调上下文构造的事件对象
    When 应用调用 OH_ArkUI_DragEvent_GetSummary
    Then 返回 ARKUI_ERROR_CODE_INTERNAL_ERROR
    And 进程不崩溃
```

## Spec 自审清单

- [x] 无 TBD、TODO 或占位符。
- [x] 所有 AC 使用 Given/WHEN/THEN。
- [x] 正常、边界、异常与传递链一致性均有规则与验证。

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "DragEvent GetSummary, DragSummaryInfo, NDK drag_and_drop.h, GetUdmfData"
  - repo: "OpenHarmony/distributeddatamgr_udmf"
    query: "Summary struct, OH_UDMF_Summary, filenameExtensions, NdkDataConversion"
```
