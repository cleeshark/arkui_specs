# 架构设计

> 07-02-14 状态管理互操作功能域的架构设计文档。本域覆盖 ArkUI 静态前端（ArkTS 1.2 / arkoala）与动态前端（ArkTS 1.1 declarative_frontend）之间的状态、存储、组件、Builder 互操作桥：互操作基座（openInterop + InteropState + 13 register 回调 + 判定族）、三座存储桥与互镜像协议、组件双向互嵌（CompatiblePeerNode/compatibleStaticComponent + InteropExtendableComponent 适配器）、状态代理（getCompatibleState/createCompatibleStaticState + V2 观测桥 + @Track 双路径）、Builder 与 Binding 互操作（transfer 族 + 10 变体回调）。本文档在域占位基线上按 5B 增量合并方式并入 Feat-01~05 的架构内容。

## 设计元数据

| 字段 | 内容 |
|------|------|
| Design ID | DESIGN-Func-07-02-14 |
| 关联需求 | 已有能力补录（无独立 requirement.md） |
| 关联 Epic | 无 |
| 目标 Feature | Feat-01（互操作核心机制）、Feat-02（跨前端存储互操作）、Feat-03（跨前端组件互操作）、Feat-04（跨前端状态代理）、Feat-05（Builder 与 Binding 互操作） |
| 复杂度 | 高 |
| 目标版本 | 引擎内部机制（不暴露公共 API） |
| Owner | ArkUI SIG |
| 状态 | Baselined（已有实现补录） |
| FuncID | 07-02-14 |
| 源码根 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets`（核心 1465 行）、`src/component/interopExtendableComponent.ets`（适配器）、`src/component/builder.ets`（字面量代理）、`src/stateManagement/interop/interopStorage.ts`（V1 双桥）、`interopStorageV2.ts`（V2 桥）、`interopBackingValue.ts`（互操作值域）、`interopBinding.ts`（值代理）、`src/ani/native/interop/interop_module.cpp`（ANI 原生桥） |
| SDK 声明 | 无（互操作为引擎内部机制——全部仓内契约） |
| 测试入口 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/mock/`（interop.ts/interopStorageV2.ts/interop_component_mock.ts 桩） |
| 前置依赖 | 07-02-08/11（V1/V2 装饰变量互操作分支消费方）、07-02-10/13（存储双路径消费方）、07-02-12（V2 数据对象观测桥边界） |
| 下游影响 | 混合范式应用（动态/静态组件混用的运行时基座） |
| 关键错误码 | 无专属错误码；装配期全局函数缺失抛 Error（快速失败）；运行期动态闭包未注册触达抛 'not implement'；存储桥装配缺失 console.log 降级 |

## 需求基线

| 项 | 补充说明 |
|----|----------|
| 能力边界 | 互操作 = 基座（Feat-01）+ 存储桥（Feat-02）+ 组件互嵌（Feat-03）+ 状态代理（Feat-04）+ Builder/Binding（Feat-05）；不含各消费侧行为语义（已归 07-02-08/10/11/12/13 规格化）、冻结完整契约（07-03-04）、动态侧实现（动态前端域） |
| 语义基线 | 混合范式应用中动态/静态前端的状态、存储、组件、Builder 双向可见 |
| 实现通道 | 全部跨前端调用经 ESValue.getGlobal().getProperty 全局函数耦合（两侧共同函数名契约）；arkoala 不实现 V2 类级观测运行时（经 UIPlugin 转换 + 互操作桥） |
| 公共契约 | 无公共 API（引擎内部机制） |

## 上下文和现状

### 涉及仓和模块

| 仓库 | 补充架构说明 |
|------|--------------|
| arkui_ace_engine | `component/interop.ets:67-207`（CompatiblePeerNode/compatibleComponent/compatibleStaticComponent/createInteropProxyNode）、`:212-244`（openInterop/closeInterop/InteropState）、`:247-433`（getCompatibleState/判定族/register 族）、`:436-770`（Builder transfer 族 + 10 变体）、`:1280-1473`（createCompatibleStaticState/V2 观测桥/staticStateBindObservedObject/克隆注册）、`component/interopExtendableComponent.ets`（适配器）、`component/builder.ets`（BuilderLiteralInterfaceProxyHandler）、`stateManagement/interop/interopStorage.ts:26-218`（V1 双桥 + 互镜像协议）、`:626-705`（AppStorage 桥）、`interopStorageV2.ts`（V2 桥）、`interopBackingValue.ts`（@Track 双路径与 V2 值域）、`interopBinding.ts`（值代理）、`ani/native/interop/interop_module.cpp`（ViewStackProcessor 原生桥 3 函数）、`stateManagement/mock/`（互操作桩） |
| 动态前端（同仓） | 全局函数族（openInterop/bindStaticLocalStorage/bindStaticAppStorage/bindStaticAppStorageV2/createStateVariable/createInteropView/enableCompatibleObservedV2ForStatic/staticStateBindObservedObject/register* 等）——两侧共同契约（动态侧实现归动态前端域） |

