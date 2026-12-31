# 特性规格

> Func-07-02-14-Feat-04 跨前端状态代理：固化静态/动态前端状态变量代理互转的行为契约——`getCompatibleState`（静态 V1 变量 → 动态 ObservedPropertyPU 代理：四态源收敛 + createStateVariable 惰性建代理 + setProxy/setProxyValue 双向）、`createCompatibleStaticState`（动态状态 → 静态 ProvideDecoratedVariable 代理：getProxy 判幂等 + updateSetValueCallback 反向闭包）、`enableCompatibleObservedV2ForStatic/StaticMeta`（V2 对象观测桥：三闭包 create/record/update + runPendingJobs 驱动）、`enableCompatibleObservedV2ForDynamic`（反向：静态观测对象安装动态 watch 钩子）、`staticStateBindObservedObject`（@Track 双路径三闭包装订）与 `InteropDecoratorBackingValue`/`InteropV2DecoratorBackingValue` 值域通道、`InteropTransferBinding`/`InteropTransferMutableBinding` 值代理。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | 跨前端状态代理 |
| 特性编号 | Func-07-02-14-Feat-04 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 引擎内部机制（不暴露公共 API） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 高 |

状态代理实现跨前端状态变量的双向可见：静态→动态（`getCompatibleState`：State/Provide/Prop/PropRef 四态建动态代理；Link/Consume 先收敛真实源）；动态→静态（`createCompatibleStaticState`：动态值包装为静态 ProvideDecoratedVariable 代理）；V2 对象观测桥（`enableCompatibleObservedV2ForStatic/StaticMeta` 三闭包 + `enableCompatibleObservedV2ForDynamic` 反向钩子 + 循环防护 visited 集合）；@Track 双路径（`staticStateBindObservedObject` 三闭包 → InteropDecoratorBackingValue 的 per-property 静态 meta）。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:248-326`、`:1280-1416` 与 `stateManagement/interop/interopBackingValue.ts`、`interopBinding.ts`。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的跨前端状态代理行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | getCompatibleState 四态代理 | State/Provide/Prop/PropRef 建动态代理 + Link/Consume 源收敛，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:248-326` |
| ADDED | createCompatibleStaticState 反向代理 | 动态值 → 静态 Provide 代理（幂等 getProxy），见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1271-1307` |
| ADDED | V2 对象观测桥四向 | enableCompatibleObservedV2ForStatic/StaticMeta/Dynamic + staticStateBindObservedObject，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1309-1407` |
| ADDED | 互操作值域与值代理 | InteropDecoratorBackingValue/InteropV2DecoratorBackingValue/InteropTransferBinding 族，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBackingValue.ts:6-69`、`interopBinding.ts:5-58` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:244-326` | getCompatibleState 与 StateUnion 类型 |
| 2 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1271-1307` | createCompatibleStaticState |
| 3 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1309-1389` | V2 观测桥三向 |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1391-1407` | staticStateBindObservedObject |
| 5 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBackingValue.ts` | 互操作值域双类 |
| 6 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBinding.ts` | 值代理双类 |
| 7 | 关联规格 | 07-02-08（V1 装饰变量互操作分支）、07-02-11（V2 viewV2 钩子）、07-02-12（R-25 边界互指） | 消费侧已规格化边界 |

---

## 用户故事

### US-1: V1 状态双向代理

**作为** 引擎开发者
**我想要** 静态 V1 变量与动态状态的代理互转行为确定
**以便** 混合范式状态传递可靠

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN `getCompatibleState(staticState)` 调用且源为 Link/Consume THEN 先收敛真实源（getSource()）；再按四态（State/Provide/Prop/PropRef）处理——任一态的 getProxy 为空时经全局 `createStateVariable`（参数：源变量、当前值、setSource 闭包）建动态 ObservedPropertyPU 代理并 setProxy/setProxyValue 安装；返回已建代理（幂等复用）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:248-326`） | 正常 |
| AC-1.2 | WHEN `createCompatibleStaticState(dynamicValue)` 调用（动态侧经 registerCreateCompatibleStaticState 回调） THEN 动态值 getProxy 判定：空时建 `ProvideDecoratedVariable`（"proxy" 别名、makeV1Observed 包装初值、setProxy/setProxyValue/updateSetValueCallback 三向安装——动态 set 反向驱动静态源）；已有代理直接复用返回（幂等）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1280-1307`） | 正常 |
| AC-1.3 | WHEN 静态值变更（代理已建） THEN setProxyValue 闭包经 `proxy.invokeMethod('set', value)` 驱动动态代理 set；动态侧变更经 setSource/updateSetValueCallback 闭包回写静态源（双向闭环）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:273-281`、`:1302-1310`） | 正常 |

