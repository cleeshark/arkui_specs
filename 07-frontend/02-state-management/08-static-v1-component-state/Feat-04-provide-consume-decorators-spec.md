# 特性规格

> Func-07-02-08-Feat-04 @Provide/@Consume 跨层级同步：固化静态前端 V1 跨层级双向同步装饰器的行为契约——@Provide 的「alias + varName 双注册」与 `allowOverride` 覆盖控制（重复注册抛 ReferenceError）、@Consume 的祖先链 `__findProvide__Internal` 递归查找、无源回退（`ConsumeOptions.defaultValue` fake Provide / 构造抛 Error）、fake 源的静默 set 语义、resetOnReuse 复用重绑（解绑旧源 + 重查新父链 + 旧源 fireChange 失效 memo 边）。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | @Provide/@Consume 跨层级同步 |
| 特性编号 | Func-07-02-08-Feat-04 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 静态范式 API 23 起（`@since 23 static`）；`resetOnReuse` `@since 26.0.0 static` |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 标准 |

@Provide 在祖先组件注册跨层级共享状态，@Consume 在任意后代组件按 alias 查找并建立双向同步：`ConsumeDecoratedVariable` 不持有 backing——`get()`/`set()` 直接代理 `sourceProvide_`（@Provide 实例）。查找沿 `ExtendableComponent.parent_` 链递归（`__findProvide__Internal`）；未命中且无默认值时构造期抛 Error，带 `ConsumeOptions.defaultValue` 时构造 fake Provide 实例本地兜底。@Provide 构造时按 alias 与 varName 双注册（二者不同时），重复注册（非 allowOverride）抛 ReferenceError。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProvide.ts`、`decoratorConsume.ts` 与 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:468-505`；SDK 公共声明 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:200-251`（@Provide/@Consume 与 alias/allowOverride 属性）。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态 @Provide/@Consume 行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | @Provide 公共声明与双注册行为 | alias/varName 双注册、allowOverride 覆盖控制、fake 构造重载，见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:200-230`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProvide.ts:30-73` |
| ADDED | @Consume 公共声明与祖先链查找 | `__findProvide__Internal` 递归查找、无源错误、defaultValue fake 回退，见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:232-251`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:26-50` |
| ADDED | 重复 @Provide 注册校验 | `__addProvide__Internal` 非 allowOverride 且祖先已注册同名 alias 抛 ReferenceError，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:472-477` |
| ADDED | resetOnReuse 复用重绑 | 解绑旧源、重查新父链、旧源 fireChange 失效 memo 边，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:86-140` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:200-251` | @Provide（alias/allowOverride 属性）与 @Consume（alias 属性）声明（@since 23 static） |
| 2 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:820-859` | `IProvideDecoratedVariable`/`IConsumeDecoratedVariable` 接口（含 makeConsume 重载与 ConsumeOptions） |
| 3 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1111-1127` | `ConsumeOptions<T>`（defaultValue 可选项） |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProvide.ts` | ProvideDecoratedVariable 全量实现（含 fake 构造重载） |
| 5 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts` | ConsumeDecoratedVariable 全量实现 |
| 6 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:468-505` | `__addProvide__Internal`/`__findProvide__Internal` 注册与查找 |
| 7 | 工厂源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:491-526` | makeProvide/makeConsume 双重载 |

---

## 用户故事

### US-1: @Provide 注册与跨层级可见