### 调用链层级分析

| 层 | 模块 | 职责 | 修改类型 |
|----|------|------|----------|
| L1 引擎启动层 | ArkUIEntry（openInterop 调用时序） | 互操作启动编排 | 已有实现补录（Feat-01 规格化） |
| L2 开关与装配层 | `interop.ets:209-241`、`:1431-1453` | InteropState + 13 register 回调 | 已有实现补录（Feat-01 规格化） |
| L3 判定层 | `interop.ets:330-365` | isDynamicObject 族统一入口 | 已有实现补录（Feat-01 规格化） |
| L4 状态代理层 | `interop.ets:244-326`、`:1280-1316` | getCompatibleState/createCompatibleStaticState 双向代理 | 已有实现补录（Feat-04 规格化） |
| L5 V2 观测桥层 | `interop.ets:1309-1407` + `interopBackingValue.ts` | enableCompatibleObservedV2* 三向 + @Track 双路径 | 已有实现补录（Feat-04 规格化） |
| L6 存储桥层 | `interopStorage.ts`/`interopStorageV2.ts` | 三座桥装配 + 互镜像协议 | 已有实现补录（Feat-02 规格化） |
| L7 组件互嵌层 | `interop.ets:67-207` + `interopExtendableComponent.ets` | 双向包装 + 适配器 | 已有实现补录（Feat-03 规格化） |
| L8 Builder 层 | `interop.ets:402-761` + `builder.ets` + `interopBinding.ts` | Builder 传递/解包 + 参数/值代理 | 已有实现补录（Feat-05 规格化） |
| L9 原生桥层 | `ani/native/interop/interop_module.cpp` | ViewStackProcessor 原生 3 函数 | 已有实现补录（Feat-03 规格化） |
| L10 测试层 | `stateManagement/mock/` | 互操作桩 | 已有实现补录 |

> 检查结论：L1 至 L10 每层职责边界清晰——全部跨前端调用收敛于 ESValue 全局函数单点（L2/L4/L5/L6/L7/L8 共用机制）；装配期快速失败与运行期降级两档策略显式区分；无跨层违规调用。

### 适用架构规则

| Rule ID | 适用原因 | 设计结论 | 验证方式 |
|---------|----------|----------|----------|
| OH-ARCH-LAYERING | 开关→判定→代理→桥→互嵌→Builder 多层 | 单向调用；全局函数单点耦合 | 代码评审/依赖检查 |
| OH-ARCH-SUBSYSTEM | 依赖动态前端全局函数与 ani 原生模块 | 函数名契约共同维护 | 代码评审 |
| OH-ARCH-IPC-SAF | 纯进程内桥接 | 不涉及 IPC/SA | N/A |
| OH-ARCH-API-LEVEL | 无公共 API | 引擎内部机制（不入公共 SDK） | N/A |
| OH-ARCH-COMPONENT-BUILD | 源随 arkoala-arkts 模块编译 | 无新增构建目标 | 构建验证 |
| OH-ARCH-ERROR-LOG | 无专属错误码 | 装配失败 Error/运行触达 'not implement'/桥缺失降级三档 | 代码走查 |

## 不涉及项承接

| 维度 | 设计结论 |
|------|----------|
| V1/V2 装饰变量互操作分支行为（isDynamicObject 消费侧） | 归 07-02-08（V1）/07-02-11（V2）——本域仅提供判定族与值域通道 |
| 存储双路径行为语义（静态优先/懒镜像/并集/双删） | 归 07-02-10 Feat-02（V1）/07-02-13 Feat-01（V2）——本域固化桥接装配契约 |
| V2 数据对象 UIPlugin 转换与 @Trace meta 语义 | 归 07-02-12——本域仅声明 enableCompatibleObservedV2ForStaticMeta 边界收口 |
| 冻结机制完整契约 | 归 07-03-04——本域仅固化 active 监听与 isCompFreezeAllowed_ 传播 |
| 动态侧实现（全局函数族/ViewInterop/ObservedPropertyPU） | 归动态前端域——本域以函数名契约为界 |
| NavPathStack 互操作细节 | registerNavPathStackCallback 装配归 Feat-01 序列；导航行为归导航组件域 |
| 深拷贝克隆动态侧消费（deepCopyStaticProxy） | 动态侧实现归动态前端域——本域仅注册判定/克隆函数 |

