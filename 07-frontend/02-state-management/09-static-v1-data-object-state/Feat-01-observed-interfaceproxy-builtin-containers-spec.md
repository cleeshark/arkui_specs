# 特性规格

> Func-07-02-09-Feat-01 @Observed InterfaceProxyHandler 代理与内置容器观测：固化静态前端 V1 数据对象级观测的转换与包装契约——`InterfaceProxyHandler`（reflect.Proxy 拦截器，非 API 路径整对象单 meta `__metaInterfaceV1_`、API 路径键控 meta 三态差异）、`@Observed` 类兼容降级（无 @Track 整对象单 meta）、`makeV1Observed` 浅转换边界（仅内置容器 + 对象字面量，类实例原样返回）、内部 `Wrapped*` 包装（BUILTIN_V1 分类）与用户面 `ObservedArray/ObservedMap/ObservedSet/ObservedDate` 容器类（@since 26.0.0 static）双轨、`ObservedObjectRegistry` DFX 簿记。@Track 属性级精确追踪归 Feat-02。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | @Observed InterfaceProxyHandler 代理与内置容器观测 |
| 特性编号 | Func-07-02-09-Feat-01 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 静态范式 API 23 起（@Observed `@since 23 static`）；ObservedArray/Map/Set/Date `@since 26.0.0 static` |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 标准 |

