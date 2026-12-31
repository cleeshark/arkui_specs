# 特性规格

> Func-07-02-09-Feat-02 @Track 属性级精确追踪：固化静态前端 V1 @Track 装饰属性的编译期降级契约——per-property meta 骨架（`__backing_<prop>` + `__meta_<prop>` + conditionalAddRef/fireChange/executeOnSubscribingWatches 访问器）、V1 renderId 身份匹配门控（`shouldAddRef(____V1RenderId)`）、`IObservedAnyProp` 通配绑定（`addRefAnyProp()` 读取全部 per-property meta）、@Track 与 @Observed 的配合约束、`propDeepCopy` 对 @Track 对象的深拷贝支持、DFX TRACK 分类与互操作 @Track 双路径边界（onTrackPropertyRead/onTrackPropertyChange 归 07-02-14）。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | @Track 属性级精确追踪 |
| 特性编号 | Func-07-02-09-Feat-02 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 静态范式 API 23 起（`@since 23 static`） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 标准 |

@Track 装饰 @Observed 类的属性使其获得**属性级精确依赖追踪**：编译期为每个 @Track 属性生成独立 `__meta_<prop>`（per-property meta），getter 以 `conditionalAddRef`（V1 renderId 匹配门控）记录依赖，setter 在 !== 变更后 fireChange 并触发属性级 watch——仅实际依赖该属性的 UI 更新。实现 IObservedAnyProp 的类可经 `addRefAnyProp()` 一次性读取全部 per-property meta（通配 Monitor 绑定）。@Track 须与 @Observed 配合使用（SDK 声明层约束）。降级形态样本位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:58-141`；SDK 声明 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:84-95`（@Track）、`:1861-1871`（IObservedAnyProp）。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态 @Track 行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | @Track 公共声明与 per-property 降级骨架 | `__backing_/__meta_` + 访问器三件套，见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:84-95`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:62-140` |
| ADDED | V1 renderId 身份匹配门控 | conditionalAddRef 以 `shouldAddRef(____V1RenderId)` 精确匹配，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:109-113`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:118-123` |
| ADDED | IObservedAnyProp 通配绑定 | `addRefAnyProp()` 读取全部 per-property meta（@since 26.0.0 static），见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1861-1871` |
| ADDED | @Track 对象深拷贝与 DFX 支持 | propDeepCopy 按 @Track 属性生成依赖、ObservedType.TRACK 分类，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProp.ts:53-58`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/stateMgmtDFX.ts:410-412` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:84-95` | @Track 装饰器声明（@Track 属性变更仅触发关联属性 UI 更新，@since 23 static） |
| 2 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1861-1871` | IObservedAnyProp（addRefAnyProp，@since 26.0.0 static） |
| 3 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1091-1108` | IObservedObject（setV1RenderId） |
| 4 | 编译产物样本 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:58-141` | @Track 属性降级骨架（ClassA：classB/classC per-property meta） |
| 5 | 编译产物样本 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:143-238` | IObservedAnyProp 实现样本（ClassA_ObserveAnyProp_NoAnyMeta） |
| 6 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:118-123` | shouldAddRef V1 renderId 匹配判定 |
| 7 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:132-184` | addRef 相位分支与 fireChange（per-property meta 行为基座） |
| 8 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:429-494` | V1/V2 addRef 计数与 fireChange 回归 |

---

## 用户故事

### US-1: per-property 降级骨架与精确依赖

**作为** 应用开发者
**我想要** @Track 属性的读写精确记录该属性依赖并精确通知
**以便** 单属性变更只刷新实际依赖它的 UI

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN UIPlugin 降级 @Observed 类的 @Track 属性 THEN 生成 `__backing_<prop>`（后备字段）+ `__meta_<prop>`（构造期经 `STATE_MGMT_FACTORY.makeMutableStateMeta(this, '__meta_<prop>')` 创建，宿主对象为 wildcard LSV 反目标）+ getter/setter 访问器（降级样本 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:62-81`） | 正常 |
| AC-1.2 | WHEN 渲染期读取 @Track 属性 THEN getter 经 `conditionalAddRef(meta)`（`ObserveSingleton.instance.shouldAddRef(this.____V1RenderId)` 门控）执行 `meta.addRef()` 记录该属性独立依赖后返回后备值（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:109-118`） | 正常 |
| AC-1.3 | WHEN 对 @Track 属性赋值且新值 !== 后备值 THEN 写后备值 → `__meta_<prop>.fireChange()`（仅该属性依赖失效）→ `executeOnSubscribingWatches('<prop>')`（属性级 watch）；值相等不通知（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:119-140`） | 正常 |
| AC-1.4 | WHEN 读取嵌套 @Track 属性链（`classA.classB.propB1`） THEN 逐层 getter 各自记录依赖（外层 classB meta + 内层属性 meta，共 2 次 addRef）；内层属性变更仅触发内层 meta 的 fireChange（外层不失效）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:474-475`（2 次 addRef 断言）、`:421-426`（嵌套读改）） | 正常 |
| AC-1.5 | WHEN @Track 装饰未被 @Observed 装饰的类属性 THEN 不具备本规格定义的降级骨架与观测行为（SDK 声明 @Track 须与 @Observed 配合；运行时无 @Track 装饰器函数，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:84-95` 仅声明装饰契约） | 边界 |

