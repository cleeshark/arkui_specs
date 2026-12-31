# 特性规格

> Func-07-03-07-Feat-01 静态自定义组件基类与状态初始化：固化静态前端自定义组件状态相关基线的行为契约——`BaseCustomComponent`（extends ExtendableComponent + OptionsCallback：构造初始化链 `__updateStruct(initializers)`、生命周期回调接入 aboutToAppear/aboutToDisappear（executedAboutToDisappear 单次保护）/aboutToReuse（initializers 重放）/aboutToRecycle/onAttach/onDetach、复用触发链 fireAboutToReuse/fireAboutToRecycle、状态变量注册 `__registerStateVariables__Internal`）、`CustomComponentV2` 仅标记基类（无 V2 观测追踪——观测由各装饰变量独立安装）、Builder 参数状态代理消费（registerMakeBuilderParameterStaticProxy）。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | 静态自定义组件基类与状态初始化 |
| 特性编号 | Func-07-03-07-Feat-01 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 静态范式基类随框架整体交付（生命周期 SDK 契约见 Feat-02） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 高 |

静态自定义组件基线：`BaseCustomComponent<T_Options>`（`component/customComponent.ets:765`）extends ExtendableComponent + OptionsCallback——承载构造初始化（initializers 回调链 `__updateStruct`）、生命周期回调（组件实例转发）、复用触发（fireAboutToReuse/fireAboutToRecycle）；`CustomComponentV2`（`:910`）仅是标记基类（@ComponentV2 语义基座——无类级 V2 观测追踪，观测能力由各 @Local/@Param 等装饰变量独立安装）。声明契约（@Component/@ComponentV2 装饰器）归 07-03-01；复用池归 Feat-03；V2 生命周期装饰器归 Feat-02。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态自定义组件状态基线固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | BaseCustomComponent 基类行为 | 构造初始化链/生命周期/复用触发，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:765-1035` |
| ADDED | CustomComponentV2 标记基类 | 无类级 V2 观测（装饰变量独立安装），见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:910-1035` |
| ADDED | 生命周期单次保护与复用触发链 | executedAboutToDisappear + fireAboutToReuse/fireAboutToRecycle，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:167`、`:301-308`、`:416-429`、`:463+` |
| ADDED | Builder 参数状态代理消费 | registerMakeBuilderParameterStaticProxy 装配消费，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:402-409`（07-02-14 已规格化） |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:765-1035` | BaseCustomComponent/CustomComponentV2 全量 |
| 2 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:167-532` | 生命周期保护与触发链 |
| 3 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:285` | `__registerStateVariables__Internal` 宿主注册 |
| 4 | 知识库 | `docs/kb/frontend/state_management/static-custom-component.md` | 基线路由（本域定位） |
| 5 | 关联规格 | 07-02-08（resetOnReuse 静默语义）、07-02-11（V2 resetOnReuse 非静默） | 复用联动互指 |

---

## 用户故事

### US-1: 组件基类与初始化

**作为** 静态前端框架开发者
**我想要** BaseCustomComponent 的构造初始化链与 CustomComponentV2 的定位确定
**以便** 组件状态初始化行为可预期

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN 静态自定义组件（@Component 产物）实例化 THEN 基类为 `BaseCustomComponent<T_Options>`（extends ExtendableComponent implements OptionsCallback/HasCommonMethod/CommonMethod）；构造链经 `_initializers` 回调与 `__updateStruct(initializers)` 执行选项初始化（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:765-794`、`:508-532` 多处 __updateStruct 调用） | 正常 |
| AC-1.2 | WHEN @ComponentV2 组件实例化 THEN 基类为 `CustomComponentV2<T, T_Options>` extends BaseCustomComponent（implements ReusableV2LifeCycle）——**仅标记基类**（无类级 V2 观测追踪；观测能力由每个 @Local/@Param/@Computed 装饰变量独立安装）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:910`） | 正常 |
| AC-1.3 | WHEN 装饰变量在组件构造期创建 THEN 基类 `__registerStateVariables__Internal(stateVariable)` 将其登记到宿主状态变量注册表（复用/冻结流程消费）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:285`、`decoratorImpl/decoratorBase.ts:116-118`） | 正常 |
| AC-1.4 | WHEN 动态侧 Builder 参数需绑定静态状态变量 THEN 经 `registerMakeBuilderParameterStaticProxy` 装配的静态代理通道（07-02-14 Feat-05 规格化）承接（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:402-409`） | 正常 |

### US-2: 生命周期与复用触发

**作为** 应用开发者
**我想要** 生命周期回调的单次保护与复用触发链确定
**以便** 组件状态在生命周期/复用各阶段正确迁移

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN 组件 aboutToAppear/aboutToDisappear 触发 THEN 回调转发至组件实例（instance.aboutToAppear/aboutToDisappear）；aboutToDisappear 受 `executedAboutToDisappear` 单次保护（重复触发跳过）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:301-308`、`:167`） | 正常 |
| AC-2.2 | WHEN 复用流程触发 THEN `fireAboutToReuse(param)` 转发 `aboutToReuse(param, initializers?.())`（initializers 重放——复用时选项重新计算）；`fireAboutToRecycle()` 转发 `aboutToRecycle`；`__aboutToReuse_Internal`/`__aboutToRecycle_Internal` 内部通道同构转发（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:416-429`、`:463+`） | 正常 |
| AC-2.3 | WHEN 复用时各装饰变量重置 THEN 走 resetOnReuse 通道：V1 全族静默（07-02-08 ADR-7）/V2 全族非静默（07-02-11 ADR-8）——两套语义由装饰变量域各自规格化（本域仅声明调用时机随 fireAboutToReuse 链）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:179-198`（'GlobalReuse: Reset.PROBE' 日志）、`decoratorLocal.ts:65-67`） | 边界 |
| AC-2.4 | WHEN 复用重放中用户定义 aboutToReuse THEN 经类反射查找（`Class.of(instance).getInstanceMethod('aboutToReuse')`）调用用户回调（复用流程编排归 Feat-03 池）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:478`） | 正常 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.4 | R-4 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.1 | R-5 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-2.2 | R-6 | 已有实现补录 | 代码走查 + 设备走查 | 见验证映射 VM-1 |
| AC-2.3 | R-7 | 已有实现补录 | 代码走查（互指） | 见验证映射 VM-2 |
| AC-2.4 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | 组件实例化 | BaseCustomComponent 构造链（initializers 回调 + __updateStruct 选项初始化）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:765-794`、`:508-532`） | 声明契约（@Component）归 07-03-01 | AC-1.1 |
| R-2 | 行为 | @ComponentV2 实例化 | CustomComponentV2 extends BaseCustomComponent——仅标记基类（implements ReusableV2LifeCycle；无类级观测追踪）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:910`） | 观测由装饰变量独立安装（07-02-11）；与动态侧 PUV2ViewBase 框架化对照 | AC-1.2 |
| R-3 | 行为 | 装饰变量构造 | `__registerStateVariables__Internal` 宿主登记（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:285`、`decoratorBase.ts:116-118`） | 复用/冻结流程消费（Feat-03/07-03-04） | AC-1.3 |
| R-4 | 行为 | 动态 Builder 参数绑定 | 经 registerMakeBuilderParameterStaticProxy 静态代理通道（`interop.ets:402-409`） | 装配契约归 07-02-14 Feat-05 | AC-1.4 |
| R-5 | 行为 | 生命周期回调 | aboutToAppear/aboutToDisappear 转发实例；aboutToDisappear 单次保护（executedAboutToDisappear）（`customComponent.ets:301-308`、`:167`） | 单次保护防复用流程重复销毁语义 | AC-2.1 |
| R-6 | 行为 | 复用触发链 | fireAboutToReuse(param) → aboutToReuse(param, initializers?.())（重放）；fireAboutToRecycle → aboutToRecycle；__aboutToReuse_Internal/__aboutToRecycle_Internal 同构；用户 aboutToReuse 经反射调用（`customComponent.ets:416-429`、`:463+`、`:478`） | initializers 重放使复用实例获得新选项 | AC-2.2、AC-2.4 |
| R-7 | 边界 | 复用 resetOnReuse 联动 | 调用时机随 fireAboutToReuse 链；V1 静默/V2 非静默两套语义（`decoratorState.ts:179-198`、`decoratorLocal.ts:65-67`） | 语义归 07-02-08 ADR-7/07-02-11 ADR-8（互指收口） | AC-2.3 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-3、R-5、R-6 / AC-1.1、AC-1.2、AC-1.3、AC-2.1、AC-2.2、AC-2.4 | 代码走查 + 设备走查 | `customComponent.ets:765-1035`（基类/标记/生命周期）与 `:167-532`（保护/触发链）全量走查；GlobalReuse 探针日志（Reset.PROBE/aboutToReuse ENTRY）设备佐证 |
| VM-2 | R-4、R-7 / AC-1.4、AC-2.3 | 代码走查 | Builder 参数代理（`interop.ets:402-409`）与 resetOnReuse 探针（`decoratorState.ts:179-198`）互指走查 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| 无公共 API | — | — | — | — | 基类为框架内部契约（BaseCustomComponent/CustomComponentV2 仓内）；@Component/@ComponentV2 装饰器公共契约归 07-03-01 | 全部 |

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[仓内运行时] BaseCustomComponent / CustomComponentV2**