静态前端 V1 数据对象观测有三条通道：**编译期降级**（@Observed/@Track 类经 UIPlugin 降级为 IObservedObject 骨架，兼容模式整对象单 meta）、**运行时代理**（接口对象字面量经 `StateMgmtTool.createProxy` 创建 reflect.Proxy，`InterfaceProxyHandler` 以 `__metaInterfaceV1_` 整对象单 meta 安装）、**包装转换**（内置 Array/Map/Set/Date 经 `uiUtils.makeV1Observed` 浅观测包装为内部 `Wrapped*`）。arkoala 不实现 @Observed 运行时类装饰器函数——观测能力全部来自降级骨架与代理/包装（ADR-1）。另有用户面 `ObservedArray/ObservedMap/ObservedSet/ObservedDate` 容器类（可直接构造/继承，一层观测）。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts`、`base/uiUtilsImpl.ts`、`utils.ts`；SDK 声明 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:74-82`（@Observed）、`utils.static.d.ets:743-905`（容器类）。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态 V1 数据对象观测通道固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | @Observed 公共声明与三条观测通道 | 编译降级/运行时代理/包装转换，见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:74-82`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:27-161` |
| ADDED | InterfaceProxyHandler 整对象单 meta（V1 路径） | `__metaInterfaceV1_` 标签 + get/set 陷阱整对象级 addRef/fireChange，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:40-46`、`:98-116`、`:133-151` |
| ADDED | makeV1Observed 浅转换边界 | 非对象/已观测/类实例原样返回；仅内置容器与对象字面量转换，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:147-165` |
| ADDED | 用户面 ObservedArray/Map/Set/Date 容器类 | 一层观测 + LENGTH_AND_ANY_KEY 批次通知（@since 26.0.0 static），见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:495`、`:1272`、`:1466`、`:1698` |
| ADDED | ObservedObjectRegistry DFX 簿记与 ObservedType 分类 | 装饰变量注册表 + 观测类型分类（INTERFACE_V1/BUILTIN_V1/OBSERVED 等），见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/stateMgmtDFX.ts:397-427`、`:497-519` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:74-82` | @Observed 装饰器声明（装饰 class，@since 23 static） |
| 2 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:741-905` | ObservedArray/ObservedDate/ObservedMap/ObservedSet 容器类声明（@since 26.0.0 static） |
| 3 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1081-1108` | IObservedObject 接口（setV1RenderId） |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts` | InterfaceProxyHandler 全量实现 |
| 5 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/stateMgmtTool.ts:39-108` | isIObservedObject/isInterfaceProxyHandler/tryGetHandler/createProxy |
| 6 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:121-207` | makeObservedEntrance/makeV1Observed/autoProxyObject/makeObserved 三路转换 |
| 7 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:495-760` | ObservedArray 实现（其余容器同构） |
| 8 | 编译产物样本 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:240-320` | @Observe 兼容模式（无 @Track 整对象单 meta）降级形态 |
| 9 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:405-499` | 嵌套观测对象 init/read/modify/addRef/fireChange 回归 |

---

## 用户故事

### US-1: 接口对象字面量的运行时代理

**作为** 应用开发者
**我想要** 接口类型对象字面量经静态装饰变量持有时自动获得观测能力
**以便** 字面量属性修改驱动 UI 刷新

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN V1 装饰变量（@State 等）工厂路径对接口类型对象字面量执行 `makeV1Observed` THEN `StateMgmtTool.isObjectLiteral` 判定为字面量后经 `makeObservedProxyNoCheck(value, false, false)` 创建 reflect.Proxy（目标类接口集 + JsonReplacer 接口），`InterfaceProxyHandler` 以非 API 路径构造（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:161-163`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/stateMgmtTool.ts:98-103`） | 正常 |
| AC-1.2 | WHEN InterfaceProxyHandler 以非 API 路径构造（isAPI=false, allowDeep=false） THEN 使用**单一非键控 meta**（标签 `__metaInterfaceV1_`，经 `STATE_MGMT_FACTORY.makeMutableStateMeta(this, '__metaInterfaceV1_')` 构造，handler 自身为观测对象）；isAPI=true 时改用键控 meta `__metaInterfaceMakeObserved_`；allowDeep=true 的非 API 路径标签为 `__metaInterfaceMakeObserved_`（仍单 meta）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:36-47`） | 正常 |
| AC-1.3 | WHEN 渲染期经代理读取属性（get 陷阱） THEN 非函数值且 `shouldAddRef()`（renderingComponent > 0）时按路径分支记录依赖：非 API 路径 `__meta.addRef()`（整对象级，无 varName）；API 路径 `__keyedMeta.addRef(varName)`（键控）；读取值经 `makeObservedEntrance(value, allowDeep_, isAPI_)` 深浅转换返回（V1 allowDeep=false 原样返回）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:107-132`） | 正常 |
| AC-1.4 | WHEN 经代理赋值（set 陷阱）且新值与 getter 当前值不等 THEN 执行目标 setter 后按路径 fireChange（非 API 整对象级 `__meta.fireChange()`；API 键控 `__keyedMeta.fireChange(varName)`）并 `executeOnSubscribingWatches(varName)` 触发订阅 watch；值相等不通知（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:133-151`） | 正常 |
| AC-1.5 | WHEN 反射调用（get/set 陷阱内 setter.invoke/getter.invoke）抛出异常 THEN 异常经 `console.log` 记录后吞掉（不中断不上抛错误码）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:128-130`、`:148-150`） | 边界 |
| AC-1.6 | WHEN 代理对象被 JSON 序列化 THEN `invoke` 陷阱拦截 `jsonReplacer` 方法名返回 `toJSONObject()`（遍历目标类 %%get- 前缀实例方法收集非 skipSymbol 值）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:61-89`、`:152-157`） | 正常 |

### US-2: @Observed 类兼容降级与类实例直通

**作为** 应用开发者
**我想要** @Observed 装饰类（无 @Track）的兼容观测形态与类实例在转换路径的行为确定
**以便** 迁移动态侧 @Observed 用法时行为可预期

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN @Observed 类不含 @Track 属性（兼容模式） THEN 降级形态为整对象单一 `__meta`（`makeMutableStateMeta(this, '__meta')`）+ 每属性 getter/setter（getter `conditionalAddRef()` 整对象级、setter !== 后 `__meta.fireChange()` + executeOnSubscribingWatches(propName)）（降级样本 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:240-320` ClassB_SingleMeta） | 正常 |
| AC-2.2 | WHEN 类实例（非字面量、非内置容器）传入 `makeV1Observed` THEN 原样返回（观测能力来自编译期降级骨架，不做运行时代理/包装）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:151-154`） | 边界 |
| AC-2.3 | WHEN @Observed 类实例被装饰变量持有 THEN `registerWatchForObservedObjectChanges` 经 `StateMgmtTool.isIWatchSubscriberRegister` 判定后向其注册属性级 watch 闭包（类实现 IObservedObject/ISubscribedWatches 接口）；`registerToObservedObject` 经 `ObservedObjectRegistry` 登记（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:125-130`、`:238-250`） | 正常 |
| AC-2.4 | WHEN `ObservedObjectRegistry.getOrRegister(observed)` 以 `__metaInterfaceV1_`/`__metaBuiltInV1_` 等标签注册 THEN ObservedType 分类为 INTERFACE_V1/BUILTIN_V1（DFX dump 可见观测类型与装饰器名映射）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/stateMgmtDFX.ts:397-427`、`:643-653`） | 正常 |