**作为** 应用开发者
**我想要** @Provide 变量的注册键与覆盖规则确定
**以便** 后代组件按可靠键查找且重名冲突被显式暴露

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN @Provide 构造 THEN 值域（BackingValue/互操作值域）建立后经 `owningView.__addProvide__Internal(provideAlias, this, allowOverride)` 注册；varName 与 provideAlias 不同时额外以 varName 再注册一次（同一实例双键）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProvide.ts:57-60`） | 正常 |
| AC-1.2 | WHEN `__addProvide__Internal` 收到 `allowOverride=false` 且本组件或祖先链已存在同名注册 THEN 抛出 ReferenceError `'Duplicate @Provide property with name <name>. Property with this name is provided by one of the ancestor Component already.'`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:472-477`） | 异常 |
| AC-1.3 | WHEN @Provide 本地 set 不等值 THEN 校验/包装（动态对象互操作分支）/写值/Registry 更新/watch 迁移/execWatchFuncs/setProxyValue 全链执行（与 @State set 同构）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProvide.ts:91-116`） | 正常 |
| AC-1.4 | WHEN @Provide 构造为 fake 源（@Consume 回退路径，无 owningView） THEN 仅建立本地值域（provideAlias_ = varName、allowOverride_ = false、不注册到任何视图）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProvide.ts:62-73`） | 边界 |
| AC-1.5 | WHEN `resetOnReuse(newValue)` 重置 @Provide THEN 值迁移同 set（含互操作分支）但静默不执行 execWatchFuncs（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProvide.ts:139-154`） | 边界 |

### US-2: @Consume 查找与回退

**作为** 应用开发者
**我想要** @Consume 的祖先链查找、失败错误与默认值回退行为确定
**以便** 跨层级数据传递的失败模式可预期

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN @Consume 构造 THEN 经 `owningView.__findProvide__Internal<T>(alias)` 沿 parent_ 链递归查找（本组件 providedVars_ 命中优先，未命中逐级上溯）；命中后经 `registerWatchToSource` 订阅源（watchId 存 myTriggerFromSourceWatchId_）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:33-47`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:499-505`） | 正常 |
| AC-2.2 | WHEN 查找未命中且未提供 `ConsumeOptions.defaultValue` THEN 构造抛 Error `'Can not initialize @Consume. @Consume <varName> has no default value or @Provide source!'`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:41-43`） | 异常 |
| AC-2.3 | WHEN 查找未命中且提供 `ConsumeOptions.defaultValue` THEN 构造 fake `ProvideDecoratedVariable`（checkFake=true，初始值经 makeV1Observed 包装）作为本地源；后续 set 走 fake 静默路径（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:34-40`） | 边界 |
| AC-2.4 | WHEN 读取 @Consume THEN `get()` 执行 selfTrack 后直接返回 `sourceProvide_.get()`（代理源，无自有 meta）；WHEN set 不等值且非 fake 源 THEN 经 `sourceProvide_.set(newValue)` 回写源（双向同步），本变量不重复执行 execWatchFuncs（源 set 已通知）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:52-69`） | 正常 |
| AC-2.5 | WHEN set 不等值且为 fake 源（checkFake=true） THEN 走本地静默路径：makeV1Observed 包装 + Registry 更新 + `sourceProvide_.set(newValue, false)`（双参 set：仅写值不触发 watch）+ 本变量 execWatchFuncs（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:70-80`） | 边界 |

### US-3: 复用重绑

**作为** 使用组件复用的应用开发者
**我想要** 复用时 @Consume 在新父组件链上重查 @Provide 且旧依赖失效
**以便** 复用实例消费新树数据且无残留订阅

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN `resetOnReuse(provideAlias, watchFunc?, consumeOptions?)` 调用 THEN 解绑旧源（旧 watchId 移除 + 观测对象注册解除，fake 源额外解除 Registry）后按新 alias 重查 `owner.__findProvide__Internal`，未命中时按 AC-2.2/2.3 语义回退（defaultValue fake / 抛 Error）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:86-124`） | 正常 |
| AC-3.2 | WHEN 重绑完成且存在旧源 THEN 对旧源执行 `fireChange()` 使先前父链 tenure 内记录的 memo 依赖边失效并下一帧迁移（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:129-139`） | 恢复 |
| AC-3.3 | WHEN @Consume 变量删除（aboutToBeDeletedInternal） THEN fake 源额外解除当前值 Registry 注册后走基类清理；真实源实例生命周期由 @Provide 侧管理（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:142-150`） | 恢复 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 单元测试（异常路径） | 见验证映射 VM-2 |
| AC-1.3 | R-3 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.4 | R-4 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.5 | R-5 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-2.1 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-2.2 | R-7 | 已有实现补录 | 单元测试（异常路径） | 见验证映射 VM-2 |
| AC-2.3 | R-8 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-2.4 | R-9 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-2.5 | R-10 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-3.1 | R-11 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-3.2 | R-12 | 已有实现补录 | 代码走查 + 设备走查 | 见验证映射 VM-3 |
| AC-3.3 | R-13 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | @Provide 构造 | 值域建立后经 `__addProvide__Internal(alias, this, allowOverride)` 注册；varName !== provideAlias 时以 varName 二次注册（同实例双键）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProvide.ts:57-60`） | makeProvide 工厂初始值经 makeV1Observed 包装（`stateMgmtFactory.ts:491-507`） | AC-1.1 |
| R-2 | 异常 | 重复注册（allowOverride=false 且链上同名） | `__addProvide__Internal` 抛 ReferenceError（Duplicate @Provide 消息含冲突名）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:472-477`） | allowOverride=true 时静默覆盖（map set）；SDK 默认值 false（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:229`） | AC-1.2 |
| R-3 | 行为 | @Provide 本地 set | 校验→包装→写值（setNoCheck）→Registry 更新→watch 迁移→execWatchFuncs→setProxyValue（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProvide.ts:91-116`） | 双参 `set(newValue, false)` 为仅写值变体（fake 源路径用，:118-121） | AC-1.3 |
| R-4 | 边界 | fake @Provide 构造（无 owningView 重载） | 仅本地值域（provideAlias_=varName、allowOverride_=false、mkDecoratorValue），不注册视图、不注册观测对象（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProvide.ts:62-73`） | 仅供 @Consume 回退与 resetOnReuse 回退构造 | AC-1.4 |
| R-5 | 边界 | @Provide resetOnReuse | 值迁移同 set 但静默（注释 'silent — no execWatchFuncs'）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProvide.ts:139-154`） | `@since 26.0.0 static` | AC-1.5 |
| R-6 | 行为 | @Consume 构造查找 | `__findProvide__Internal` 本组件 providedVars_ 优先、未命中沿 parent_ 递归；命中即 registerWatchToSource 订阅（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:33-47`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:499-505`） | 查找半径为构造时点组件树；后续父链变化不自动重查（重绑仅经 resetOnReuse） | AC-2.1 |
| R-7 | 异常 | 查找未命中且无 defaultValue | 构造抛 Error（消息含 varName 与 'no default value or @Provide source'）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:41-43`） | makeConsume 双重载：带 ConsumeOptions 的重载才可回退（`stateMgmtFactory.ts:509-526`） | AC-2.2 |
| R-8 | 边界 | 查找未命中且有 defaultValue | fake Provide 本地兜底（checkFake=true，defaultValue 经 makeV1Observed 包装并校验非函数）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:34-40`） | defaultValue 为函数值抛 TypeError（checkValueIsNotFunction） | AC-2.3 |
| R-9 | 行为 | @Consume 读取/回写 | get 代理 `sourceProvide_.get()`（selfTrack）；set 非 fake 时经 `sourceProvide_.set(newValue)` 回写源并更新 Registry，不重复执行本变量 watch（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:52-69`） | set 相等值直接返回（:61-63） | AC-2.4 |
| R-10 | 边界 | fake 源的 @Consume set | makeV1Observed 包装 + Registry 更新 + `sourceProvide_.set(newValue, false)` 静默写 + 本变量 execWatchFuncs（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:70-80`） | fake 路径变更不传播到任何父组件（本地兜底语义） | AC-2.5 |
| R-11 | 行为 | @Consume resetOnReuse | 旧源解绑（watchId/观测注册，fake 额外解除 Registry）→ 新 alias 重查（owner 为 undefined 时结果为 undefined 走回退）→ 按构造语义回退（defaultValue fake / 抛 Error）→ 订阅新源（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:86-124`） | resetOnReuse 抛错消息 'Can not resetOnReuse @Consume …'（:119） | AC-3.1 |
| R-12 | 恢复 | 重绑后旧源失效 | oldSource.fireChange() 使 memo 依赖边失效并下一帧迁移（KEY FIX 镜像 Link.resetOnReuse）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:129-139`） | fireChange 对 fake 与真实源统一执行 | AC-3.2 |
| R-13 | 恢复 | @Consume 删除 | fake 源解除 Registry 注册后走基类清理；真实源实例生命周期归 @Provide 侧（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:142-150`） | 源订阅闭包弱引用自动回收兜底 | AC-3.3 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-3、R-4、R-6、R-8、R-9、R-10 / AC-1.1、AC-1.3、AC-1.4、AC-2.1、AC-2.3、AC-2.4、AC-2.5 | 代码走查 | `decoratorProvide.ts:30-164`（双注册/双参 set/fake 构造/resetOnReuse）与 `decoratorConsume.ts:26-151`（查找/回退/代理 set）全量走查；注册与查找链路 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:472-505` |
| VM-2 | R-2、R-7 / AC-1.2、AC-2.2 | 单元测试（异常路径）+ 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:473-475`（ReferenceError）与 `decoratorConsume.ts:41-43`（Error）错误消息精确匹配；现无专用 ut，规划于测试补录任务新增 |
| VM-3 | R-5、R-11、R-12、R-13 / AC-1.5、AC-3.1、AC-3.2、AC-3.3 | 代码走查 + 设备走查 | `decoratorConsume.ts:86-140`（重绑/旧源失效）与 `decoratorProvide.ts:139-154`（静默重置）；GlobalReuse 联动归 07-03-07 域用例承接 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `Provide`（@Provide 装饰器） | Public（ArkTS 属性装饰器契约，@kit ArkUI） | `alias: string = ""`；`allowOverride: boolean = false` | 装饰属性（编译期降级为 makeProvide 工厂调用） | N/A（重复注册抛 ReferenceError） | 跨层级双向同步提供方（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:200-230`） | AC-1.1、AC-1.2 |
| `Consume`（@Consume 装饰器） | Public（ArkTS 属性装饰器契约，@kit ArkUI） | `alias: string = ""` | 装饰属性（编译期降级为 makeConsume 工厂调用） | N/A（无源抛 Error） | 跨层级同步消费方（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:232-251`） | AC-2.1、AC-2.2、AC-2.3 |
| `ConsumeOptions<T>` | Public（ArkTS 接口契约） | `defaultValue?: T` | — | N/A | @Consume 无源回退默认值（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1111-1127`） | AC-2.3 |
| `IStateMgmtFactory.makeProvide` | Public（ArkTS 工厂契约） | owner/varName/provideAlias/initValue/allowOverride/watchFunc? | `IProvideDecoratedVariable<T>` | N/A | 创建 @Provide（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1224-1239`） | AC-1.1 |
| `IStateMgmtFactory.makeConsume`（双 overload） | Public（ArkTS 工厂契约） | owner/varName/provideAlias/watchFunc?/consumeOptions? | `IConsumeDecoratedVariable<T>` | N/A | 创建 @Consume（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1241-1270`） | AC-2.1、AC-2.3 |
| `IConsumeDecoratedVariable.resetOnReuse` | Public（ArkTS 接口契约） | `provideAlias: string, watchFunc?, consumeOptions?` | void | N/A | 复用重绑（`@since 26.0.0 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:846-859`） | AC-3.1 |

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 装饰器] Provide**