## 关键设计决策

| 决策 ID | 问题 | 推荐方案 | 探索过的替代方案 | 取舍理由 | 影响 |
|---------|------|----------|------------------|----------|------|
| ADR-1 | 跨前端耦合机制 | 全部经 ESValue.getGlobal().getProperty 全局函数（两侧函数名契约） | 方案一：NAPI 直连；方案二：共享接口模块 | 全局函数与动态前端运行时形态解耦（无需共享模块加载顺序）；函数名契约为两侧唯一约定 | 全部 Feat；契约清单为维护关键 |
| ADR-2 | 装配/运行两档错误策略 | 装配期（register 族）缺失抛 Error 快速失败；运行期（桥闭包）缺失降级或 'not implement' | 方案一：统一抛错；方案二：统一降级 | 装配失败=环境不可用（应阻断）；运行期失败=局部能力缺失（不应中断应用） | Feat-01 R-2、Feat-02 R-7 |
| ADR-3 | 进程级开关 | InteropState 单例布尔开关（enable/disable/isEnabled） | 方案一：每 UI 实例独立开关 | 互操作为进程级能力（动态前端运行时同进程唯一）；实例级开关引入状态不一致 | Feat-01 AC-1.4 |
| ADR-4 | 状态代理形态双轨 | V1 走 createStateVariable（属性包装范式对齐动态 V1）；V2 对象走三闭包 meta（元数据范式对齐静态 V2） | 方案一：统一代理形态 | 与各自范式对齐使代理行为与原生语义一致；两轨各自演进 | Feat-04 全部 AC |
| ADR-5 | 源收敛代理 | getCompatibleState 对 Link/Consume 先收敛真实源再建代理 | 方案一：逐层代理（代理链） | 代理链引入双重通知与延迟；收敛保证单一代理点 | Feat-04 AC-1.1 |
| ADR-6 | Builder 配对契约 | transfer/unwrap 必须配对（可更新闭包随传递保留） | 方案一：任意侧可解包 | 闭包所有权明确（传递方失去、解包方获得）；未配对快速暴露 | Feat-05 AC-1.3 |
| ADR-7 | 动态侧 Builder 承接 | 10 个变体回调（0~10 参数分派） | 方案一：单一回调 + 参数数组 | ESValue invoke 参数数量固定形态——变体直连避免运行时数组装配 | Feat-05 AC-1.4 |
| ADR-8 | 组件互嵌双向包装 | CompatiblePeerNode（动态入静态：ViewStackProcessor + peer 包装）/compatibleStaticComponent（静态入动态：createInteropView + 代理节点延迟销毁） | 方案一：单一桥组件 | 双向各自对齐宿主树的创建/更新链（@memo 与 dynamic 渲染） | Feat-03 全部 AC |

## 设计骨架

### 骨架范围

| 骨架项 | 目标 | 不包含 | 验证方式 |
|--------|------|--------|----------|
| 基座 | 开关/装配/判定族 | 消费侧行为（07-02-08+） | VM-1、VM-2（Feat-01） |
| 存储桥 | 三桥装配/互镜像协议 | 双路径语义（07-02-10/13） | VM-1、VM-2（Feat-02） |
| 组件互嵌 | 双向包装/适配器 | 冻结契约（07-03-04） | VM-1、VM-2（Feat-03） |
| 状态代理 | 双向代理/观测桥/@Track | 装饰变量分支（07-02-08/11） | VM-1~VM-3（Feat-04） |
| Builder | 传递/解包/参数值代理 | — | VM-1、VM-2（Feat-05） |

### 骨架 Spec 拆分

| Task ID | 目标 | 受影响文件 | AC |
|---------|------|------------|-----|
| TASK-SKELETON-1~5 | 固化基座/存储桥/组件互嵌/状态代理/Builder 行为规格 | `14-state-management-interop/Feat-01-*.md` 至 `Feat-05-*.md` | 各 Feat AC 全集 |

## 后续 Task 拆分