### US-2: V1 renderId 身份匹配

**作为** 静态前端框架开发者
**我想要** V1 相位下依赖记录以对象 renderId 与当前 renderingId 一致为前提
**以便** V1 组件树中各组件的依赖互不交叉误记录

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN 框架渲染 V1 组件期间触及观测对象 THEN `ObserveSingleton.setV1RenderId(value)` 将当前 renderingId 写入对象（对象实现 IObservedObject 时直写、接口代理 handler 实现时写 handler——代理路径为空实现不传播，Feat-01 R-16）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:88-108`） | 正常 |
| AC-2.2 | WHEN V1 相位（renderingComponent === RenderingComponentV1）下 conditionalAddRef 执行 THEN `shouldAddRef(____V1RenderId)` 要求对象 renderId 与当前 renderingId 一致才 addRef；V2 相位（≥ RenderingComponentV2）恒记录（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:118-123`） | 边界 |
| AC-2.3 | WHEN V1 相位下对象 renderId 与 renderingId 不一致 THEN conditionalAddRef 不记录依赖（防止交叉组件误依赖）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:429-446`（Test 2：匹配时 1 次 addRef 的对照样本）） | 边界 |

### US-3: 通配绑定与深拷贝支持

**作为** 使用通配 Monitor 或 @Prop 深拷贝的应用开发者
**我想要** @Track 对象支持整体依赖绑定与深拷贝时的依赖正确性
**以便** 通配监听与单向同步场景行为完整

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN 类实现 `IObservedAnyProp` 且通配依赖方需要整体绑定时 THEN `addRefAnyProp()` 一次性读取全部 per-property meta（`this.__meta_<prop>.addRef()` 逐属性执行）（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1861-1871`；样本 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:164-169`、`:353-357`） | 正常 |
| AC-3.2 | WHEN @Prop 深拷贝持有 @Observed+@Track 对象 THEN `propDeepCopy` 为每个 @Track 属性生成依赖记录（源注释声明，防对象属性父→子更新丢失）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProp.ts:53-58`） | 边界 |
| AC-3.3 | WHEN @Observed+@Track 对象进入 Registry 簿记 THEN ObservedType 分类为 TRACK（DFX dump 显示 '@Track' 装饰器名与 per-property meta 信息）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/stateMgmtDFX.ts:410-412`、`:631-653`） | 正常 |
| AC-3.4 | WHEN 动态前端 @Observed+@Track 对象进入静态侧（互操作） THEN 属性读写经 `onTrackPropertyRead/onTrackPropertyChange` 回调转发到静态侧 MutableStateMeta（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBackingValue.ts:7-52`）——完整契约归 07-02-14 | 边界 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 单元测试（降级形态） | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 单元测试（addRef 计数） | 见验证映射 VM-2 |
| AC-1.3 | R-3 | 已有实现补录 | 单元测试（fireChange 计数） | 见验证映射 VM-2 |
| AC-1.4 | R-4 | 已有实现补录 | 单元测试（嵌套双计数） | 见验证映射 VM-2 |
| AC-1.5 | R-5 | 已有实现补录 | SDK 声明走查 | 见验证映射 VM-3 |
| AC-2.1 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |
| AC-2.2 | R-7 | 已有实现补录 | 单元测试（renderId 匹配） | 见验证映射 VM-2 |
| AC-2.3 | R-7 | 已有实现补录 | 单元测试（不匹配不记录） | 见验证映射 VM-2 |
| AC-3.1 | R-8 | 已有实现补录 | 单元测试（通配绑定） | 见验证映射 VM-5 |
| AC-3.2 | R-9 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-3.3 | R-10 | 已有实现补录 | 代码走查（DFX） | 见验证映射 VM-4 |
| AC-3.4 | R-11 | 已有实现补录 | 代码走查（互操作边界） | 见验证映射 VM-4 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | @Track 属性编译降级 | `__backing_<prop>` + `__meta_<prop>`（构造期 makeMutableStateMeta(this, '__meta_<prop>')，宿主为 wildcard LSV 反目标）+ 访问器三件套（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:62-81`） | meta 构造在构造器内逐属性执行；宿主注册 ObservedObjectRegistry | AC-1.1 |
| R-2 | 行为 | 渲染期读取 @Track 属性 | conditionalAddRef（shouldAddRef(____V1RenderId) 门控）→ meta.addRef()（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:109-118`；门控实现 `base/observeSingleton.ts:118-123`） | conditionalAddRef 为 protected helper（不内联，继承类共用，:107-108 注释） | AC-1.2 |
| R-3 | 行为 | @Track 属性赋值（!==） | 写后备值 → `__meta_<prop>.fireChange()`（仅该属性依赖失效与帧请求）→ executeOnSubscribingWatches('<prop>')；相等不通知（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:119-140`） | fireChange 通知链（hasFired/帧去重/Computed 写异常）归 07-02-12 R-11、R-12、R-13（共享 meta 实现） | AC-1.3 |
| R-4 | 行为 | 嵌套 @Track 链读写 | 逐层独立记录依赖（外层属性 meta + 内层属性 meta）；内层变更仅内层失效（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:474-492`） | Test 4/5 断言：`classA.classB.propB1` 2 次 addRef、`classA.classB = new …` 1 次 fireChange | AC-1.4 |
| R-5 | 边界 | @Track 脱离 @Observed 使用 | 无降级骨架与观测行为（SDK 契约 @Track 须配合 @Observed；运行时无装饰器函数）（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:84-95`） | 约束为声明层契约，编译器执行 | AC-1.5 |
| R-6 | 行为 | 框架渲染 V1 组件触及观测对象 | setV1RenderId 将 renderingId 写入对象（对象直写；接口代理路径空实现不传播）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:88-108`） | V1 renderId 默认 0；渲染期由框架批量标记 | AC-2.1 |
| R-7 | 边界 | V1 相位 conditionalAddRef | shouldAddRef：V1 相位要求 renderId === renderingId；V2 相位恒记录；不匹配不记录（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:118-123`） | V1 renderId 匹配语义与动态侧 V1 精确依赖对齐（07-02-01 基线） | AC-2.2、AC-2.3 |
| R-8 | 行为 | IObservedAnyProp.addRefAnyProp() | 一次性读取全部 per-property meta（通配依赖方绑定入口，@since 26.0.0 static）（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1861-1871`；样本 `tests/uipluginObservedObject3.ts:164-169`） | 消费方为通配 Monitor 与 V1 整对象依赖场景 | AC-3.1 |
| R-9 | 边界 | @Prop 深拷贝 @Observed+@Track 对象 | propDeepCopy 为每个 @Track 属性生成 addRef（父→子更新防丢失）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProp.ts:53-58` 注释约束） | propDeepCopy 实现于 @koalaui/common（外部模块） | AC-3.2 |
| R-10 | 行为 | @Track 对象 Registry 簿记 | ObservedType.TRACK 分类（DFX '@Track' 装饰器名 + per-property meta 信息提取）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/stateMgmtDFX.ts:410-412`、`:631-634`） | TRACK/INTERFACE_MAKEOBSERVED/TRACE/BUILTIN_V2/BUILTIN_MAKEOBSERVED 走 extractMetaInfos 明细分支 | AC-3.3 |
| R-11 | 边界 | 动态 @Track 对象进入静态侧 | onTrackPropertyRead/onTrackPropertyChange 回调转发到静态 MutableStateMeta（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBackingValue.ts:7-52`） | 完整互操作契约归 07-02-14；本域仅声明边界 | AC-3.4 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1 / AC-1.1 | 单元测试（Panda SDK） | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:58-141`（ClassA @Track classB/classC 降级骨架形态），经 `tests/Makefile:143-163` 运行 |
| VM-2 | R-2、R-3、R-4、R-7 / AC-1.2、AC-1.3、AC-1.4、AC-2.2、AC-2.3 | 单元测试（addRef/fireChange 计数） | `uipluginObservedObject3.ts:429-494`（Test 2：V1 匹配 1 次 addRef；Test 3：V2 1 次；Test 4/5：嵌套 2 次 addRef + 1 次 fireChange；V1 需 MockedElement 注入 currentScope，:432-437 注释） |
| VM-3 | R-5、R-9 / AC-1.5、AC-3.2 | SDK 声明走查 + 代码走查 | `decorator.static.d.ets:84-95` 配合约束；`decoratorProp.ts:53-58` propDeepCopy 注释约束 |
| VM-4 | R-6、R-10、R-11 / AC-2.1、AC-3.3、AC-3.4 | 代码走查 | `observeSingleton.ts:88-108`（setV1RenderId 分发）、`stateMgmtDFX.ts:410-412`（TRACK 分类）、`interopBackingValue.ts:7-52`（双路径回调边界） |
| VM-5 | R-8 / AC-3.1 | 单元测试（通配绑定） | `uipluginObservedObject3.ts:143-238`（ClassA_ObserveAnyProp_NoAnyMeta 样本）与 `:325-398`（ClassB_ObserveAnyProp per-property meta + addRefAnyProp 实现） |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `Track`（@Track 装饰器） | Public（ArkTS 属性装饰器契约，@kit ArkUI） | 无参数（装饰 @Observed 类属性） | 编译期降级为 per-property meta 骨架 | N/A | 属性级精确追踪（@since 23 static，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:84-95`） | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5 |
| `IObservedAnyProp`（addRefAnyProp） | Public（ArkTS 接口契约） | 无参 | void | N/A | 任意一层属性变更的整体依赖引用（@since 26.0.0 static，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1861-1871`） | AC-3.1 |

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 装饰器] Track**

