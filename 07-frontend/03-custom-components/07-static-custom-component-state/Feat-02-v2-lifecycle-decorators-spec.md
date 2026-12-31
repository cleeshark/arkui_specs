# 特性规格

> Func-07-03-07-Feat-02 静态 V2 生命周期装饰器：固化静态前端 V2 组件生命周期方法装饰器的行为契约——8 个装饰器（`@ComponentInit`/`@ComponentAppear`/`@ComponentBuilt`/`@ComponentReuse`/`@ComponentRecycle`/`@ComponentDisappear` `@since 24 static`；`@ComponentActive`/`@ComponentInactive` `@since 26.0.0 static`）声明与执行时序、`UIUtils.getLifecycle()` 查询（`CustomComponentLifecycle` 接口：getCurrentState 状态机）、`CustomComponentContext.registerActiveAndInactiveCallback`（active/inactive 回调注册）。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | 静态 V2 生命周期装饰器 |
| 特性编号 | Func-07-03-07-Feat-02 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P1 |
| 目标版本 | 六装饰器 `@since 24 static`；Active/Inactive `@since 26.0.0 static`；registerActiveAndInactiveCallback `@since 26.1.0 unpublished` |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 标准 |

V2 生命周期装饰器以方法装饰形态声明组件生命周期回调（对照 V1 的类方法覆写形态）：`@ComponentInit`（初始化）、`@ComponentAppear`（上屏）、`@ComponentBuilt`（构建完成）、`@ComponentReuse`/`@ComponentRecycle`（复用/回收）、`@ComponentDisappear`（下屏）、`@ComponentActive`/`@ComponentInactive`（激活/冻结）。`UIUtils.getLifecycle(component)` 返回 `CustomComponentLifecycle`（getCurrentState 查询状态机）。SDK 声明 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:550-628`（八装饰器）与 `interface/sdk-js/api/arkui/component/customComponent.static.d.ets:703-713`（CustomComponentLifecycle）。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态 V2 生命周期装饰器行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | 八生命周期装饰器公共声明 | 六个 @since 24 static + Active/Inactive @since 26.0.0 static，见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:550-628` |
| ADDED | UIUtils.getLifecycle 查询契约 | CustomComponentLifecycle.getCurrentState 状态机，见 `interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:173`、`interface/sdk-js/api/arkui/component/customComponent.static.d.ets:703-713` |
| ADDED | active/inactive 回调注册 | CustomComponentContext.registerActiveAndInactiveCallback，见 `interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:633` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:550-628` | 八装饰器声明（方法装饰器形态） |
| 2 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:160-184` | UIUtils.getLifecycle/getCustomComponentContext |
| 3 | SDK 声明 | `interface/sdk-js/api/arkui/component/customComponent.static.d.ets:660-730` | CustomComponentLifecycle/CustomComponentLifecycleState 契约 |
| 4 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:601-660` | CustomComponentContext（getReusePool/registerActiveAndInactiveCallback） |
| 5 | 知识库 | `docs/kb/frontend/state_management/static-custom-component.md` | V2 生命周期装饰器路由 |

---

## 用户故事

### US-1: 生命周期声明与查询

**作为** 应用开发者
**我想要** V2 生命周期装饰器的声明形态与状态查询行为确定
**以便** 组件生命周期逻辑以方法装饰形态组织且可观测

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN 源码以 `@ComponentInit`/`@ComponentAppear`/`@ComponentBuilt`/`@ComponentReuse`/`@ComponentRecycle`/`@ComponentDisappear` 装饰方法（`@since 24 static`） THEN 编译期将该方法绑定到组件对应生命周期阶段（方法装饰器契约——运行时由编译产物驱动调用）（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:550-608`） | 正常 |
| AC-1.2 | WHEN 源码以 `@ComponentActive`/`@ComponentInactive` 装饰方法（`@since 26.0.0 static`） THEN 方法绑定组件激活/冻结阶段（active/inactive 回调通道）（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:610-628`） | 正常 |
| AC-1.3 | WHEN `UIUtils.getLifecycle(customComponent)` 调用（@since 24 static） THEN 返回 `CustomComponentLifecycle`（组件须为 IVariableOwner 实例）；`getCurrentState()` 返回 `CustomComponentLifecycleState`（生命周期状态机查询）（`interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:173`、`interface/sdk-js/api/arkui/component/customComponent.static.d.ets:703-713`） | 正常 |
| AC-1.4 | WHEN `UIUtils.getCustomComponentContext(component).registerActiveAndInactiveCallback(active?, inactive?)` 调用（`@since 26.1.0 unpublished`） THEN 注册 active/inactive 回调（激活/冻结变更通知——与 @ComponentActive/@ComponentInactive 装饰器同通道）（`interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:633`） | 边界 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | SDK 走查 | 见验证映射 VM-1 |
| AC-1.2 | R-1 | 已有实现补录 | SDK 走查 | 见验证映射 VM-1 |
| AC-1.3 | R-2 | 已有实现补录 | SDK 走查 + 设备走查 | 见验证映射 VM-2 |
| AC-1.4 | R-3 | 已有实现补录 | SDK 走查 | 见验证映射 VM-1 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | 生命周期装饰器使用 | 方法装饰器契约（编译期绑定生命周期阶段；运行时由编译产物驱动调用）（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:550-628`） | 六装饰器 @since 24 static；Active/Inactive @since 26.0.0 static；与 V1 类方法覆写形态（aboutToAppear 等）并存 | AC-1.1、AC-1.2 |
| R-2 | 行为 | getLifecycle 查询 | UIUtils.getLifecycle(component) 返回 CustomComponentLifecycle（getCurrentState 状态机查询）（`interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:173`、`interface/sdk-js/api/arkui/component/customComponent.static.d.ets:703-713`） | @since 24 static；组件须 IVariableOwner | AC-1.3 |
| R-3 | 边界 | active/inactive 回调注册 | CustomComponentContext.registerActiveAndInactiveCallback(active?, inactive?)（`interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:633`） | @since 26.1.0 unpublished（版本敏感） | AC-1.4 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-3 / AC-1.1、AC-1.2、AC-1.4 | SDK 走查 | 八装饰器声明（`decorator.static.d.ets:550-628`）与回调注册（`utils.static.d.ets:633`） |
| VM-2 | R-2 / AC-1.3 | SDK 走查 + 设备走查 | getLifecycle 契约（`utils.static.d.ets:173` + `customComponent.static.d.ets:703-713`）；状态机设备佐证 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `@interface ComponentInit/ComponentAppear/ComponentBuilt/ComponentReuse/ComponentRecycle/ComponentDisappear` | Public（ArkTS 方法装饰器契约，@kit ArkUI） | 无参数 | 编译期方法绑定 | N/A | V2 生命周期方法装饰（@since 24 static，`decorator.static.d.ets:550-608`） | AC-1.1 |
| `@interface ComponentActive/ComponentInactive` | Public（ArkTS 方法装饰器契约） | 无参数 | 编译期方法绑定 | N/A | 激活/冻结装饰（@since 26.0.0 static，`:610-628`） | AC-1.2 |
| `UIUtils.getLifecycle` | Public（ArkTS 静态方法契约） | customComponent: T extends IVariableOwner | CustomComponentLifecycle | N/A | 生命周期查询（@since 24 static，`utils.static.d.ets:173`） | AC-1.3 |
| `interface CustomComponentLifecycle`（getCurrentState） | Public（ArkTS 接口契约） | — | CustomComponentLifecycleState | N/A | 状态机查询（`customComponent.static.d.ets:703-713`） | AC-1.3 |
| `CustomComponentContext.registerActiveAndInactiveCallback` | Public（@since 26.1.0 unpublished） | active?/inactive? 回调 | void | N/A | 激活/冻结回调注册（`utils.static.d.ets:633`） | AC-1.4 |

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 装饰器] ComponentInit（八装饰器代表）**