### US-2: V2 对象观测桥

**作为** 引擎开发者
**我想要** V2 观测对象的跨前端观测通道行为确定
**以便** 混合范式的 V2 数据对象变更互相可见

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN `enableCompatibleObservedV2ForStatic(value)` 调用 THEN 经全局同名函数安装三闭包：createStaticState（引擎 MutableState&lt;int32&gt;）/recordStaticState（value.value 读取记录依赖）/updateStaticState（value++ + `runPendingJobs()` 驱动动态侧刷新）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1309-1326`） | 正常 |
| AC-2.2 | WHEN `enableCompatibleObservedV2ForStaticMeta(value)` 调用（InteropV2DecoratorBackingValue 值域安装） THEN 三闭包为 meta 形态：createStaticState（makeMutableStateMeta）/record（addRef）/update（`applyTaskDelayMutableStateChange(() => fireChange())` 延迟变更）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1328-1344`、`interop/interopBackingValue.ts:59-69`） | 正常 |
| AC-2.3 | WHEN `enableCompatibleObservedV2ForDynamic(value)` 调用 THEN 对静态观测对象（IObservedObject）递归（visited 集合防循环）为每个 MutableStateMeta 经 `createDynamicCompatibleStateMeta`（动态侧 createCompatibleStateMetaForStaticObservedV2 全局函数产 addRef/fireChange 对）安装 `registerDynamicHookFunc`（enableDynamicCompatible 通道）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1346-1389`） | 正常 |
| AC-2.4 | WHEN 动态侧 createDynamicCompatibleStateMeta 全局函数缺失 THEN 抛 Error（'fail to find compatible func for create dynamic state meta'）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1355-1359`） | 异常 |

### US-3: @Track 双路径与值代理