| 属性 | 值 |
|------|-----|
| 函数签名 | `@Retention({policy: "SOURCE"}) export declare @interface Track {}` |
| 返回值 | 编译期降级为 `__backing_<prop>` + `__meta_<prop>` + conditionalAddRef/fireChange/executeOnSubscribingWatches 访问器 |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:84-95`） |
| 错误码 | N/A |
| 关联 AC | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| 装饰目标 | @Observed 类属性 | 是 | 无 | 须与 @Observed 配合；未配合时无降级骨架（编译器约束） |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 渲染期读取（V1 匹配/V2） | conditionalAddRef 门控后记录该属性依赖 | AC-1.2 |
| 2 | 赋不等值 | 仅该属性 fireChange + 属性级 watch | AC-1.3 |
| 3 | 嵌套链读写 | 逐层独立依赖记录 | AC-1.4 |
| 4 | 赋相等值 | 不通知 | AC-1.3 |

**[ArkTS 接口] IObservedAnyProp**

| 属性 | 值 |
|------|-----|
| 函数签名 | `export declare interface IObservedAnyProp { addRefAnyProp(): void; }` |
| 返回值 | void |
| 开放范围 | Public（ArkTS 契约；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1861-1871`，@since 26.0.0 static） |
| 错误码 | N/A |
| 关联 AC | AC-3.1 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| （实现方） | @Observed 类 | — | — | 实现方须在 addRefAnyProp 内读取全部 per-property meta |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 通配依赖方绑定 | 逐属性 addRef（整体依赖） | AC-3.1 |
| 2 | 任一属性后续变更 | 已整体绑定的依赖方收到通知 | AC-3.1 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。per-property meta 为运行时内存结构（@JsonIgnore 标注排除序列化）。
- **最低支持版本:** @Track 静态范式 API 23（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:93`）；`IObservedAnyProp` `@since 26.0.0 static`（`:1868`）。动态范式 @Track API 10 起（07-02-02 基线对照）。
- **API 版本号策略:** 按静态范式标注；IObservedAnyProp 按版本演进标注。
- **与动态前端（07-02-02）的语义对齐:** 属性级精确追踪语义一致（仅依赖属性 UI 更新）；实现差异——动态侧 @Track 为运行时注册 trackedObject 属性列表（ObservedObject 的 Set 精确比对），静态侧为编译期 per-property meta 骨架（无运行时装饰器函数）。
- **@Computed 求值期写 @Track 属性:** 抛运行时异常（`base/mutableStateMeta.ts:157-159`，fireChange 共享实现，07-02-12 R-13 同源）。
- **@Track 与 @Trace 的范式边界:** @Trace（@ObservedV2 类，API 12 dynamic / 23 static）归 07-02-12；@Track（@Observed 类）归本域。同类不可混用两套装饰器。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 编译期骨架 | @Track 能力来自降级骨架；运行时无装饰器函数 | AC-1.1、AC-1.5 |
| 属性级隔离 | per-property meta 独立失效；嵌套层互不扩散 | AC-1.3、AC-1.4 |
| V1 身份匹配 | V1 相位 renderId 精确匹配（与 V2 恒记录二态） | AC-2.2、AC-2.3 |
| 通配绑定入口 | 整体依赖经 IObservedAnyProp 显式契约 | AC-3.1 |
| 共享基座 | fireChange 通知链/相位分支复用 07-02-12 规格化的 MutableStateMeta 实现 | AC-1.3 |
| 互操作边界 | 动态 @Track 双路径转发归 07-02-14 | AC-3.4 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 属性级隔离使未依赖属性零通知；conditionalAddRef 非匹配时零开销 | 单元测试（计数） | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:444-492` |
| 内存 | per-property meta 以宿主为 WeakRef 反目标（防循环引用）；meta 终结经 FinalizationRegistry | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:84-124` |
| 可靠性 | 嵌套层独立失效防止级联冗余刷新 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:474-478` |
| 可观测性 | ObservedType.TRACK 分类 + extractMetaInfos per-property 明细支持 DFX dump | 走查 + dump 输出 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/stateMgmtDFX.ts:631-653` |
| 可测试性 | uipluginObservedObject3 Test 2~5 覆盖 V1/V2 计数与 fireChange | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:429-494` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 追踪语义与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 追踪行为不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 数据对象追踪不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | 追踪行为与字体缩放无关 | N/A |
| 深色模式 | 否 | 追踪行为与深浅色模式无关 | N/A |
| 多窗口/分屏 | 否 | V1 renderId 由组件渲染驱动，与窗口数量无关 | N/A |
| 多用户 | 否 | per-property meta 为应用进程内结构 | N/A |
| 版本升级 | 是 | @Track 自 API 23 提供；IObservedAnyProp API 26.0.0 起 | AC-3.1 |
| 生态兼容 | 是 | 与动态前端 @Track 语义对齐；互操作双路径归 07-02-14 | AC-3.4 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（@Track 归本特性；@Observed 通道归 Feat-01；@Trace/V2 归 07-02-12；互操作双路径归 07-02-14）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala @Track per-property meta __backing_ __meta_ conditionalAddRef fireChange lowering"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "ObserveSingleton setV1RenderId shouldAddRef V1 renderId matching RenderingComponentV1"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "IObservedAnyProp addRefAnyProp wildcard binding per-property metas"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "interopBackingValue onTrackPropertyRead onTrackPropertyChange dynamic observed object static meta"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:84-95`：@Track 声明。
- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1861-1871`：IObservedAnyProp 声明。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts`：降级骨架样本与计数回归。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:88-123`：renderId 写入与匹配。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBackingValue.ts`：互操作双路径边界。
