# 特性规格

> Func-07-02-11-Feat-02 @Local/@Param/@ParamOnce/@Provider/@Consumer 组件状态输入输出：固化静态前端 V2 组件级装饰器的行为契约——@Local（本地状态：set 自动 autoProxyObject、resetOnReuse 转发 set 非静默）、@Param（外部输入不可变读：update 双门控 + StateUpdateLoop 延迟、resetOnReuse 立即写）、@Param @Once（一次性输入后本地可变 set）、@Provider（跨层级提供：viewV2 动态侧同步钩子 + set 经 ESValue.setProperty/runPendingJobs 驱动动态视图）、@Consumer（消费：无源本地 backing 回退 + rebindProviderOnReparent 复用重绑 + trackingDFXMeta.fireChange 失效通知）。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | @Local/@Param/@ParamOnce/@Provider/@Consumer 组件状态输入输出 |
| 特性编号 | Func-07-02-11-Feat-02 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 静态范式 API 23 起（`@since 23 static`）；resetOnReuse 族 `@since 23 static`（IDecoratedV2Variable） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 标准 |

V2 组件状态五装饰器定义组件的输入输出语义：@Local 为组件内部状态（本地 set 驱动 UI）；@Param 为外部输入（不可变读 + 父→子 update 延迟合并）；@Param @Once 为一次性初始化输入（之后本地可变）；@Provider/@Consumer 为 V2 跨层级双向同步（V2 注册表 providedVarsV2_，与 V1 @Provide/@Consume 的 providedVars_ 分离）。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLocal.ts`、`decoratorParam.ts`、`decoratorParamOnce.ts`、`decoratorProvider.ts`、`decoratorConsumer.ts`；SDK 声明 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:285-374`（五装饰器）。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的 V2 组件状态装饰器行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | @Local/@Param/@ParamOnce/@Provider/@Consumer 公共声明与行为 | 五装饰器语义矩阵，见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:285-374`、`decoratorImpl/decoratorLocal.ts:23-77` 等五文件 |
| ADDED | @Param.update 双门控延迟语义 | 值相等或 canUpdateStateVars 短路 + StateUpdateLoop 延迟，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorParam.ts:49-63` |
| ADDED | @Provider viewV2 动态侧同步钩子 | set 经 ESValue.setProperty + runPendingJobs，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProvider.ts:26`、`:67-70` |
| ADDED | @Consumer 本地回退与 rebindProviderOnReparent | 无源 backing 回退 + 复用重绑 + fireChange 通知，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsumer.ts:26-37`、`:77-111` |
| ADDED | V2 resetOnReuse 非静默语义 | Local/ParamOnce/Provider 转发 set；Param 立即写，见 `decoratorLocal.ts:65-67`、`decoratorParam.ts:65-76` 等五文件 |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:285-374` | @Local/@Param/@Once/@Event/@Provider/@Consumer 声明（@since 23 static） |
| 2 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:919-953` | ILocal/IParam/IParamOnce/IProvider/IConsumer 接口（可变/不可变/可更新形态） |
| 3 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLocal.ts` | @Local 全量实现 |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorParam.ts` | @Param 全量实现 |
| 5 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorParamOnce.ts` | @Param @Once 全量实现 |
| 6 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProvider.ts` | @Provider 全量实现 |
| 7 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsumer.ts` | @Consumer 全量实现 |
| 8 | 宿主源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:468-497` | `__addProvider__Internal`/`__findProvider__Internal`（V2 注册表） |

---

## 用户故事

### US-1: @Local 本地状态