**作为** 引擎开发者
**我想要** V1 观测对象的 @Track 双路径与 Binding 值代理行为确定
**以便** 属性级追踪与值传递跨前端完整

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN `staticStateBindObservedObject(value, onPropertyChange, onTrackPropertyRead, onTrackPropertyChange)` 调用 THEN 经全局同名函数在动态观测对象上订装三闭包（整体变更回调 + 属性读/写回调）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1391-1407`） | 正常 |
| AC-3.2 | WHEN `InteropDecoratorBackingValue` 构造/set/setNoCheck 触及动态观测对象 THEN 三闭包绑定：onTrackPropertyRead 惰性建 per-property 静态 meta（makeMutableStateMeta）并 addRef；onTrackPropertyChange 触发该 meta fireChange；fireChange 闭包经 BackingValue.fireChange 通知（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBackingValue.ts:6-57`） | 正常 |
| AC-3.3 | WHEN `InteropTransferBinding/InteropTransferMutableBinding` 包装动态 Binding THEN value getter 经 dynamicBinding.getProperty('value')（附加 interopState 依赖记录）；Mutable 变体 setter 经 setProperty('value') 回写动态（父类 getter/setter 占位抛 'not implemented'——强制走代理路径）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBinding.ts:5-58`） | 正常 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 代码走查 + 互操作桩 | 见验证映射 VM-1 |
| AC-2.1 | R-4 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.2 | R-5 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.3 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.4 | R-7 | 已有实现补录 | 代码走查（异常路径） | 见验证映射 VM-2 |
| AC-3.1 | R-8 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-3.2 | R-8 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-3.3 | R-9 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | getCompatibleState | Link/Consume 收敛真实源（:259-266）；四态（State/Provide/Prop/PropRef）getProxy 空时 createStateVariable 建代理 + setProxy/setProxyValue；幂等复用（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:248-326`） | StateUnion 四类型（:249）；消费方为动态侧组件参数（KB） | AC-1.1 |
| R-2 | 行为 | createCompatibleStaticState | getProxy 空时建 ProvideDecoratedVariable（"proxy" 别名 + makeV1Observed + 三向闭包安装）；已有复用（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1280-1307`） | 经 registerCreateCompatibleStaticState 装配（:1280-1287） | AC-1.2 |
| R-3 | 行为 | 双向闭环 | 静态 set → setProxyValue → 动态 proxy.set；动态 set → updateSetValueCallback/setSource → 静态源 set（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:273-281`、`:1302-1310`） | 值同步闭环（通知链各自侧完成） | AC-1.3 |
| R-4 | 行为 | enableCompatibleObservedV2ForStatic | 三闭包（引擎 MutableState 形态：create/record.value/update++ + runPendingJobs）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1309-1326`） | 消费方为互操作桥（KB enableCompatibleObservedV2ForStatic） | AC-2.1 |
| R-5 | 行为 | enableCompatibleObservedV2ForStaticMeta | meta 形态三闭包（makeMutableStateMeta/addRef/applyTaskDelay fireChange）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1328-1344`） | InteropV2DecoratorBackingValue 构造/set 装订（interopBackingValue.ts:59-69） | AC-2.2 |
| R-6 | 行为 | enableCompatibleObservedV2ForDynamic | 递归（visited 防循环）为每个 meta 安装 dynamic hook（createDynamicCompatibleStateMeta 产 addRef/fireChange 对 + registerDynamicHookFunc）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1346-1389`） | enableDynamicCompatible 通道（MutableStateMeta.registerDynamicHookFunc，07-02-12 同源） | AC-2.3 |
| R-7 | 异常 | 动态 meta 全局函数缺失 | 抛 Error（fail to find compatible func）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1355-1359`） | 装配期快速失败 | AC-2.4 |
| R-8 | 行为 | @Track 双路径 | staticStateBindObservedObject 三闭包装订；InteropDecoratorBackingValue 的 per-property 静态 meta（onTrackPropertyRead 惰性建 + addRef；onTrackPropertyChange fireChange）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1391-1407`、`interop/interopBackingValue.ts:6-57`） | 07-02-12 R-25 边界互指收口 | AC-3.1、AC-3.2 |
| R-9 | 行为 | Binding 值代理 | InteropTransferBinding 族 value getter/setter 经 dynamicBinding 属性代理（interopState 附加依赖）；父类占位抛 'not implemented' 强制代理路径（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBinding.ts:5-58`） | 消费方为 Builder 参数代理（Feat-05） | AC-3.3 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-3 / AC-1.1、AC-1.2、AC-1.3 | 代码走查 + 互操作桩 | `interop.ets:248-326`、`:1280-1316` 全量；`mock/interop.ts` 桩佐证代理闭环 |
| VM-2 | R-4、R-5、R-6、R-7 / AC-2.1、AC-2.2、AC-2.3、AC-2.4 | 代码走查 | `interop.ets:1309-1389` 三向闭包与递归防护 |
| VM-3 | R-8、R-9 / AC-3.1、AC-3.2、AC-3.3 | 代码走查 | `interop.ets:1391-1407` + `interopBackingValue.ts`/`interopBinding.ts` 全量 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| 无公共 API | — | — | — | — | 状态代理为引擎内部机制；getCompatibleState/createCompatibleStaticState/enableCompatibleObservedV2*/staticStateBindObservedObject/Interop* 值域与代理类均为仓内契约 | 全部 |

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[仓内运行时] getCompatibleState**

| 属性 | 值 |
|------|-----|
| 函数签名 | `getCompatibleState<T>(staticState: IDecoratedV1Variable<T>): ESValue;` |
| 返回值 | ESValue — 动态侧 ObservedPropertyPU 代理 |
| 开放范围 | InnerApi（`interop.ets:248`） |
| 错误码 | N/A（全局缺失抛 Error） |
| 关联 AC | AC-1.1、AC-1.3 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| staticState | IDecoratedV1Variable&lt;T&gt; | 是 | 无 | 四态（Link/Consume 自动收敛源） |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 首次调用 | createStateVariable 建代理 | AC-1.1 |
| 2 | 重复调用 | 幂等复用 | AC-1.1 |
| 3 | 静态值变更 | setProxyValue 驱动动态 | AC-1.3 |