| 属性 | 值 |
|------|-----|
| 函数签名 | `@Retention({policy: "SOURCE"}) export declare @interface Provide { alias: string = ""; allowOverride: boolean = false; }` |
| 返回值 | 编译期降级为 `STATE_MGMT_FACTORY.makeProvide(owner, varName, provideAlias, initValue, allowOverride, watchFunc?)` 工厂调用 |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:200-230`） |
| 错误码 | N/A（重复注册 ReferenceError） |
| 关联 AC | AC-1.1、AC-1.2、AC-1.3 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| alias | string | 否 | "" | 注册键；空串时回退 varName 作为键 |
| allowOverride | boolean | 否 | false | true 时允许覆盖祖先同名注册 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | alias 与 varName 不同 | 双键注册（alias + varName） | AC-1.1 |
| 2 | 祖先已注册同名且 allowOverride=false | 抛 ReferenceError | AC-1.2 |
| 3 | 本地 set 不等值 | 全通知链（同 @State set） | AC-1.3 |

**[ArkTS 装饰器] Consume**

| 属性 | 值 |
|------|-----|
| 函数签名 | `@Retention({policy: "SOURCE"}) export declare @interface Consume { alias: string = ""; }` |
| 返回值 | 编译期降级为 `STATE_MGMT_FACTORY.makeConsume(owner, varName, provideAlias, watchFunc?, consumeOptions?)` 工厂调用 |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:232-251`） |
| 错误码 | N/A（无源且无默认值抛 Error） |
| 关联 AC | AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| alias | string | 否 | "" | 查找键；空串时回退 varName |
| （编译期）consumeOptions | ConsumeOptions&lt;T&gt; | 否 | 无 | defaultValue 非函数值 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 祖先链命中同名 @Provide | 订阅源，get/set 代理源 | AC-2.1、AC-2.4 |
| 2 | 未命中且无 defaultValue | 构造抛 Error | AC-2.2 |
| 3 | 未命中且有 defaultValue | fake Provide 本地兜底 | AC-2.3 |
| 4 | fake 源 set | 静默写 + 本变量 watch | AC-2.5 |
| 5 | resetOnReuse(newAlias, …) | 重查新父链 + 旧源失效 | AC-3.1、AC-3.2 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** 静态范式 API 23（@Provide/@Consume/ConsumeOptions/makeProvide/makeConsume `@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:206`、`:238`、`:1115`、`:1231`、`:1249`）；`resetOnReuse` `@since 26.0.0 static`（`:858`）。动态范式 @Provide/@Consume API 9 起（07-02-01 基线对照）。
- **API 版本号策略:** 装饰器属性（alias/allowOverride）随装饰器整体标注。
- **与动态前端（07-02-01）的语义对齐:** 双向同步语义一致；实现差异——动态侧为 ObservedPropertyAbstractPu 双向订阅（findProvidePU__ 递归），静态侧为直接代理（无自有 meta）+ fake Provide 回退；@Consume 默认值回退为两端共有能力（动态侧 @Consume 无源同样支持默认值兜底）。
- **静态侧特有行为:** 双键注册（varName !== alias 时以两键注册同一实例）；fake 源 set 的静默双参路径。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 无自有 meta | @Consume 依赖记录与通知复用 @Provide 源 meta（代理范式） | AC-2.4 |
| 注册键封闭 | @Provide 双键（alias/varName）注册；查找半径为构造时点组件树 | AC-1.1、AC-2.1 |
| 覆盖需显式授权 | allowOverride=false 时重复注册抛 ReferenceError | AC-1.2 |
| 回退本地化 | fake Provide 为组件实例本地兜底，不跨实例共享 | AC-2.3、AC-2.5 |
| 复用失效传播 | 重绑后旧源 fireChange 使 memo 依赖边失效 | AC-3.2 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | @Consume 读写零中转（直接代理源）；祖先链查找为构造期一次性 O(深度) | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:52-69` |
| 内存 | fake 源随变量删除解除 Registry 注册；源订阅闭包弱引用 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:142-150` |
| 可靠性 | 重绑路径旧源失效传播（KEY FIX 注释固化）；未命中错误消息含变量名便于定位 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:129-139` |
| 可观测性 | get/set/resetOnReuse 触发 StateMgmtDFX.functionTrace；GlobalReuse 探针日志 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts:53`、`:138` |
| 可测试性 | 异常路径（ReferenceError/Error）现无专用 ut，测试补录任务承接 | 代码走查 + 单元测试规划 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/Makefile:143-163` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 跨层级同步语义与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 祖先链查找不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 状态变量不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | 同步语义与字体缩放无关 | N/A |
| 深色模式 | 否 | 同步语义与深浅色模式无关 | N/A |
| 多窗口/分屏 | 否 | 跨层级同步由组件树驱动 | N/A |
| 多用户 | 否 | 注册表为应用进程内结构 | N/A |
| 版本升级 | 是 | @Provide/@Consume 自 API 23 提供；resetOnReuse API 26.0.0 起 | AC-3.1 |
| 生态兼容 | 是 | 与动态前端 @Provide/@Consume 语义对齐；双键注册与 fake 静默路径为静态侧实现细节 | AC-1.1、AC-2.5 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（@Provide/@Consume 归本特性；V2 @Provider/@Consumer 归 07-02-11；互操作桥接归 07-02-14）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala ProvideDecoratedVariable addProvide allowOverride duplicate ReferenceError dual key registration"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "ConsumeDecoratedVariable findProvide ancestor chain fake provide defaultValue fallback"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "Consume resetOnReuse rebind provideAlias fireChange oldSource invalidate memo"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:200-251`：@Provide/@Consume 声明。
- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:820-859`：接口契约。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProvide.ts`：@Provide 实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsume.ts`：@Consume 实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:468-505`：注册与查找链路。