**作为** 应用开发者
**我想要** @Local 变量的赋值观测安装与读取依赖记录确定
**以便** 组件内部状态可靠驱动 UI

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN @Local 构造 THEN 初始值动态对象走 `getV2ObservedObject` + `mkInteropV2DecoratorValue` 互操作值域，否则 mkDecoratorValue；并向初始值注册 ObservedObjectRegistry（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLocal.ts:25-36`） | 正常 |
| AC-1.2 | WHEN 对 @Local 赋新值（!==） THEN 新值经 `autoProxyObject` 观测安装（动态对象走互操作分支）、Registry 迁移、`backing_.setNoCheck` 写入（值域 fireChange 通知）——无 V1 式 watch 迁移/execWatchFuncs（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLocal.ts:49-63`） | 正常 |
| AC-1.3 | WHEN 渲染期读取 @Local THEN shouldAddRef 门控 + builtinContainersAddRefLength + selfTrack 二重依赖记录后返回值（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLocal.ts:38-47`） | 正常 |
| AC-1.4 | WHEN 复用组件重置 @Local（resetOnReuse(newValue)） THEN 直接转发 `set(newValue)`（触发值域 fireChange——**非静默**，与 V1 @State 静默语义不同）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLocal.ts:65-67`） | 边界 |
| AC-1.5 | WHEN @Local 变量删除 THEN 解除当前值 Registry 注册后走基类清理（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLocal.ts:69-76`） | 恢复 |

### US-2: @Param 与 @Param @Once 输入语义

**作为** 应用开发者
**我想要** @Param 的不可变读/延迟更新与 @Param @Once 的一次性可变语义确定
**以便** 父子数据流行为可预期

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN 父→子 `@Param.update(newValue)` 调用 THEN 值相等**或** `__getCanUpdateStateVars__Internal()` false 时直接返回；否则新值处理（autoProxyObject/互操作）后经 `StateUpdateLoop.add` 延迟执行「Registry 迁移 + backing_.setNoCheck 写入」（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorParam.ts:49-63`） | 正常 |
| AC-2.2 | WHEN 本地对 @Param 赋值（SDK 契约层面） THEN 实现无本地 set 方法（`IParamDecoratedVariable extends IDecoratedImmutableVariable + IDecoratedUpdatableVariable`——仅 get/update）（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:929-935`） | 边界 |
| AC-2.3 | WHEN 复用组件重置 @Param（resetOnReuse） THEN 值相等短路；否则**立即**执行 Registry 迁移 + setNoCheck 写入（不经 StateUpdateLoop 延迟、触发 fireChange 非静默）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorParam.ts:65-76`） | 边界 |
| AC-2.4 | WHEN 对 @Param @Once 本地 set 新值（!==） THEN 与 @Local set 同构（autoProxyObject + Registry 迁移 + setNoCheck）——一次性初始化后本地可变（`IParamOnceDecoratedVariable extends IDecoratedMutableVariable`）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorParamOnce.ts:49-63`、`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:937-944`） | 正常 |
| AC-2.5 | WHEN 复用组件重置 @Param @Once THEN 转发 set（非静默）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorParamOnce.ts:65-67`） | 边界 |

### US-3: @Provider/@Consumer 跨层级同步

