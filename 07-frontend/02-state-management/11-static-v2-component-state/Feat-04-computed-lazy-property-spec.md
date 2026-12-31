# 特性规格

> Func-07-02-11-Feat-04 @Computed 惰性计算属性：固化静态前端 V2 计算属性的完整行为契约——`ComputedDecoratedVariable`（ID 段 MIN_COMPUTED_ID 0x10000000 原子分配、tracked-ref 反向绑定注册）、惰性求值缓存（首次 get 触发 runFunctionAndObserve）、相位切换依赖收集（RenderingComputed + renderingComponentRef，lambda 异常恢复相位后上抛）、fireChange 重算失效（cachedValue !== 新值才通知 meta）、clearReverseBindings 反向绑定清理、读取依赖相位下限（≥ RenderingComponentV2）、冻结延迟集与复用重置（clearDelayedComputedWhenReuse + fireChange）、setOwner 冻结感知。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | @Computed 惰性计算属性 |
| 特性编号 | Func-07-02-11-Feat-04 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P1 |
| 目标版本 | 静态范式 API 23 起（`@since 23 static`） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 标准 |

@Computed 装饰 getter 方法产出惰性求值缓存值：首次读取执行计算 lambda（RenderingComputed 相位下收集依赖——依赖变更经 fireChange 触发重算与缓存失效通知）；依赖项的 `MutableStateMeta.fireChange` 在 Computed 求值期间写状态直接抛运行时异常（07-02-12 R-13 同源共享实现）。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:26-123`；SDK 声明 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:398-407`（@Computed）、`:1586-1614`（IComputedDecoratedVariable：get/setOwner/resetOnReuse）。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态 @Computed 行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | @Computed 公共声明与 IComputedDecoratedVariable 契约 | get/setOwner/resetOnReuse，见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:398-407`、`:1586-1614` |
| ADDED | 惰性求值与缓存失效 | runFunctionAndObserve + fireChange 重算矩阵，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:49-78`、`:94-111` |
| ADDED | 反向绑定清理与冻结/复用 | clearReverseBindings + isFreeze + resetOnReuse，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:60-69`、`:85-88` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:398-407` | @Computed 装饰器声明（装饰 getter 方法，@since 23 static） |
| 2 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1586-1614` | IComputedDecoratedVariable（get/setOwner/resetOnReuse）与 ComputedCallback 类型 |
| 3 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1432-1442` | makeComputed 工厂契约 |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts` | 全量实现 |
| 5 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:308-326` | updateDirtyComputedProps（冻结分支与 fireChange 冲刷） |
| 6 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginComputed.ts`、`uipluginComputedParams.ts` | 计算属性回归 |

---

## 用户故事

### US-1: 惰性求值与缓存

**作为** 应用开发者
**我想要** @Computed 的求值时机与缓存失效行为确定
**以便** 计算成本可控且值始终新鲜

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN makeComputed(computedCallback, computeName) 创建 THEN `ComputedDecoratedVariable` 构造（原子 id ≥ 0x10000000、weakThis/reverseBindings 注册 tracked registry、meta_ 'Computed'、initialized=false、**不执行** lambda）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:40-47`） | 正常 |
| AC-1.2 | WHEN 首次 get() 且 cachedValue 未初始化 THEN `runFunctionAndObserve()` 执行：保存相位 → 切换 renderingComponent = RenderingComputed + renderingComponentRef = this → 执行 lambda（期间依赖 meta 的 addRef 经 bindingRefs_ 将本 Computed 记入反向绑定）→ finally 恢复相位；缓存结果后按 shouldAddRef（≥ RenderingComponentV2）执行 meta_.addRef()（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:70-78`、`:94-111`） | 正常 |
| AC-1.3 | WHEN 再次 get() 且缓存有效 THEN 直接返回 cachedValue（不重算），仅执行依赖记录（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:70-77`） | 正常 |
| AC-1.4 | WHEN 依赖项变更触发本 Computed 的 fireChange（经 updateDirtyComputedProps 冲刷） THEN 重算 `runFunctionAndObserve`；**仅** `cachedValue !== 新值` 时更新缓存并 `meta_.fireChange()`（通知读取方）——值未变不通知（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:53-59`、`base/observeSingleton.ts:308-326`） | 正常 |
| AC-1.5 | WHEN lambda 执行抛出异常 THEN StateMgmtConsole.log 记录后**上抛**（finally 保证相位恢复）；求值期写状态（fireChange 相位 = RenderingComputed）由 MutableStateMeta 抛 'Attempt to modify state variables from @Computed function'（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:100-110`、`base/mutableStateMeta.ts:157-159`） | 异常 |