### US-3: 内置容器观测（转换包装与用户面容器）

**作为** 应用开发者
**我想要** Array/Map/Set/Date 的 V1 观测有两条确定通道：转换包装（装饰变量赋值自动）与用户面容器类（显式构造）
**以便** 集合数据变更驱动 UI 刷新且两种用法行为一致

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN V1 装饰变量工厂路径对 Array/Map/Set/Date 值执行 `makeV1Observed` THEN 按运行时类名经派发表包装为内部 `WrappedArray/WrappedMap/WrappedSet/WrappedDate`（allowDeep=false、isAPI=false、每次新实例不缓存）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:131-141`、`:147-165`） | 正常 |
| AC-3.2 | WHEN 内部 Wrapped* 以 V1 路径构造 THEN 键控 meta 标签前缀 `__metaBuiltInV1_`（经 `mkMutableKeyedStateMeta` 注册 ObservedObjectRegistry 时解析为 `__metaBuiltInV1Key_` 分类）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:214-234`） | 正常 |
| AC-3.3 | WHEN 应用直接构造 `ObservedArray<T>`（或 ObservedMap/ObservedSet/ObservedDate，@since 26.0.0 static） THEN 实例自带键控 meta（`'One-layer Observation' + 'ObservedArray'` 标签）+ SubscribedWatches，`length` 读取时 `addRef(OB_LENGTH)`、长度赋值变更时 `fireChangeBatch([OB_LENGTH, OB_ARRAY_ANY_KEY])` 并触发订阅 watch；`$_get(idx)` 记录 OB_LENGTH 与 String(idx) 双依赖（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:495-560`） | 正常 |
| AC-3.4 | WHEN 已观测值（ObservedBuiltIn/ObserveWrappedBase 实例或已代理对象）再次进入转换路径 THEN 原样返回（防重复包装）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:143-145`、`:152`） | 边界 |
| AC-3.5 | WHEN 需要从观测形态取回原始对象 THEN `UIUtils.getTarget` 解代理（InterfaceProxyHandler.target）与解包装（ObserveWrappedBase.getRaw）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:213-230`） | 正常 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 单元测试（代理行为） | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 代码走查（三态标签） | 见验证映射 VM-2 |
| AC-1.3 | R-3 | 已有实现补录 | 单元测试（addRef 计数） | 见验证映射 VM-1 |
| AC-1.4 | R-4 | 已有实现补录 | 单元测试（fireChange 计数） | 见验证映射 VM-1 |
| AC-1.5 | R-5 | 已有实现补录 | 代码走查（异常吞噬） | 见验证映射 VM-2 |
| AC-1.6 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.1 | R-7 | 已有实现补录 | 单元测试（兼容模式） | 见验证映射 VM-3 |
| AC-2.2 | R-8 | 已有实现补录 | 单元测试（原样返回） | 见验证映射 VM-3 |
| AC-2.3 | R-9 | 已有实现补录 | 单元测试（watch 触发） | 见验证映射 VM-3 |
| AC-2.4 | R-10 | 已有实现补录 | 代码走查（DFX 分类） | 见验证映射 VM-2 |
| AC-3.1 | R-11 | 已有实现补录 | 单元测试（包装行为） | 见验证映射 VM-4 |
| AC-3.2 | R-12 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-3.3 | R-13 | 已有实现补录 | 单元测试（容器通知） | 见验证映射 VM-4 |
| AC-3.4 | R-14 | 已有实现补录 | 单元测试（幂等转换） | 见验证映射 VM-4 |
| AC-3.5 | R-15 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | V1 装饰变量持接口对象字面量 | makeV1Observed 判定字面量后经 makeObservedProxyNoCheck 创建 reflect.Proxy（目标类全部接口 + JsonReplacer）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:151-163`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/stateMgmtTool.ts:98-103`） | 工厂调用点（makeState 等）统一走 makeV1Observed（07-02-08 Feat-01 R-5） | AC-1.1 |
| R-2 | 边界 | InterfaceProxyHandler 三态构造 | isAPI=false：单 meta（allowDeep=false 标签 `__metaInterfaceV1_`、true 标签 `__metaInterfaceMakeObserved_`）；isAPI=true：键控 meta `__metaInterfaceMakeObserved_`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:40-46`） | V1 路径（isAPI=false、allowDeep=false）整对象级观测；与 07-02-12 规格化的 API/V2 键控路径形成三态差异 | AC-1.2 |
| R-3 | 行为 | 代理 get 陷阱（渲染期） | 非函数值且 shouldAddRef（renderingComponent > 0）时：非 API 整对象 addRef；API 键控 addRef(varName)；返回值经 makeObservedEntrance 深浅转换（V1 原样）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:107-117`） | handler.shouldAddRef 为 OBSERVE.renderingComponent > 0（:58-60），不校验 renderId（V1 renderId 不传播，见 R-16 边界） | AC-1.3 |
| R-4 | 行为 | 代理 set 陷阱（值不等） | 目标 setter 执行后按路径 fireChange + executeOnSubscribingWatches(varName)；值相等不通知（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:133-151`） | getter 缺失或反射异常吞掉不通知 | AC-1.4 |
| R-5 | 边界 | 陷阱内反射调用异常 | console.log 记录后继续（不中断不抛错）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:123-130`、`:137-150`） | 现状实现即规格（无错误码通道） | AC-1.5 |
| R-6 | 行为 | 代理对象 JSON 序列化 | invoke 拦截 'jsonReplacer' 返回 toJSONObject()（%%get- 前缀遍历，skipSymbol 排除无 getter 属性）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:61-89`、`:152-157`） | toJSONObject 不触发 addRef（绕过 get 陷阱） | AC-1.6 |
| R-7 | 行为 | @Observed 兼容模式降级（无 @Track） | 整对象单 `__meta` + 每属性 getter（conditionalAddRef 整对象级）/setter（!== → fireChange + executeOnSubscribingWatches）（降级样本 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:240-320`） | 属性级精确追踪须 @Track（Feat-02） | AC-2.1 |
| R-8 | 边界 | 类实例进入 makeV1Observed | 原样返回（非字面量非内置容器不代理不包装）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:151-154`） | 观测能力来自编译期降级骨架；@ObservedV2 类实例同样原样返回（07-02-12 R-4 对照） | AC-2.2 |
| R-9 | 行为 | 装饰变量持有 @Observed 类实例 | registerWatchForObservedObjectChanges 注册属性级 watch；registerToObservedObject 登记 Registry（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:125-130`、`:238-250`） | 属性变更触发 @Watch 的通道（07-02-08 Feat-06 R-3） | AC-2.3 |
| R-10 | 行为 | Registry 以标签分类观测类型 | `__metaInterfaceV1_`→INTERFACE_V1、`__metaBuiltInV1_`→BUILTIN_V1、`__meta`→OBSERVED 等（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/stateMgmtDFX.ts:397-427`、`:497-519`） | ObservedTypeToDecoratorName 映射（:644-653）供 DFX dump | AC-2.4 |
| R-11 | 行为 | V1 转换包装内置容器 | 按类名派发表包装 Wrapped*（allowDeep=false、isAPI=false、每次新实例）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:131-141`、`:155-160`） | isAPI=true 才有 WeakMap 缓存（07-02-12 R-23 对照）；V1 不缓存 | AC-3.1 |
| R-12 | 行为 | Wrapped* V1 路径键控 meta 标签 | 前缀 `__metaBuiltInV1_`，Registry 解析键 `__metaBuiltInV1Key_`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:214-234`） | 集合通知模式（两档批次）归 07-02-12 R-17、R-18、R-19、R-20（共享实现） | AC-3.2 |
| R-13 | 行为 | 用户面 ObservedArray 等构造与变更 | 自带键控 meta（'One-layer Observation' 标签）；length 读 addRef(OB_LENGTH)、长度写 fireChangeBatch(LENGTH_AND_ANY_KEY)+watch；$_get 双依赖（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:495-560`） | ObservedMap(:1466)/ObservedSet(:1272)/ObservedDate(:1698) 同构；@since 26.0.0 static | AC-3.3 |
| R-14 | 边界 | 已观测值再次转换 | checkIfObservedBuintIn/已代理判定通过则原样返回（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:143-145`、`:152`） | 防重复包装（V1 路径无缓存故依赖该前置判定） | AC-3.4 |
| R-15 | 行为 | 解观测取原始对象 | UIUtils.getTarget：代理取 handler.target、Wrapped* 取 getRaw()（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:213-230`） | 非观测对象原样返回 | AC-3.5 |
| R-16 | 边界 | 接口代理的 setV1RenderId | 空实现——V1 renderId 不向代理传播，接口代理 get 陷阱依赖 shouldAddRef 全局判定（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:57`） | 与 07-02-12 R-9 同源差异；V1 相位下跨组件误依赖风险记入风险表 | AC-1.3 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-3、R-4 / AC-1.1、AC-1.3、AC-1.4 | 单元测试（Panda SDK） | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:429-494`（V1/V2 addRef 计数与 fireChange 计数：`classA.classB.propB1` 期望 2 次 addRef、整对象 fireChange 期望 1 次），经 `tests/Makefile:143-163` 运行 |
| VM-2 | R-2、R-5、R-6、R-10、R-12、R-15 / AC-1.2、AC-1.5、AC-1.6、AC-2.4、AC-3.2、AC-3.5 | 代码走查 | 三态标签（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:40-46`）、异常吞噬（:128-150）、jsonReplacer（:61-89）、DFX 分类（`stateMgmtDFX.ts:397-427`）、V1 键解析（`mutableStateMeta.ts:223-225`）、getTarget（`uiUtilsImpl.ts:213-230`） |
| VM-3 | R-7、R-8、R-9 / AC-2.1、AC-2.2、AC-2.3 | 单元测试（Panda SDK） | `uipluginObservedObject3.ts:411-427`（init/read/modify 兼容模式嵌套对象）与 `uipluginState.ts:241-243`（@Observed 属性变更触发 @Watch） |
| VM-4 | R-11、R-13、R-14 / AC-3.1、AC-3.3、AC-3.4 | 单元测试 + 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginUiUtils.ts`（转换包装行为表）+ `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:495-560` 容器通知模式走查；V2 侧同构用例佐证（07-02-12 VM-9） |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `Observed`（@Observed 装饰器） | Public（ArkTS 类装饰器契约，@kit ArkUI） | 无参数（装饰 class） | 编译期降级为 IObservedObject 骨架 | N/A | 标记 class 为 V1 可观察数据对象（@since 23 static，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:74-82`） | AC-2.1、AC-2.3 |
| `ObservedArray<T>` | Public（ArkTS 类契约，@kit ArkUI） | `constructor()`/`(first, ...rest)`/`(arrayLen, initializer)` | 一层观测数组 | N/A | 数组容器观测（@since 26.0.0 static，`interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:743-786`） | AC-3.3 |
| `ObservedMap<K,V>` | Public（ArkTS 类契约） | `constructor()` 等 | 一层观测 Map | N/A | Map 容器观测（@since 26.0.0 static，`interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:824-871`） | AC-3.3 |
| `ObservedSet<K>` | Public（ArkTS 类契约） | `constructor()` 等 | 一层观测 Set | N/A | Set 容器观测（@since 26.0.0 static，`interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:873-905`） | AC-3.3 |
| `ObservedDate` | Public（ArkTS 类契约） | `constructor()` 等 | 一层观测 Date | N/A | Date 容器观测（@since 26.0.0 static，`interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:795-822`） | AC-3.3 |
| `IObservedObject`（setV1RenderId） | Public（ArkTS 接口契约） | `renderId: RenderIdType` | void | N/A | V1 渲染身份标记（@since 23 static，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1091-1108`） | AC-2.3 |

> `InterfaceProxyHandler`、`StateMgmtTool.createProxy`、`uiUtils.makeV1Observed`、`UIUtilsImpl.getTarget`、内部 `Wrapped*` 为仓内运行时契约（公共 SDK 未声明），以仓内声明为准（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:27`、`tools/arkts/stateMgmtTool.ts:98`、`base/uiUtilsImpl.ts:147`、`:213`）。

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 装饰器] Observed**