**作为** 应用开发者
**我想要** V2 跨层级提供/消费的注册、回退与复用重绑行为确定
**以便** V2 数据流跨层级传递可靠

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN @Provider 构造 THEN 值域建立后经 `owningView.__addProvider__Internal(provideAlias, this)` 注册（V2 注册表 providedVarsV2_；无 allowOverride 参数——V2 覆盖语义为后注册覆盖）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProvider.ts:36`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:468-470`） | 正常 |
| AC-3.2 | WHEN @Provider set 新值且 viewV2 已安装（动态 V2 视图桥接） THEN 值写入后经 `ESValue.wrap(viewV2).setProperty(varName, 新值)` + 全局 `runPendingJobs()` 驱动动态侧同步（互操作通道，完整契约归 07-02-14）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProvider.ts:67-70`） | 边界 |
| AC-3.3 | WHEN @Consumer 构造 THEN 经 `owningView.__findProvider__Internal(provideAlias)` 沿 parent_ 链查找 V2 Provider（`__findProvider`/`__findProvidedVarV2__` 递归）；**无源时不抛错**——直接建本地 backing_（初始值注册 Registry）（与 V1 @Consume 三态回退不同）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsumer.ts:26-37`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:479-497`） | 正常 |
| AC-3.4 | WHEN 读取 @Consumer THEN 有源时 selfTrack 后直接代理 `sourceProvider_.get()`；无源走本地 backing_（二重依赖记录）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsumer.ts:39-52`） | 正常 |
| AC-3.5 | WHEN @Consumer set 新值 THEN 有源时 !== 判定后转发 `sourceProvider_.set`（双向）；无源走本地 set（autoProxyObject + Registry + setNoCheck）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsumer.ts:54-75`） | 正常 |
| AC-3.6 | WHEN 复用/重挂组件触发 `rebindProviderOnReparent()` THEN 重查父链（父链撕裂异常 catch 后降级本地路径）；新源 !== 旧源时换绑；无源且无 backing 补建本地值域；换绑后 `trackingDFXMeta.fireChange()` 通知订阅方重读（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsumer.ts:77-111`） | 恢复 |
| AC-3.7 | WHEN 复用组件重置 @Consumer（resetOnReuse） THEN 先 rebindProviderOnReparent；有源直接返回（源即真值）；无源走本地 set（非静默）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsumer.ts:113-130`） | 边界 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 单元测试（观测安装） | 见验证映射 VM-2 |
| AC-1.3 | R-3 | 已有实现补录 | 单元测试（addRef 计数） | 见验证映射 VM-2 |
| AC-1.4 | R-4 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-1.5 | R-5 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-2.1 | R-6 | 已有实现补录 | 单元测试（延迟路径） | 见验证映射 VM-2 |
| AC-2.2 | R-7 | 已有实现补录 | SDK 走查 | 见验证映射 VM-4 |
| AC-2.3 | R-8 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-2.4 | R-9 | 已有实现补录 | 单元测试 | 见验证映射 VM-2 |
| AC-2.5 | R-4 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-3.1 | R-10 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-3.2 | R-11 | 已有实现补录 | 代码走查 | 见验证映射 VM-5 |
| AC-3.3 | R-12 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-3.4 | R-13 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-3.5 | R-13 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-3.6 | R-14 | 已有实现补录 | 代码走查 + 设备走查 | 见验证映射 VM-3 |
| AC-3.7 | R-15 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | @Local/@Param/@ParamOnce/@Provider 构造 | 动态 V2 对象走 getV2ObservedObject + mkInteropV2DecoratorValue；否则 mkDecoratorValue；registerToObservedObject 登记（五文件构造器同构，`decoratorLocal.ts:25-36` 代表） | 完整互操作契约归 07-02-14 | AC-1.1 |
| R-2 | 行为 | @Local set（!==） | autoProxyObject 观测安装 + Registry 迁移 + setNoCheck 写入（值域 fireChange）；无 V1 watch 迁移（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLocal.ts:49-63`） | 值相等直接返回 | AC-1.2 |
| R-3 | 行为 | V2 get 依赖记录 | shouldAddRef + builtinContainersAddRefLength + selfTrack（LENGTH 键二重记录；V1 对照为 ANY_KEY 三重）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLocal.ts:38-47`） | @Consumer 有源路径仅 selfTrack + 代理源 get | AC-1.3 |
| R-4 | 边界 | V2 resetOnReuse 非静默 | Local/ParamOnce/Provider 转发 set（触发 fireChange）；与 V1 全族静默（07-02-08）体系级差异（`decoratorLocal.ts:65-67`、`decoratorParamOnce.ts:65-67`、`decoratorProvider.ts:74-76`） | 复用重置对 UI 可见（V2 复用语义要求重渲染） | AC-1.4、AC-2.5 |
| R-5 | 恢复 | V2 变量删除 | 解除 Registry 注册后基类清理（五文件同构，`decoratorLocal.ts:69-76` 代表） | 无 V1 watch 清理项 | AC-1.5 |
| R-6 | 行为 | @Param.update | 值相等或 canUpdateStateVars false 短路；否则 StateUpdateLoop.add 延迟「Registry 迁移 + setNoCheck」（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorParam.ts:49-63`） | syncMode=true 时同步执行（Feat-01 R-4） | AC-2.1 |
| R-7 | 边界 | @Param 本地写 | 接口契约无 set（IDecoratedImmutableVariable + IDecoratedUpdatableVariable）；实现类无 set 方法（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:929-935`、`decoratorParam.ts`） | 只读 + update 双形态 | AC-2.2 |
| R-8 | 边界 | @Param resetOnReuse | 值相等短路；立即迁移+写入（不延迟、非静默）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorParam.ts:65-76`） | 与 update 的差异：立即性 | AC-2.3 |
| R-9 | 行为 | @Param @Once 本地 set | 与 @Local set 同构（一次性后本地可变）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorParamOnce.ts:49-63`） | IParamOnceDecoratedVariable extends IDecoratedMutableVariable | AC-2.4 |
| R-10 | 行为 | @Provider 注册 | `__addProvider__Internal(alias, this)` 入 V2 注册表（providedVarsV2_ Map set——后注册覆盖，无 allowOverride/异常）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProvider.ts:36`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:468-470`） | 与 V1 @Provide 双键注册/ReferenceError 差异 | AC-3.1 |
| R-11 | 边界 | @Provider viewV2 同步钩子 | set 后 ESValue.setProperty(varName, 值) + runPendingJobs()（动态 V2 视图桥接）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProvider.ts:26`、`:67-70`） | viewV2 由互操作桥安装（07-02-14） | AC-3.2 |
| R-12 | 行为 | @Consumer 构造 | `__findProvider__Internal`（V2 递归查找：`__findProvidedVarV2__` 沿 parent_）命中即代理；**无源建本地 backing 不抛错**（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsumer.ts:26-37`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:487-497`） | 与 V1 @Consume 差异：无 defaultValue 选项、无构造 Error | AC-3.3 |
| R-13 | 行为 | @Consumer get/set | 有源：selfTrack + 代理源 get；set 转发源（!== 判定）。无源：本地 backing 二重记录/本地 set（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsumer.ts:39-75`） | 无源路径 set 的 autoProxyObject 仅普通对象（无互操作分支） | AC-3.4、AC-3.5 |
| R-14 | 恢复 | rebindProviderOnReparent | 重查父链（异常 catch 降级本地）；换绑（新源 !== 旧源）；无源无 backing 补建；trackingDFXMeta.fireChange() 通知（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsumer.ts:77-111`） | 父链撕裂场景注释 :86-93；fireChange 使订阅 memo 失效重读 | AC-3.6 |
| R-15 | 行为 | @Consumer resetOnReuse | 先 rebind；有源返回（源即真值）；无源本地 set（非静默）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorConsumer.ts:113-130`） | 换绑后不迁移本地值（源优先） | AC-3.7 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-5、R-10、R-12、R-13 / AC-1.1、AC-1.5、AC-3.1、AC-3.3、AC-3.4、AC-3.5 | 代码走查 | 五文件构造/get/set/删除全量走查（`decoratorLocal.ts:23-77` 等）+ 宿主注册/查找（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:468-497`） |
| VM-2 | R-2、R-3、R-6、R-9 / AC-1.2、AC-1.3、AC-2.1、AC-2.4 | 单元测试（Panda SDK） | autoProxyObject 观测安装与 addRef 计数（`tests/uipluginUiUtils.ts`、`tests/uipluginObservedObject3.ts:448-457` V2 相位佐证）；延迟路径经存储系列佐证（`tests/Makefile:143-163`） |
| VM-3 | R-4、R-8、R-14、R-15 / AC-1.4、AC-2.3、AC-2.5、AC-3.6、AC-3.7 | 代码走查 + 设备走查 | resetOnReuse 非静默与 rebind 路径（含 @Param @Once resetOnReuse 转发 set）；复用联动用例归 07-03-07 域承接 |
| VM-4 | R-7 / AC-2.2 | SDK 走查 | `decorator.static.d.ets:929-935` 接口族无 set 确认 |
| VM-5 | R-11 / AC-3.2 | 代码走查 | `decoratorProvider.ts:67-70` viewV2 钩子（消费方为互操作桥，07-02-14 域用例承接） |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `@interface Local {}` | Public（ArkTS 属性装饰器契约，@kit ArkUI） | 无参数 | 编译期降级为 makeLocal/makeStaticLocal | N/A | 组件内部状态（@since 23 static，`decorator.static.d.ets:285-295`） | AC-1.1、AC-1.2、AC-1.3、AC-1.4 |
| `@interface Param {}` | Public（ArkTS 属性装饰器契约） | 无参数 | 编译期降级为 makeParam | N/A | 外部输入（不可变读+update）（@since 23 static，`:297-307`） | AC-2.1、AC-2.2、AC-2.3 |
| `@interface Once {}`（配合 @Param） | Public（ArkTS 属性装饰器契约） | 无参数 | 降级为 makeParamOnce | N/A | 一次性初始化（@since 23 static，`:309-318`） | AC-2.4、AC-2.5 |
| `@interface Event {}` | Public（ArkTS 方法装饰器契约） | 无参数 | 编译期回调标记 | N/A | 子组件回调约定（@since 23 static，`:320-330`；行为由编译产物约定，运行时无独立类） | 全局 |
| `@interface Provider { alias: string = ""; }` | Public（ArkTS 属性装饰器契约） | alias | 降级为 makeProvider | N/A | V2 跨层级提供（@since 23 static，`:332-353`） | AC-3.1、AC-3.2 |
| `@interface Consumer { alias: string = ""; }` | Public（ArkTS 属性装饰器契约） | alias | 降级为 makeConsumer | N/A | V2 跨层级消费（@since 23 static，`:355-374`） | AC-3.3、AC-3.4、AC-3.5、AC-3.6、AC-3.7 |
| `ILocalDecoratedVariable`/`IParamDecoratedVariable`/`IParamOnceDecoratedVariable`/`IProviderDecoratedVariable`/`IConsumerDecoratedVariable` 接口族 | Public（ArkTS 接口契约） | — | — | N/A | 变量契约（@since 23 static，`:919-953`、`:1551-1584`） | 全局 |

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 装饰器] Local / Param / Once**