| Task ID | 目标 | 受影响文件 | 依赖 |
|---------|------|------------|------|
| TASK-01 | 已有实现补录：登记互操作 Feat-01~05 spec 并建立 design 基线 | `14-state-management-interop/Feat-01-*.md` 至 `Feat-05-*.md`、`design.md` | 无 |
| TASK-02 | 测试补录：互操作闭环（代理双向/存储镜像/Builder 配对）专项桩用例 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/mock/` | TASK-01 |

## API 签名、Kit 与权限

### 新增 API

| API 签名 | 类型 | Kit | d.ts 位置 | 权限要求 | SysCap |
|----------|------|-----|-----------|----------|--------|
| 无公共 API | — | — | — | — | 全部为仓内契约（`component/interop.ets`、`stateManagement/interop/*`） |

### 变更/废弃 API

| 原有 API | 变更类型 | 新 API | 迁移说明 |
|----------|----------|--------|----------|
| 无 | 无 | 无 | 本域为已有实现补录，未变更或废弃既有 API |

## 构建系统影响

### BUILD.gn 变更

```text
文件路径：无变更
变更说明：本域为已有实现补录。互操作源随 koala_projects/arkoala-arkts 既有 BUILD 链路编译
（arkui-ohos 模块内 + ani 原生桥），本域无新增/修改构建目标。
```

### bundle.json 变更

无变更。本域不新增部件、不修改依赖关系。

## 可选设计扩展

### 架构图

#### 互操作总架构图（Feat-01~05）

```mermaid
graph TB
    subgraph 静态前端
        S1["V1/V2 装饰变量<br/>（07-02-08/11）"]
        S2["AppStorage/LocalStorage<br/>（07-02-10/13）"]
        S3["静态组件树"]
        S4["@Builder"]
    end
    subgraph 互操作桥
        B0["InteropState + openInterop<br/>13 register 回调"]
        B1["判定族<br/>isDynamicObject 族"]
        B2["状态代理<br/>getCompatibleState / createCompatibleStaticState"]
        B3["V2 观测桥 + @Track 双路径<br/>enableCompatibleObservedV2*"]
        B4["存储桥三座<br/>bindStaticLocalStorage/AppStorage/AppStorageV2"]
        B5["组件互嵌<br/>CompatiblePeerNode / compatibleStaticComponent"]
        B6["Builder 通道<br/>transfer 族 + 10 变体 + Binding 代理"]
    end
    subgraph 动态前端
        D1["ObservedPropertyPU / ViewV2"]
        D2["动态存储"]
        D3["动态组件树"]
        D4["动态 @Builder"]
    end
    S1 --> B1 --> B2 --> D1
    S1 --> B3 --> D1
    S2 --> B4 --> D2
    S3 --> B5 --> D3
    S4 --> B6 --> D4
    B0 --> B2
    B0 --> B4
    B0 --> B5
    B0 --> B6
</br>
```

#### 状态代理双向闭环时序图（Feat-04）

```mermaid
sequenceDiagram
    participant SVar as 静态 V1 变量
    participant GA as getCompatibleState
    participant Dyn as 动态 ObservedPropertyPU
    Note over GA: 首次调用（getProxy 空）
    GA->>Dyn: createStateVariable(源, 值, setSource)
    GA->>SVar: setProxy(proxy) + setProxyValue 闭包
    Note over SVar: 静态 set
    SVar->>Dyn: setProxyValue → proxy.set(value)
    Note over Dyn: 动态 set
    Dyn->>SVar: setSource 闭包回写
</br>
```

### 数据流/控制流

| 步骤 | 调用方 | 被调用方 | 数据/接口 | 说明 |
|------|--------|----------|-----------|------|
| 1 | ArkUIEntry | openInterop | 动态侧开启 + 13 回调装配 | 启动序列 |
| 2 | 装饰变量互操作分支 | 判定族 | isDynamicObject → getObservedObject/getV2ObservedObject | 值域分流 |
| 3 | 互操作值域 | interopBackingValue | staticStateBindObservedObject 三闭包 | @Track 双路径 |
| 4 | 动态侧组件参数 | getCompatibleState | createStateVariable 惰性建代理 | 静态→动态代理 |
| 5 | 静态侧组件参数 | createCompatibleStaticState | ProvideDecoratedVariable 代理 | 动态→静态代理 |
| 6 | 存储读写 | 三座桥 | 互镜像协议（双向闭包） | 存储互通 |
| 7 | 混合树构建 | compatibleComponent/compatibleStaticComponent | peer 包装/createInteropView | 组件互嵌 |
| 8 | Builder 传递 | transfer 族 | 跨向形态 + 配对解包 | Builder 复用 |

### 数据模型设计

#### 全局函数契约清单（ADR-1 关键资产）

```text
// 两侧共同维护的函数名契约（frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets 全文消费）
openInterop / closeInterop
bindStaticLocalStorage / bindStaticAppStorage / bindStaticAppStorageV2
createStateVariable / createInteropView / runPendingJobs
enableCompatibleObservedV2ForStatic / enableCompatibleObservedV2ForStaticMeta
staticStateBindObservedObject / createCompatibleStateMetaForStaticObservedV2
registerCompatibleStaticComponentCallback / registerMakeBuilderParameterStaticProxy
registerTransferCompatibleBuilderCallback / registerTransferCompatibleDynamicBuilderCallback(0~10)
registerTransferCompatibleUpdatableBuilderCallback / registerCreateCompatibleStaticState
registerNavPathStackCallback / registerLocalStorageSetProxy
updateSetValueCallback
__Interop_RegisterIsCloneableObject_internal_ / __Interop_RegisterCloneCloneableObject_internal_
```

#### 互操作值域模型（Feat-04）

```typescript
// frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBackingValue.ts:6-69
class InteropDecoratorBackingValue<T> extends DecoratorBackingValue<T> {
    trackProperties: Map<string, IMutableStateMeta>;  // @Track per-property 静态 meta
    // 三闭包：fireChange / onTrackPropertyRead / onTrackPropertyChange
}
class InteropV2DecoratorBackingValue<T> extends DecoratorBackingValue<T> {
    // enableCompatibleObservedV2ForStaticMeta 三闭包装订
}
```

### 算法与状态机

#### 装配错误策略状态机（Feat-01/02）

```mermaid
stateDiagram-v2
    [*] --> 装配期
    装配期 --> 抛Error快速失败: 全局函数缺失（register 族）
    装配期 --> 运行期: 装配成功
    装配期 --> 降级纯静态: 桥函数缺失（console.log）
    运行期 --> not_implement: 动态闭包未注册被触达
    运行期 --> 正常互操作: 闭包可用
    正常互操作 --> [*]
</br>
```

### 测试性设计

| 测试层级 | 测试目标 | Mock 策略 | 验证方式 |
|----------|----------|-----------|----------|
| 互操作桩测试 | 代理闭环/存储镜像/Builder 配对 | `mock/interop.ts`、`mock/interopStorageV2.ts`、`mock/interop_component_mock.ts` | 桩驱动的单元路径 |
| 代码走查 | 装配序列/闭包互绑/递归防护 | 无 Mock | 各 Feat VM 表走查项 |
| 设备走查 | 混合范式渲染（组件互嵌/Builder） | 无 Mock | 引擎集成测试承载 |

## 详细设计

### 基座与判定族（Feat-01）

`openInterop`（`component/interop.ets:209-231`）：全局 openInterop 函数 invoke → InteropState.getInstance().enable() → 13 回调装配（:220-233 固定顺序）；`closeInterop`（:236-244）对称。`InteropState`（:1431-1453）进程级单例布尔开关。判定族（:333-368）：isDynamicObject/getRawObject/getObservedObject/getV2ObservedObject——V1/V2 装饰变量互操作分支统一入口（07-02-08 R-5/07-02-11 R-1 消费）。克隆注册（:1455-1473）：Cloneable 判定 + deepcopy。

### 存储桥与互镜像（Feat-02）

V1 双桥（`stateManagement/interop/interopStorage.ts:93-162` LocalStorage setProxy 触发、`:626-698` AppStorage 构造期）：bindStaticLocalStorage/bindStaticAppStorage 各 13 回调（动态访问静态 4 + key 通知 4 + 静态访问动态 4 闭包装配）。V2 桥（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:47-94`）：bindStaticAppStorageV2 6 回调。互镜像协议（`interopStorage.ts:26-39` 设计注释六条 + `:164-218` 实现）：getStoragePropertyFromDynamic（动态→静态镜像 + 双向闭包）/getStoragePropertyForDynamic（静态→动态代理经 createStateVariable）。LocalStorage 代理注入（`interop.ets:1409-1420`）。

### 组件互嵌（Feat-03）

`compatibleComponent`（`interop.ets:120-156`）@memo 工厂：CreateViewStackProcessor → createInteropView → init（currentScope 暂存清空 :140-144）→ PopViewStackProcessor → CompatiblePeerNode.create + setStaticParent；更新期主题作用域包裹（:151-155）。`CompatiblePeerNode`（:67-95）：view 持有 + isCompFreezeAllowed_ + onActiveChange + dispose。`compatibleStaticComponent`（:158-210）：factory → createInteropView → [update 闭包, ptrForDynamic]；`createInteropProxyNode`（:102-117）ownerElmtId 代理节点 + destroy 事件 + 延迟 dispose。`InteropExtendableComponent`（`interopExtendableComponent.ets`）：findProvider/findProviderV2/addProvide/addProvider/setActive/localStorage 代理。ANI 桥（`ani/native/interop/interop_module.cpp`）：ViewStackProcessor 3 原生函数。

### 状态代理与观测桥（Feat-04）

`getCompatibleState`（`interop.ets:248-326`）：Link/Consume 收敛源（:259-266）→ 四态 getProxy 空时 createStateVariable 建代理 + setProxy/setProxyValue。`createCompatibleStaticState`（:1289-1316）：getProxy 幂等判定 + ProvideDecoratedVariable（"proxy"）三向闭包（setProxy/setProxyValue/updateSetValueCallback）。V2 观测桥：enableCompatibleObservedV2ForStatic（:1318-1335 引擎 MutableState 三闭包 + runPendingJobs）/ForStaticMeta（:1337-1353 meta 三闭包 + applyTaskDelay）/ForDynamic（:1355-1398 递归 visited 防循环 + registerDynamicHookFunc）。@Track 双路径：staticStateBindObservedObject（:1400-1416）+ InteropDecoratorBackingValue（`interopBackingValue.ts:6-57` per-property meta 惰性建）。值代理（`interopBinding.ts:5-58`）。

### Builder 与 Binding（Feat-05）

compatibleWrappedBuilder 族（`interop.ets:433-467`）；transfer 族（:572-739：transferCompatibleBuilder/transferCompatibleUpdatableBuilder/unwrapTransferCompatibleUpdatableBuilder——配对契约）；动态侧 10 变体（:740-770 registerTransferCompatibleDynamicBuilderCallback0~10）；registerMakeBuilderParameterStaticProxy（:405-412 参数静态代理注册）；BuilderLiteralInterfaceProxyHandler（`builder.ets`）；InteropTransferBinding 族值代理（`interopBinding.ts`）。

## 风险和开放问题

| 项 | 类型 | 影响 | 处理方式 | Owner |
|----|------|------|----------|-------|
| 全局函数名契约为两侧隐式约定（无集中清单文档）——函数改名将静默断链（装配抛错但难定位） | 维护 | 中 | 本 design 数据模型节固化契约清单（ADR-1 资产）；后续建议动态侧对等清单互指 | ArkUI SIG |
| 互操作闭环（代理双向/镜像/Builder 配对）现主要依赖代码走查与 mock 桩——缺端到端混合范式专项测试 | 测试 | 中 | 测试补录任务承接（TASK-02）；设备走查归引擎集成测试 | ArkUI SIG |
| transfer/unwrap 未配对产生不可更新残骸（无运行时告警） | 兼容 | 低 | 配对契约已固化（Feat-05 R-3）；配对校验为后续演进可选项 | ArkUI SIG |
| 动态侧 10 变体回调硬编码参数分派——Builder 参数超过 10 个时无承接通道 | 架构 | 低 | 现状实现即规格（变体覆盖常见形态）；超限场景走参数对象形态规避 | ArkUI SIG |
| enableCompatibleObservedV2ForDynamic 递归遍历对象全属性（大对象开销） | 性能 | 低 | visited 防循环但无深度限制；调用时机为互操作建立期（一次性） | ArkUI SIG |
| 装配/运行两档错误策略差异（Feat-01 抛错 vs Feat-02 降级）——使用者易混淆 | 维护 | 低 | ADR-2 显式记录策略边界；各 Feat 规格互指 | ArkUI SIG |

## 设计审批

- [x] 需求基线已确认，设计覆盖 P0/P1 AC
- [x] 不涉及项已承接，N/A 和展开项都有结论
- [x] 涉及仓和模块职责清楚
- [x] 调用链层级分析完整，每层覆盖到位
- [x] 适用架构规则已识别并形成设计结论
- [x] 分层和子系统边界合规
- [x] API 变更有签名、权限、错误码和兼容性说明
- [x] BUILD.gn/bundle.json 影响明确
- [x] 设计输出和后续 Task 拆分明确
- [x] 关键设计决策有理由和影响说明
- [x] 风险和开放问题有 Owner

**结论:** 通过（已有实现补录）