| 属性 | 值 |
|------|-----|
| 函数签名 | `abstract class BaseCustomComponent<T_Options> extends ExtendableComponent implements OptionsCallback<T_Options>, HasCommonMethod, CommonMethod; abstract class CustomComponentV2<T, T_Options> extends BaseCustomComponent<T_Options> implements ReusableV2LifeCycle<T_Options>;`（`_invokeImpl` @memo 静态工厂入口） |
| 返回值 | — （基类） |
| 开放范围 | InnerApi（`customComponent.ets:765`、`:910`） |
| 错误码 | N/A |
| 关联 AC | AC-1.1、AC-1.2 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| T_Options | 泛型选项 | 是 | 无 | initializers 回调产物 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 组件实例化 | 构造初始化链 | AC-1.1 |
| 2 | 生命周期触发 | 实例转发 + 单次保护 | AC-2.1 |
| 3 | 复用触发 | initializers 重放 + 回调链 | AC-2.2 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** 基类随静态前端整体交付（内部契约）。
- **API 版本号策略:** 仓内契约。
- **与动态前端（07-03-01/02）的范式差异:** 动态侧 @ComponentV2 为 PUV2ViewBase 参数化框架（类级观测装配）；静态侧 CustomComponentV2 仅标记基类（观测独立安装于装饰变量）——两端源码形态一致、装配范式不同。
- **复用 resetOnReuse 双语义互指:** V1 静默（07-02-08 ADR-7）/V2 非静默（07-02-11 ADR-8）——本域仅固化调用时机。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 标记基类范式 | CustomComponentV2 无类级观测 | AC-1.2 |
| 单次保护 | aboutToDisappear 不可重复 | AC-2.1 |
| initializers 重放 | 复用获得新选项 | AC-2.2 |
| 注册表驱动 | 状态变量宿主登记支撑复用/冻结 | AC-1.3 |
| 复用语义互指 | resetOnReuse 双语义归装饰变量域 | AC-2.3 |
| 声明契约边界 | @Component 装饰器归 07-03-01 | 全局 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 标记基类零观测开销（对照动态侧框架装配） | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:910` |
| 内存 | 生命周期单次保护防重复销毁语义 | 代码走查 | `customComponent.ets:167`、`:304-308` |
| 可观测性 | GlobalReuse 探针日志（Reset.PROBE/aboutToReuse ENTRY/EXIT） | 设备走查 | `customComponent.ets:464`、`decoratorState.ts:180` |
| 可测试性 | 复用链路现依赖走查 + 探针日志 | 代码走查 + 设备走查 | `customComponent.ets:416-532` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 组件基线与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 组件行为不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 组件基线不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | 基线机制与字体缩放无关 | N/A |
| 深色模式 | 否 | 基线机制与深浅色模式无关 | N/A |
| 多窗口/分屏 | 否 | 组件树驱动 | N/A |
| 多用户 | 否 | 进程内结构 | N/A |
| 版本升级 | 是 | 基线随静态前端演进 | 全局 |
| 生态兼容 | 是 | 与动态前端自定义组件语义对齐（范式差异显式记录） | 全局 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（基线归本特性；V2 生命周期装饰器归 Feat-02；复用池归 Feat-03；@Component 声明归 07-03-01；冻结归 07-03-04）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala BaseCustomComponent CustomComponentV2 _invokeImpl marker base class no V2 tracking"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "executedAboutToDisappear fireAboutToReuse fireAboutToRecycle initializers replay customComponent"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "registerMakeBuilderParameterStaticProxy builder parameter static state variable binding"
```

**关键文档：**

- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:765-1035`：双基类实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:167-532`：生命周期与触发链。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:285`：状态变量注册。
- `docs/kb/frontend/state_management/static-custom-component.md`：基线路由。