| 属性 | 值 |
|------|-----|
| 函数签名 | `@Retention({policy: "SOURCE"}) export declare @interface Local {}`（Param/Once 同构） |
| 返回值 | 编译期降级（Local→makeLocal/makeStaticLocal；Param→makeParam；Param+Once→makeParamOnce） |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:285-318`） |
| 错误码 | N/A |
| 关联 AC | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5、AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| 装饰目标 | 组件属性 | 是 | 无 | @Param 无本地 set；@Param @Once 一次性后可变 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | @Local set 不等值 | 观测安装 + 写入 + fireChange | AC-1.2 |
| 2 | @Param.update（门控通过） | 延迟写入 | AC-2.1 |
| 3 | @Param 本地赋值 | 契约不支持（无 set） | AC-2.2 |
| 4 | @Param @Once set | 本地可变 | AC-2.4 |
| 5 | resetOnReuse | 非静默（set 转发/立即写） | AC-1.4、AC-2.3 |

**[ArkTS 装饰器] Provider / Consumer**

| 属性 | 值 |
|------|-----|
| 函数签名 | `@Retention({policy: "SOURCE"}) export declare @interface Provider { alias: string = ""; }`（Consumer 同构） |
| 返回值 | 编译期降级（makeProvider/makeConsumer） |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:332-374`） |
| 错误码 | N/A（Consumer 无源不抛错——本地回退） |
| 关联 AC | AC-3.1、AC-3.2、AC-3.3、AC-3.4、AC-3.5、AC-3.6、AC-3.7 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| alias | string | 否 | "" | V2 注册键；空串回退 varName |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | Provider 注册 | V2 map set（后注册覆盖） | AC-3.1 |
| 2 | Provider set 且 viewV2 | 动态侧同步 | AC-3.2 |
| 3 | Consumer 无源 | 本地 backing 回退 | AC-3.3 |
| 4 | Consumer set | 有源转发/无源本地 | AC-3.5 |
| 5 | 复用重挂 | rebind + fireChange 通知 | AC-3.6 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** 五装饰器 `@since 23 static`（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:291`、`:303`、`:315`、`:339`、`:363`）。动态范式 @Local/@Param/@Once/@Event/@Provider/@Consumer API 12 起（07-02-04 基线对照）。
- **API 版本号策略:** 按静态范式标注。
- **与动态前端（07-02-04）的语义对齐:** 五装饰器输入输出语义一致；实现差异——动态侧为 PUV2ViewBase 参数化框架（@Param/@Once/@Event 装饰器在 ViewV2 层装配），静态侧为独立装饰变量类 + BackingValue。
- **与 V1 的语义差异:** @Consumer 无源本地回退（V1 @Consume 三态：错误/默认值 fake）；@Provider 后注册覆盖（V1 allowOverride + ReferenceError）；resetOnReuse 非静默（V1 全族静默）；@Param @Once 替代 V1 @Prop 的本地可变语义。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 值域复用 V1 | BackingValue 元数据同源（fireChange 链共享） | AC-1.2 |
| 无 watch 通道 | V2 依赖记录靠值域/引擎（无 V1 闭包） | AC-1.2、AC-1.3 |
| 输入输出形态封闭 | @Param 不可变 + update；@Param @Once 一次性可变 | AC-2.2、AC-2.4 |
| V2 注册表独立 | providedVarsV2_ 与 V1 providedVars_ 分离（查找方法分族） | AC-3.1、AC-3.3 |
| 复用非静默 + 重绑 | resetOnReuse 触发通知；Consumer rebind 失效传播 | AC-1.4、AC-3.6 |
| 互操作边界 | viewV2 钩子/互操作值域归 07-02-14 | AC-3.2 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | set 路径零 watch 迁移开销（对照 V1）；@Param update 延迟合并 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLocal.ts:49-63` |
| 内存 | Registry 簿记随值迁移/删除清理 | 代码走查 | `decoratorLocal.ts:60`、`:69-76` |
| 可靠性 | rebind 异常降级本地路径（父链撕裂容错） | 代码走查 | `decoratorConsumer.ts:85-93` |
| 可观测性 | get/set/update 触发 StateMgmtDFX.functionTrace（'Local'/'Param'/'Consumer' 前缀） | 代码走查 | `decoratorParam.ts:39`、`:51` |
| 可测试性 | uiplugin 系列（Panda SDK 链路）覆盖核心路径；复用路径归 07-03-07 域 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/Makefile:143-163` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 输入输出语义与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 同步行为不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 装饰变量不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | 输入输出语义与字体缩放无关 | N/A |
| 深色模式 | 否 | 输入输出语义与深浅色模式无关 | N/A |
| 多窗口/分屏 | 否 | 输入输出由组件树驱动 | N/A |
| 多用户 | 否 | 进程内结构 | N/A |
| 版本升级 | 是 | 五装饰器自 API 23 提供；V1→V2 迁移指引（@Consume 默认值→@Consumer 本地初始值） | AC-3.3 |
| 生态兼容 | 是 | 与动态前端 V2 语义对齐（范式差异显式记录） | 全局 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（五装饰器归本特性；@Monitor/@SyncMonitor 归 Feat-03；@Computed 归 Feat-04；@ObservedV2/@Trace 归 07-02-12；互操作归 07-02-14）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala LocalDecoratedVariable autoProxyObject set mkInteropV2DecoratorValue"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "ParamDecoratedVariable update canUpdateStateVars StateUpdateLoop ParamOnce local set"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "ProviderDecoratedVariable viewV2 ESValue setProperty runPendingJobs Consumer rebindProviderOnReparent"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:285-374`：五装饰器声明。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLocal.ts` 等五文件：全量实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:468-497`：V2 注册表。