**[仓内运行时] enableCompatibleObservedV2ForStaticMeta**

| 属性 | 值 |
|------|-----|
| 函数签名 | `enableCompatibleObservedV2ForStaticMeta<T>(value: T): T;` |
| 返回值 | T（原值透传） |
| 开放范围 | InnerApi（`interop.ets:1328`） |
| 错误码 | N/A |
| 关联 AC | AC-2.2 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| value | T（动态 V2 对象） | 是 | 无 | 三闭包安装后动态读写驱动静态 meta |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 动态侧读取属性 | record（meta.addRef） | AC-2.2 |
| 2 | 动态侧写属性 | update（延迟 fireChange） | AC-2.2 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** 引擎内部机制（无公共 API）。
- **API 版本号策略:** 仓内契约。
- **与消费侧规格的互指收口:** 07-02-08（V1 装饰变量 isDynamicObject 分支/setProxyValue 回调）、07-02-11（@Provider viewV2 钩子）、07-02-12（R-25 enableCompatibleObservedV2ForStaticMeta 边界）均已声明「完整契约归 07-02-14」——本规格即该收口。
- **V1/V2 代理形态差异:** V1 代理走 createStateVariable/ObservedPropertyPU（属性包装范式对齐动态 V1）；V2 对象桥走 meta 三闭包（元数据范式对齐静态 V2）——两套通道与各自范式对齐。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 幂等代理 | getProxy 判定防重复建代理 | AC-1.1、AC-1.2 |
| 源收敛 | Link/Consume 代理其真实源 | AC-1.1 |
| 双向闭环 | setProxyValue 与 setSource 对称安装 | AC-1.3 |
| 三闭包协议 | V2 桥 create/record/update 固定形态 | AC-2.1、AC-2.2 |
| 递归防护 | visited 集合防循环 | AC-2.3 |
| @Track 边界收口 | staticStateBindObservedObject 三闭包（07-02-12 互指） | AC-3.1、AC-3.2 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 代理惰性建立（getProxy 判定）；per-property meta 惰性 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:272-283` |
| 内存 | 代理弱持有（ESValue 引用语义）；visited 集合限单次递归 | 代码走查 | `interop.ets:1370-1375` |
| 可靠性 | 延迟变更（applyTaskDelayMutableStateChange）防渲染期变更冲突 | 代码走查 | `interop.ets:1339` |
| 可观测性 | StateMgmtDFX.functionTrace 入口 | 代码走查 | `interop.ets:126` |
| 可测试性 | mock/interop.ts + mock/interopStorageV2.ts 桩 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/mock/` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 代理机制与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 代理行为不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 状态代理不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | 代理机制与字体缩放无关 | N/A |
| 深色模式 | 否 | 代理机制与深浅色模式无关 | N/A |
| 多窗口/分屏 | 否 | 进程内代理 | N/A |
| 多用户 | 否 | 进程内结构 | N/A |
| 版本升级 | 是 | 引擎内部机制随版本演进 | 全局 |
| 生态兼容 | 是 | 动态/静态状态互转的完整代理体系 | 全局 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（状态代理与观测桥归本特性；组件互嵌归 Feat-03；Builder 归 Feat-05；基座归 Feat-01）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala getCompatibleState createStateVariable setProxy setProxyValue Link Consume source collapse four states"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "createCompatibleStaticState ProvideDecoratedVariable proxy updateSetValueCallback idempotent getProxy"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "enableCompatibleObservedV2ForStaticMeta three closures applyTaskDelayMutableStateChange registerDynamicHookFunc visited recursion"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "staticStateBindObservedObject onTrackPropertyRead onTrackPropertyChange InteropDecoratorBackingValue per-property meta"
```

**关键文档：**

- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:248-326`：V1 双向代理。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1271-1407`：V2 观测桥与 @Track 双路径。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBackingValue.ts`：互操作值域。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBinding.ts`：值代理。