| 属性 | 值 |
|------|-----|
| 函数签名 | `@Retention({policy: "SOURCE"}) export declare @interface Observed {}` |
| 返回值 | 编译期降级为 IObservedObject + IWatchSubscriberRegister 骨架（兼容模式单 meta；@Track 属性另见 Feat-02） |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:74-82`） |
| 错误码 | N/A（无运行时类装饰器函数，见兼容性声明） |
| 关联 AC | AC-2.1、AC-2.2、AC-2.3 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| 装饰目标 | class | 是 | 无 | 观测能力来自编译降级；类实例在运行时转换路径原样返回 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 兼容模式（无 @Track） | 整对象单 meta 骨架 | AC-2.1 |
| 2 | 实例传入 makeV1Observed | 原样返回 | AC-2.2 |
| 3 | 实例被装饰变量持有 | 属性级 watch + Registry 登记 | AC-2.3 |

**[ArkTS 类] ObservedArray<T>（其余容器同构）**

| 属性 | 值 |
|------|-----|
| 函数签名 | `export declare class ObservedArray<T> extends Array<T>`（三构造重载：无参/首元素可变参/长度+初始化器） |
| 返回值 | 一层观测数组实例（键控 meta + SubscribedWatches） |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:743-786`） |
| 错误码 | N/A |
| 关联 AC | AC-3.3 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| arrayLen | int | 初始化器重载必填 | 无 | ≥ 0 |
| initializer | `(index: int) => T` | 初始化器重载必填 | 无 | 每元素初始化回调 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 读取 length | addRef(OB_LENGTH) | AC-3.3 |
| 2 | 赋值 length（实际变更） | fireChangeBatch([OB_LENGTH, OB_ARRAY_ANY_KEY]) + watch | AC-3.3 |
| 3 | $_get(idx) 读取 | 双依赖记录（OB_LENGTH + String(idx)） | AC-3.3 |
| 4 | 集合变更操作（push/pop/…） | 批次通知（两档模式，与内部 Wrapped* 共享语义） | AC-3.3 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。观测元数据为运行时内存结构（序列化排除：@JSONStringifyIgnore 标注 meta 与 watch 字段，`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:496-504`）。
- **最低支持版本:** @Observed 静态范式 API 23（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:79`）；ObservedArray/Map/Set/Date `@since 26.0.0 static`（`interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:732-905`）。动态范式 @Observed API 7 起（07-02-02 基线对照）。
- **API 版本号策略:** 装饰器按静态范式标注；用户面容器类按 26.0.0 标注。
- **@Observed 实现通道差异（范式级）:** 动态侧 @Observed 为运行时类装饰器函数（ES6 Proxy 包装实例，SubscribableHandler 拦截）；静态侧**无运行时类装饰器**——能力来自 UIPlugin 编译降级骨架（接口样本 `uipluginObservedObject3.ts:58-141`），对象字面量走 InterfaceProxyHandler、内置容器走 Wrapped*。两端源码形态一致（@Observed class），行为语义对齐。
- **三态标签与 07-02-12 的关系:** InterfaceProxyHandler 的 V1/API/V2 三态（`__metaInterfaceV1_`/`__metaInterfaceMakeObserved_` 键控与非键控）中，API 与 V2 路径已在 07-02-12 Feat-01 R-21 规格化；本规格固化 V1 路径（整对象单 meta）。
- **V1 接口代理 renderId 不传播:** `setV1RenderId` 空实现（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:57`）——V1 相位下接口代理依赖 shouldAddRef 全局判定记录依赖（与类骨架的精确 renderId 匹配形成差异），记入风险表。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 编译降级优先 | 类实例观测能力只来自 UIPlugin 降级骨架；运行时转换只覆盖内置容器与对象字面量 | AC-2.2 |
| V1 整对象观测 | 接口代理与兼容模式类为整对象单 meta（非键控）；属性级精确须 @Track | AC-1.2、AC-2.1 |
| 转换幂等 | 已观测值不再包装；V1 转换不缓存（每次新实例） | AC-3.4 |
| 双轨容器 | 用户面 Observed*（可构造继承）与内部 Wrapped*（转换包装）并行，通知语义共享 | AC-3.1、AC-3.3 |
| Registry 簿记 | 全部观测对象经 ObservedObjectRegistry 分类登记（DFX 可观测） | AC-2.4 |
| 范式边界 | V2 数据对象（@ObservedV2/@Trace）归 07-02-12；@Track 属性级追踪归 Feat-02；互操作 @Track 双路径归 07-02-14 | 全局 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | V1 转换仅浅包装（无递归深转换）；非渲染期 get 陷阱零依赖记录开销 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:121-129`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:110` |
| 内存 | 代理与包装经 WeakMap/弱引用管理（API 路径缓存；V1 每次新实例依赖 GC）；meta 终结经 FinalizationRegistry | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:33-34`、`base/mutableStateMeta.ts:68-73` |
| 可靠性 | 转换幂等防重复包装；JSON 序列化经 jsonReplacer 稳定输出 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:143-145` |
| 可观测性 | ObservedType 分类（INTERFACE_V1/BUILTIN_V1/OBSERVED）与装饰器名映射支持 DFX dump | 走查 + dump 输出 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/stateMgmtDFX.ts:397-427`、`:643-653` |
| 可测试性 | uipluginObservedObject3（addRef/fireChange 计数）+ uipluginUiUtils（转换行为表）经 Panda SDK 链路回归 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:429-494` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 观测链路与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 观测行为不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 数据对象观测不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | 观测行为与字体缩放无关 | N/A |
| 深色模式 | 否 | 观测行为与深浅色模式无关 | N/A |
| 多窗口/分屏 | 否 | 观测由组件 build 驱动 | N/A |
| 多用户 | 否 | 观测元数据为应用进程内结构 | N/A |
| 版本升级 | 是 | @Observed 自 API 23 提供；ObservedArray/Map/Set/Date 容器类 API 26.0.0 起 | AC-3.3 |
| 生态兼容 | 是 | 与动态前端 @Observed 语义对齐（实现通道独立）；JSON 序列化经 jsonReplacer 保持互操作稳定 | AC-1.6 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（@Observed 通道与容器归本特性；@Track 属性级追踪归 Feat-02；V2/API 路径归 07-02-12；@ObjectLink 接收方归 07-02-08）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala InterfaceProxyHandler reflect Proxy __metaInterfaceV1_ whole object single meta get set traps"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "makeV1Observed shallow conversion object literal builtin container Wrapped class instance pass-through"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "ObservedArray ObservedMap ObservedSet ObservedDate one-layer observation LENGTH_AND_ANY_KEY"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "ObservedObjectRegistry ObservedType INTERFACE_V1 BUILTIN_V1 DFX classification"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:74-82`：@Observed 声明。
- `interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:741-905`：用户面容器类声明。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts`：接口代理实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts`：转换入口。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts`：用户面容器实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts`：降级样本与计数回归。