### US-2: 生命周期与冻结/复用

**作为** 应用开发者
**我想要** @Computed 的绑定清理、冻结延迟与复用重置行为确定
**以便** 依赖图无泄漏且复用实例正确重算

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN 重算前（updateDirtyComputedProps 冲刷路径） THEN 先 `clearReverseBindings()`：遍历 reverseBindings 弱引用，存活项调 `clearBindingRefs(weakThis)`（各依赖 meta 的 bindingRefs_ 移除本 Computed），死引用就地删除（重算的 runFunctionAndObserve 重新收集）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:60-69`、`base/observeSingleton.ts:319-325`） | 正常 |
| AC-2.2 | WHEN 冲刷时 owningComponent 存在且 `__isViewActive__` false（isFreeze） THEN 转入延迟集（computedPropRefsDelayed_）；组件解冻 unFreezeDelayedComputedProps 补冲刷（clear + fireChange）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:49-51`、`base/observeSingleton.ts:319-321`、`:349-354`） | 边界 |
| AC-2.3 | WHEN 复用组件重置（resetOnReuse） THEN `clearDelayedComputedWhenReuse()` 清残留延迟集 + `fireChange()`（重算 + 按值差通知）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:85-88`、`base/observeSingleton.ts:356-358`） | 恢复 |
| AC-2.4 | WHEN setOwner(owningView) 调用 THEN 记录 owningComponent_ 并 `registerToOwningView()`（`__registerStateVariables__Internal` 宿主登记——冻结感知与宿主注册的入口）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:80-83`、`:113-115`） | 正常 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 单元测试（Computed 系列） | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 单元测试（依赖收集） | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 单元测试（缓存命中） | 见验证映射 VM-1 |
| AC-1.4 | R-4 | 已有实现补录 | 单元测试（失效矩阵） | 见验证映射 VM-1 |
| AC-1.5 | R-5 | 已有实现补录 | 单元测试（异常路径） | 见验证映射 VM-2 |
| AC-2.1 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-2.2 | R-7 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-2.3 | R-8 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-2.4 | R-9 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | makeComputed 创建 | 原子 id（MIN_COMPUTED_ID 0x10000000 起）+ tracked registry 注册 + meta 'Computed'；**不预执行** lambda（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:27-47`） | 惰性语义（首次读取才求值） | AC-1.1 |
| R-2 | 行为 | 首次 get / 重算 | runFunctionAndObserve：相位保存→RenderingComputed + renderingComponentRef=this→lambda→finally 恢复（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:94-111`） | 依赖经 bindingRefs_ 反向绑定（MutableStateMeta.addRef ≥ RenderingMonitor 分支） | AC-1.2 |
| R-3 | 行为 | 缓存命中 get | 直接返回 cachedValue + 依赖记录（≥ RenderingComponentV2）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:70-77`） | V1 相位不记录（相位下限） | AC-1.3 |
| R-4 | 行为 | fireChange 重算 | runFunctionAndObserve 重算；cachedValue !== 新值才更新缓存 + meta_.fireChange()（值差通知）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:53-59`） | 冲刷方 updateDirtyComputedProps（observeSingleton.ts:308-326）先 clear 后 fire | AC-1.4 |
| R-5 | 异常 | lambda 异常 / 求值期写状态 | lambda 异常 log 后上抛（finally 恢复相位）；写状态由共享 MutableStateMeta 抛 'Attempt to modify state variables from @Computed function'（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:100-110`、`base/mutableStateMeta.ts:157-159`） | 写状态异常与 07-02-12 R-13 同源共享 | AC-1.5 |
| R-6 | 行为 | clearReverseBindings | 存活依赖 clearBindingRefs(weakThis)；死引用删除（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:60-69`） | 重算前清理 + 重新收集（依赖图重建） | AC-2.1 |
| R-7 | 边界 | isFreeze 冲刷 | 冻结转延迟集（computedPropRefsDelayed_）；解冻 unFreezeDelayedComputedProps 补（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:49-51`、`base/observeSingleton.ts:349-354`） | 冻结完整契约归 07-03-04 | AC-2.2 |
| R-8 | 恢复 | resetOnReuse | clearDelayedComputedWhenReuse + fireChange（重算 + 值差通知）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:85-88`） | 复用后值必新鲜 | AC-2.3 |
| R-9 | 行为 | setOwner | owningComponent_ 记录 + 宿主登记（冻结感知入口）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:80-83`） | 构造无 owner（makeComputed 无宿主参数）——setOwner 后补 | AC-2.4 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-3、R-4 / AC-1.1、AC-1.2、AC-1.3、AC-1.4 | 单元测试（Panda SDK） | `tests/uipluginComputed.ts`（惰性求值/缓存/失效）、`tests/uipluginComputedParams.ts`（参数化计算）、`tests/uipluginMonitorAsyncSyncComputed.ts`（Computed 与 Monitor 交互），经 `tests/Makefile:143-163` 运行 |
| VM-2 | R-5 / AC-1.5 | 单元测试（异常路径） | 求值期写状态异常（共享实现 `base/mutableStateMeta.ts:157-159`）；现无专用 ut，测试补录任务承接 |
| VM-3 | R-6、R-7、R-8、R-9 / AC-2.1、AC-2.2、AC-2.3、AC-2.4 | 代码走查 | `decoratorComputed.ts:49-115` 全量（清理/冻结/复用/宿主）与 `observeSingleton.ts:308-377` 冲刷链路 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `@interface Computed {}` | Public（ArkTS getter 装饰器契约，@kit ArkUI） | 无参数（装饰 getter 方法） | 编译期降级为 makeComputed | N/A | 惰性计算属性（@since 23 static，`decorator.static.d.ets:398-407`） | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5、AC-2.1、AC-2.2、AC-2.3、AC-2.4 |
| `IComputedDecoratedVariable`（get/setOwner/resetOnReuse） | Public（ArkTS 接口契约） | setOwner(owner) | T/void | N/A | 计算属性契约（@since 23 static，`:1586-1614`） | AC-2.4、AC-2.3 |
| `IStateMgmtFactory.makeComputed` | Public（ArkTS 工厂契约） | computedCallback/computeName | `IComputedDecoratedVariable<T>` | N/A | 创建计算属性（@since 23 static，`:1432-1442`） | AC-1.1 |
| `type ComputedCallback<T>` | Public（ArkTS 类型契约） | `() => T` | T | N/A | 计算回调类型（@since 23 static，`:1586-1594`） | AC-1.2 |

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 装饰器] Computed**

| 属性 | 值 |
|------|-----|
| 函数签名 | `@Retention({policy: "SOURCE"}) export declare @interface Computed {}` |
| 返回值 | 编译期降级为 `STATE_MGMT_FACTORY.makeComputed(computedCallback, computeName)` 工厂调用 |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:398-407`） |
| 错误码 | N/A（lambda 异常上抛；求值期写状态抛运行时异常） |
| 关联 AC | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5、AC-2.1、AC-2.2、AC-2.3、AC-2.4 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| 装饰目标 | getter 方法 | 是 | 无 | 求值期间禁止写状态（运行时异常） |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 首次读取 | 相位切换求值 + 缓存 | AC-1.2 |
| 2 | 缓存命中读取 | 直接返回 + 依赖记录 | AC-1.3 |
| 3 | 依赖变更 | 重算 + 值差通知 | AC-1.4 |
| 4 | 求值期写状态 | 运行时异常 | AC-1.5 |
| 5 | 复用 | 清延迟集 + 重算 | AC-2.3 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** @Computed/makeComputed/IComputedDecoratedVariable `@since 23 static`（`decorator.static.d.ets:403`、`:1437`、`:1592`）。动态范式 @Computed API 12 起（07-02-04 基线对照）。
- **API 版本号策略:** 按静态范式标注。
- **与动态前端（07-02-04）的语义对齐:** 惰性缓存/值差通知/求值期写状态禁止语义一致；实现差异——静态侧为 ComputedDecoratedVariable tracked-ref（ID 段 + bindingRefs 反向绑定 + ObserveSingleton 冲刷），动态侧为 ComputedV2（ObserveV2 依赖图）。
- **与 @Monitor 的关系:** 同为 tracked-ref（ID 段相邻：Computed 0x10000000 < Monitor 0x20000000）；@Computed 值语义（缓存可读），@Monitor 回调语义（dirty 触发）——addDirtyRef 段级联区分。
- **求值期写状态异常为共享实现:** MutableStateMeta.fireChange 的 RenderingComputed 相位检查（`base/mutableStateMeta.ts:157-159`）——本域与 07-02-12 同源引用。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 惰性求值 | 创建不执行；首次读取触发 | AC-1.1、AC-1.2 |
| 值差通知 | cachedValue !== 新值才 fireChange | AC-1.4 |
| 相位下限 | 读取依赖记录 ≥ RenderingComponentV2 | AC-1.3 |
| 求值只读 | RenderingComputed 相位写状态抛异常（共享检查） | AC-1.5 |
| 依赖图重建 | 重算前 clear + 重收集 | AC-2.1 |
| 冻结/复用 | 延迟集 + 清延迟 + 重算 | AC-2.2、AC-2.3 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 缓存命中零重算；原子 ID 分配；值差通知避免无效刷新 | 代码走查 + 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:53-77` |
| 内存 | weakThis/reverseBindings 弱引用；死引用清理 | 代码走查 | `decoratorComputed.ts:60-69` |
| 可靠性 | finally 保证相位恢复（异常不泄漏相位状态） | 代码走查 | `decoratorComputed.ts:106-109` |
| 可观测性 | getDFXInfo（'@Computed get <name>'）支持 dump；异常 StateMgmtConsole.log | 代码走查 | `decoratorComputed.ts:117-122`、`:104` |
| 可测试性 | uipluginComputed/ComputedParams/MonitorAsyncSyncComputed 用例 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginComputed.ts` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 计算语义与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 计算行为不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 计算属性不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | 计算语义与字体缩放无关 | N/A |
| 深色模式 | 否 | 计算语义与深浅色模式无关 | N/A |
| 多窗口/分屏 | 否 | 求值由组件树驱动 | N/A |
| 多用户 | 否 | 进程内结构 | N/A |
| 版本升级 | 是 | @Computed 自 API 23 提供 | AC-1.1 |
| 生态兼容 | 是 | 与动态前端 @Computed 语义对齐（求值期写状态禁止共享语义） | AC-1.5 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（@Computed 归本特性；@Monitor/@SyncMonitor 归 Feat-03；V1 无对应装饰器（@Computed 为 V2 独有））
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala ComputedDecoratedVariable runFunctionAndObserve RenderingComputed cachedValue fireChange"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "Computed clearReverseBindings bindingRefs MIN_COMPUTED_ID tracked registry freeze delayed"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "Attempt to modify state variables from Computed function mutableStateMeta renderingComponent check"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:398-407`：@Computed 声明。
- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1586-1614`：接口契约。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts`：全量实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:308-377`：冲刷与冻结链路。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginComputed.ts`：回归用例。