| 属性 | 值 |
|------|-----|
| 函数签名 | `@Retention({policy: "SOURCE"}) export declare @interface ComponentInit {}`（其余七装饰器同构） |
| 返回值 | 编译期方法绑定（生命周期阶段驱动调用） |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:550-628`） |
| 错误码 | N/A |
| 关联 AC | AC-1.1、AC-1.2 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| 装饰目标 | 组件方法 | 是 | 无 | 每阶段一个方法绑定 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 对应生命周期阶段到达 | 装饰方法被调用 | AC-1.1 |
| 2 | 组件激活/冻结 | Active/Inactive 方法调用 | AC-1.2 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** 六装饰器与 getLifecycle `@since 24 static`（`decorator.static.d.ets:555-605`、`utils.static.d.ets:160-173`）；Active/Inactive `@since 26.0.0 static`（`:615-627`）；registerActiveAndInactiveCallback `@since 26.1.0 unpublished`（`utils.static.d.ets:633`）。
- **API 版本号策略:** 按静态范式标注；unpublished API 版本敏感。
- **与 V1 生命周期形态的关系:** V1 为类方法覆写（aboutToAppear/aboutToDisappear/aboutToReuse/aboutToRecycle 等——customComponent.ets:301-429）；V2 为方法装饰器——两形态并存于静态前端（同组件可按范式选用）。
- **与动态前端（07-03-02）的语义对齐:** 生命周期阶段语义一致（Appear/Disappear/Reuse/Recycle/Active/Inactive 全集）；形态差异——动态侧 V2 为方法覆写约定。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 方法装饰形态 | 编译期绑定（运行时产物驱动） | AC-1.1 |
| 双形态并存 | V1 覆写/V2 装饰器两套并存 | AC-1.1 |
| 状态机可查 | getLifecycle/getCurrentState | AC-1.3 |
| 版本分级 | 24/26.0.0/26.1.0 unpublished 三档 | AC-1.2、AC-1.4 |
| 冻结边界 | Active/Inactive 完整冻结契约归 07-03-04 | AC-1.2 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 装饰器为编译期绑定（运行时零判定开销） | SDK 走查 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:550-628` |
| 可观测性 | getLifecycle 状态机查询支撑调试 | 设备走查 | `customComponent.static.d.ets:703-713` |
| 可测试性 | 生命周期触发用例归组件域测试承接 | 设备走查 | — |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 生命周期语义与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 生命周期不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 生命周期不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | 生命周期与字体缩放无关 | N/A |
| 深色模式 | 否 | 生命周期与深浅色模式无关 | N/A |
| 多窗口/分屏 | 是 | Active/Inactive 与窗口可见性联动（完整契约归 07-03-04） | AC-1.2 |
| 多用户 | 否 | 进程内结构 | N/A |
| 版本升级 | 是 | 24/26.0.0/26.1.0 三档版本演进 | AC-1.2、AC-1.4 |
| 生态兼容 | 是 | 与动态前端 V2 生命周期语义对齐 | 全局 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（V2 生命周期装饰器归本特性；V1 覆写形态归 07-03-02 与 Feat-01 触发链；冻结完整契约归 07-03-04）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala ComponentInit ComponentAppear ComponentBuilt ComponentReuse ComponentRecycle ComponentDisappear static lifecycle decorators"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "UIUtils getLifecycle CustomComponentLifecycle getCurrentState registerActiveAndInactiveCallback"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:550-628`：八装饰器声明。
- `interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:160-184`：getLifecycle 契约。
- `interface/sdk-js/api/arkui/component/customComponent.static.d.ets:703-713`：CustomComponentLifecycle。
- `docs/kb/frontend/state_management/static-custom-component.md`：装饰器路由。
