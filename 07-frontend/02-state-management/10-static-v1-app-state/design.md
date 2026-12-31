# 架构设计

> 07-02-10 静态V1应用内状态管理功能域的架构设计文档。本域覆盖 ArkUI 静态前端（ArkTS 1.2 / arkoala / Panda VM）对 V1 应用级状态承载与持久化的适配：LocalStorage 页面级多实例存储（StorageProperty=State 子类基座 + 订阅保护删除）、AppStorage 全局 const 单例（跨前端双存储互镜像）、PersistentStorage 磁盘持久化（ANI 原生桥 + TypedMap 类型化 + 四路分支）、Environment 设备环境变量（6 固定 key 扇出注入）、存储联动装饰器（@StorageLink/@LocalStorageLink 双向、@StoragePropRef/@LocalStoragePropRef 双通道、@StorageProp 占位）。本文档在域占位基线上按 5B 增量合并方式并入 Feat-01~05 的架构内容：调用链层级、关键设计决策、数据模型与详细设计。

## 设计元数据

| 字段 | 内容 |
|------|------|
| Design ID | DESIGN-Func-07-02-10 |
| 关联需求 | 已有能力补录（无独立 requirement.md） |
| 关联 Epic | 无 |
| 目标 Feature | Feat-01（LocalStorage 页面级存储）、Feat-02（AppStorage 全局存储）、Feat-03（PersistentStorage 磁盘持久化）、Feat-04（Environment 设备环境变量）、Feat-05（存储联动装饰器） |
| 复杂度 | 高 |
| 目标版本 | 静态范式 API 23 起（`@since 23 static`，以 SDK 契约为准）；PropRef 族 resetOnReuse `@since 26.0.0 static`；动态范式对照基线见 07-02-03 |
| Owner | ArkUI SIG |
| 状态 | Baselined（已有实现补录） |
| FuncID | 07-02-10 |
| 源码根 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/`（localStorage/appStorage/persistentStorage/environment/storageBase/storageProperty）、`src/stateManagement/decoratorImpl/`（decoratorStorageLink/StoragePropRef/StorageProp）、`src/stateManagement/interop/interopStorage.ts`（跨前端双存储）、`src/stateManagement/base/stateMgmtFactory.ts:528-615`（联动工厂） |
| SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/storage/localStorage.static.d.ets`、`appStorage.static.d.ets`、`persistentStorage.static.d.ets`、`environment.static.d.ets`、`storageProperty.static.d.ets`（存储类 @since 23 static）；`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:109-198`（联动装饰器）与 `:1287-1332`（工厂），经 `@ohos.arkui.stateManagement.static.d.ets` barrel 重导出 |
| 测试入口 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/` 同目录测试、`src/stateManagement/mock/`（互操作桩）、`src/stateManagement/tests/Makefile:143-163`（Panda SDK make 链路） |
| 前置依赖 | 07-02-03（V1 应用存储 — 动态前端语义基线）、07-02-08（静态 V1 组件内 — StorageProperty=State 子类基座与 @Link 行为基线） |
| 下游影响 | 07-02-13（静态 V2 应用存储 — PersistenceV2/V2CollectionCoder 对照）、07-02-14（互操作 — 双存储桥完整契约）、07-03-07（静态自定义组件状态 — 复用联动） |
| 关键错误码 | 无专属错误码；联动工厂失败抛 TypeError（Feat-05 R-2）；持久化异常 catch + 日志 + false（Feat-03 R-5/R-11） |

## 需求基线

| 项 | 补充说明 |
|----|----------|
| 能力边界 | 静态 V1 应用存储 = LocalStorage（Feat-01）+ AppStorage（Feat-02）+ PersistentStorage（Feat-03）+ Environment（Feat-04）+ 联动装饰器（Feat-05）；不含 V2 存储（AppStorageV2/PersistenceV2 归 07-02-13）、互操作桥完整契约（归 07-02-14） |
| 语义基线 | 与动态前端（07-02-03）语义对齐：键类型固定、订阅保护删除、persistProp 分支、Environment 固定 key、联动装饰器同步语义 |
| 实现通道独立性 | 存储主体在 `stateManagement/storage/`（动态侧在 declarative_frontend/state_mgmt/src/lib/sdk/）；磁盘 IO 经 ANI 原生桥；跨前端可见性经 InteropStorageBase 桥 |
| 公共契约 | LocalStorage/AppStorage/PersistentStorage/Environment/AbstractProperty/联动四装饰器为公共 ArkTS API（@kit ArkUI）@since 23 static |

## 上下文和现状

### 涉及仓和模块

| 仓库 | 补充架构说明 |
|------|--------------|
| arkui_ace_engine | `src/stateManagement/storage/localStorage.ts:35-307`（LocalStorage 门面）、`storage/appStorage.ts:25`（const 单例）、`storage/persistentStorage.ts:153-433`（持久化门面 + AniStorage 桥 + TypedMap）、`storage/environment.ts:60-162`（环境门面 + AniEnvironment 桥）、`storage/storageBase.ts:28-237`（StorageBase/StorageProperty 基座）、`storage/storageProperty.ts:36-123`（AbstractProperty/SubscribedAbstractProperty/ColorMode/LayoutDirection）、`decoratorImpl/decoratorStorageLink.ts`/`decoratorStoragePropRef.ts`/`decoratorStorageProp.ts`（联动装饰器）、`interop/interopStorage.ts:43-705`（跨前端双存储与 AppStorage 基座）、`base/stateMgmtFactory.ts:528-615`（联动工厂）、`ani/native/stateMgmt/stateMgmt_module.cpp`（PersistentStorage_*/Env_* 原生方法） |
| interface/sdk-js | `api/arkui/stateManagement/storage/*.static.d.ets`（存储类公共契约）与 `api/arkui/stateManagement/decorator.static.d.ets:109-198`（联动装饰器） |
| 外部模块 | `arkui.ani`（ArkUIAniModule 原生模块绑定）、`jsonx`（JsonElement 解析） |

### 调用链层级分析

| 层 | 模块 | 职责 | 修改类型 |
|----|------|------|----------|
| L1 应用源码层 | AppStorage.get/set、PersistentStorage.persistProp、Environment.envProp、@StorageLink 等装饰成员 | 存储读写与联动声明 | 已有实现补录（Feat-01~05 规格化） |
| L2 SDK 声明层 | `storage/*.static.d.ets` + `decorator.static.d.ets:109-198` | 存储类/装饰器/工厂公共契约（@since 23 static） | 只读契约对照 |
| L3 编译转换层 | UIPlugin 编译降级 | 联动装饰成员降级为 makeXxx 工厂调用（经 makeLink 源分发或 PropRef 工厂） | 已有实现补录（Feat-05 规格化） |
| L4 联动工厂层 | `base/stateMgmtFactory.ts:528-615` | makeStorageLink/makeLocalStorageLink/makeStoragePropRef/makeLocalStoragePropRef（失败 TypeError） | 已有实现补录（Feat-05 规格化） |
| L5 存储门面层 | `storage/localStorage.ts`、`storage/persistentStorage.ts:153-320`、`storage/environment.ts` | LocalStorage API 门面、持久化/环境静态门面（懒单例） | 已有实现补录（Feat-01/03/04 规格化） |
| L6 联动变量层 | `decoratorImpl/decoratorStorageLink.ts`、`decoratorStoragePropRef.ts`、`decoratorStorageProp.ts` | Link 穿透（key 绑定）、PropRef 双通道、Prop 占位 | 已有实现补录（Feat-05 规格化） |
| L7 存储基座层 | `storage/storageBase.ts` | StorageBase Map 仓储 + StorageProperty（State 子类：mkRef/mkNewLink/makeStorageLink 派生 + 订阅计数 + FinalizationRegistry） | 已有实现补录（Feat-01 规格化） |
| L8 跨前端桥层 | `interop/interopStorage.ts:43-698` | InteropStorageBase 双路径（静态优先 + 动态懒镜像）+ InteropAppStorageBase/InteropAppStorage | 已有实现补录（Feat-02 规格化；完整契约归 07-02-14） |
| L9 原生桥层 | `storage/persistentStorage.ts:108-145`（AniStorage）、`storage/environment.ts:28-47`（AniEnvironment） | 磁盘 IO 与设备环境查询经 ArkUIAniModule | 已有实现补录（Feat-03/04 规格化） |
| L10 派生类型层 | `storage/storageProperty.ts` | AbstractProperty/SubscribedAbstractProperty（onChange 订阅契约） | 已有实现补录（Feat-01 规格化） |
| L11 测试层 | `storage/` 同目录测试、`mock/` 互操作桩、`tests/` uiplugin 系列 | 存储行为回归 | 已有实现补录 |

> 检查结论：L1 至 L11 每层职责边界清晰——公共契约只在 L2 声明、L4 工厂为联动唯一创建入口（失败必抛）、L7 基座承载全部存储语义（L5/L8 复用）、L9 原生桥隔离磁盘/设备 IO；无跨层违规调用。

### 适用架构规则

| Rule ID | 适用原因 | 设计结论 | 验证方式 |
|---------|----------|----------|----------|
| OH-ARCH-LAYERING | 编译→工厂→门面→变量→基座→桥多层调用 | 调用方向单向；联动变量复用 @Link 基类行为 | 代码评审/依赖检查 |
| OH-ARCH-SUBSYSTEM | 依赖 ArkUIAniModule 原生模块与动态前端全局函数 | 仅经声明接口调用（bindStaticAppStorage/createStateVariable 等） | 代码评审 |
| OH-ARCH-IPC-SAF | 磁盘 IO 经原生桥（进程内） | 不涉及 IPC/SA；EL1-EL5 加密级别透传原生侧 | N/A |
| OH-ARCH-API-LEVEL | 存储类/装饰器公共声明 | @since 23 static；无权限；SysCap SystemCapability.ArkUI.ArkUI.Full；@StorageProp 公共契约不提供（ADR-9 系偏差） | API 评审/XTS |
| OH-ARCH-COMPONENT-BUILD | 源随 arkoala-arkts 模块编译 | 无新增构建目标 | 构建验证 |
| OH-ARCH-ERROR-LOG | 无专属错误码 | 联动失败 TypeError；持久化/环境异常 catch + console.log + false | 单测/走查 |

## 不涉及项承接

| 维度 | 设计结论 |
|------|----------|
| AppStorageV2/PersistenceV2/V2CollectionCoder/StorageHelper | 归 07-02-13 静态 V2 应用存储域 |
| 互操作桥完整契约（bindStaticLocalStorage 装配时序、动态侧 ObservedPropertyPU 行为、createStateVariable） | 归 07-02-14；本域仅固化 AppStorage 可见的双路径行为（Feat-02） |
| @Link 通用穿透/复用重绑行为 | 归 07-02-08 Feat-03；本域联动变量仅声明差异（key 绑定空 reset） |
| V2 环境变量体系（@Env/@CustomEnv/ReadonlyEnvKey/WritableEnvKey） | 归 07-02-11 及后续域 |
| 原生侧持久化后端实现（EL 分区/加密） | 归引擎 NDK 域；本域仅经 AniStorage 桥消费 |
| dynamic 侧 LocalStorage/UI 侧 LocalStorage 传递机制 | 归 07-03 自定义组件域（`__getLocalStorage__Internal` 宿主方法边界声明于 Feat-05 R-1） |

## 关键设计决策

| 决策 ID | 问题 | 推荐方案 | 探索过的替代方案 | 取舍理由 | 影响 |
|---------|------|----------|------------------|----------|------|
| ADR-1 | AppStorage 的静态侧形态 | **const 单例**：`export const AppStorage: LocalStorage = new InteropAppStorage()`，全部 API 继承 LocalStorage 实例方法 | 方案一：类静态方法门面（动态侧范式） | const 形态与静态范式「导出即用」一致；构造期即完成跨前端绑定（无显式 init 调用时序依赖） | Feat-02 全部 AC；与动态侧调用形态差异入兼容性声明 |
| ADR-2 | 跨前端存储互通 | InteropStorageBase 双存储：静态 repoAllTypes 优先 + interopStorage_ 懒映射兜底；镜像建立时装载双向闭包（setProxyValue/_setInteropValueForStaticState/notifyProxy） | 方案一：单一存储（一侧代理另一侧）；方案二：读写全量穿透对侧 | 双存储保证各自范式原生路径性能（静态 key 零互操作开销）；懒镜像按需建立 | Feat-02 AC-2.1~2.5 |
| ADR-3 | 存储属性的承载形态 | StorageProperty extends StateDecoratedVariable（存储属性即 @State 装饰变量：mkRef/mkNewLink/makeStorageLink 派生 + 订阅计数 + FinalizationRegistry 自动解订阅） | 方案一：独立存储包装类（与装饰变量体系分离） | 复用 @State 通知链与 watch 基础设施（单一实现点）；订阅计数天然支持 delete/clear 保护 | Feat-01 R-3/R-9/R-10 |
| ADR-4 | 持久化的分支与序列化 | persistProp 四路分支（已持久化 false/存量/磁盘/默认）；简单类型/枚举 JSON 直通、对象类型 toJson/fromJson（缺失警告 + 兜底）；TypedMap key→Class 类型锁定 | 方案一：统一 toJson 必填；方案二：全类型 stringify | 简单类型零配置可用（多数场景）；类型化键表防类型漂移；兜底保证可用性（显式警告） | Feat-03 全部 AC |
| ADR-5 | Environment 键集合策略 | 固定 6 key 触达 AniEnvironment 后端；非固定 key 用默认值；后端异常值回退默认值 | 方案一：任意 key 查询后端；方案二：注册式键扩展 | 固定集合与动态侧语义对齐且后端契约稳定；扩展需求由 V2 体系承接 | Feat-04 全部 AC |
| ADR-6 | 联动 Link 的复用语义 | resetOnReuse 空实现（按 key 绑定跨复用有效——存储 key 不随父组件变化） | 方案一：复用时重查重绑（@Link 源重绑范式） | 存储键与组件树拓扑无关（全局/页面命名空间）；重绑反而引入不必要的状态迁移 | Feat-05 AC-1.4 |
| ADR-7 | PropRef 的同步与回环防护 | 双通道（onChange 订阅存储侧 + storageWatchFunc 订阅本地对象属性）；updateValueFromStorage 三步（解订阅→写→重订阅）；本地 set 不回写存储（可变引用语义） | 方案一：本地 set 回写存储（Prop 语义）；方案二：仅存储→本地单向 | 可变引用免深拷贝为 PropRef 存在价值；三步防「对象属性 watch → 存储回写 → 再触发」回环 | Feat-05 AC-2.3~2.5 |
| ADR-8 | @StorageProp 的契约定位 | 公共 SDK 不声明 @StorageProp/@LocalStorageProp；仓内保留无行为占位 | 方案一：SDK 补声明（对齐动态侧）；方案二：删除占位 | 静态公共契约收敛（@StoragePropRef/@StorageLink 双轨覆盖语义）；占位维持仓内类型完整性 | Feat-05 AC-3.1/3.2；风险表显式记录 |
| ADR-9 | 版本标注基准 | 全部 @since 以公共 SDK 为准（23 static）；仓内镜像 @since 20 注释滞后不采信 | 方案一：以仓内注释为准 | SDK 声明为公共契约唯一权威源（冲突解决规则） | 全部 Feat 兼容性声明 |

## 设计骨架

### 骨架范围

| 骨架项 | 目标 | 不包含 | 验证方式 |
|--------|------|--------|----------|
| LocalStorage 基座 | 键语义/订阅派生/保护删除/GC 解订阅 | V2 存储（07-02-13） | VM-1~VM-5（Feat-01） |
| AppStorage 单例与双路径 | const 形态/跨前端双存储/降级 | 桥完整契约（07-02-14） | VM-1~VM-4（Feat-02） |
| 持久化 | 四路分支/序列化矩阵/原生桥/AreaMode | PersistenceV2（07-02-13） | VM-1~VM-4（Feat-03） |
| 环境变量 | 6 key 扇出/回退/批量 | V2 Env 体系（07-02-11+） | VM-1~VM-3（Feat-04） |
| 联动装饰器 | 四工厂/Link key 绑定/PropRef 双通道/Prop 占位 | @Link 通用行为（07-02-08） | VM-1~VM-5（Feat-05） |

### 骨架 Spec 拆分

| Task ID | 目标 | 受影响文件 | AC |
|---------|------|------------|-----|
| TASK-SKELETON-1~5 | 固化 LocalStorage/AppStorage/PersistentStorage/Environment/联动装饰器行为规格 | `07-frontend/02-state-management/10-static-v1-app-state/Feat-01-localstorage-page-storage-spec.md` 至 `Feat-05-storage-link-decorators-spec.md` | 各 Feat AC 全集 |

## 后续 Task 拆分

| Task ID | 目标 | 受影响文件 | 依赖 |
|---------|------|------------|------|
| TASK-01 | 已有实现补录：登记静态 V1 应用存储 Feat-01~05 spec 并建立 design 基线 | `07-frontend/02-state-management/10-static-v1-app-state/Feat-01-localstorage-page-storage-spec.md` 至 `Feat-05-storage-link-decorators-spec.md`、`design.md` | 无 |
| TASK-02 | 测试补录：保护删除矩阵（refCount 门控）、persistProp 四路分支、序列化三分支、联动 TypeError、PropRef 防回环、Environment 异常值回退专项用例 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/` 同目录测试、`src/stateManagement/tests/` | TASK-01 |

## API 签名、Kit 与权限

### 新增 API

| API 签名 | 类型 | Kit | d.ts 位置 | 权限要求 | SysCap |
|----------|------|-----|-----------|----------|--------|
| `class LocalStorage`（constructor/has/keys/size/get/set/setOrCreate/ref/setAndRef/link/setAndLink/delete/clear） | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/storage/localStorage.static.d.ets:38-212` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `const AppStorage: LocalStorage` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/storage/appStorage.static.d.ets:30-32` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `class PersistentStorage`（persistProp/persistProps/deleteProp/keys 静态方法） | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/storage/persistentStorage.static.d.ets:27-110` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `class Environment`（envProp/envProps/keys 静态方法） | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/storage/environment.static.d.ets:27-90` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `interface AbstractProperty<T>` / `interface SubscribedAbstractProperty<T>` / `type OnChangeType<T>` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/storage/storageProperty.static.d.ets:28-123` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `@interface StorageLink/@interface LocalStorageLink { property: string; }` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:132-152`、`:178-198` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `@interface StoragePropRef/@interface LocalStoragePropRef { property: string; }` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:109-130`、`:154-176` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `IStateMgmtFactory.makeStorageLink/makeLocalStorageLink/makeStoragePropRef/makeLocalStoragePropRef` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1287-1332` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `type ToJSONType<T>`/`type FromJSONType<T>`/`interface PersistPropsOptions<T>`/`interface EnvPropsOptions` | Public | ArkUI（@kit.ArkUI） | `persistentStorage.static.d.ets:88-110`、`environment.static.d.ets:29-34` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `StorageBase`/`StorageProperty`/`InteropStorageBase`/`AniStorage`/`AniEnvironment`/`StorageLinkDecoratedVariable`/`StoragePropRefDecoratedVariable`/`IStoragePropDecoratedVariable` | InnerApi（仓内契约，公共 SDK 未声明） | 无 | `storage/storageBase.ts:28`、`interop/interopStorage.ts:43`、`decoratorImpl/decoratorStorageLink.ts:25` 等 | 无 | N/A |

### 变更/废弃 API

| 原有 API | 变更类型 | 新 API | 迁移说明 |
|----------|----------|--------|----------|
| 无 | 无 | 无 | 本域为已有实现补录，未变更或废弃既有 API |

## 构建系统影响

### BUILD.gn 变更

```text
文件路径：无变更
变更说明：本域为已有实现补录。存储/装饰器/互操作源随 koala_projects/arkoala-arkts 既有 BUILD 链路
编译（arkui-ohos 模块内），本域无新增/修改构建目标。
```

### bundle.json 变更

无变更。本域不新增部件、不修改依赖关系。

## 可选设计扩展

### 架构图

#### 静态 V1 应用存储体系架构图（Feat-01~05）

```mermaid
graph TB
    subgraph 应用源码
        A1["AppStorage.get/set 等"]
        A2["PersistentStorage.persistProp"]
        A3["Environment.envProp"]
        A4["@StorageLink/@LocalStorageLink<br/>@StoragePropRef/@LocalStoragePropRef"]
    end
    subgraph 联动层
        B1["联动工厂（stateMgmtFactory）<br/>失败 TypeError"]
        B2["StorageLinkDecoratedVariable<br/>key 绑定穿透"]
        B3["StoragePropRefDecoratedVariable<br/>双通道"]
    end
    subgraph 存储层
        C1["LocalStorage 门面<br/>（多实例）"]
        C2["AppStorage = InteropAppStorage<br/>（const 单例）"]
        C3["PersistentStorage 静态门面<br/>+ TypedMap"]
        C4["Environment 静态门面<br/>6 固定 key"]
    end
    subgraph 基座层
        D1["StorageBase repoAllTypes<br/>StorageProperty=State 子类"]
        D2["InteropStorageBase<br/>interopStorage_ 懒镜像"]
    end
    subgraph 原生与互操作
        E1["AniStorage/AniEnvironment<br/>ArkUIAniModule"]
        E2["动态前端存储<br/>bindStaticAppStorage"]
    end
    A1 --> C2
    A2 --> C3
    A3 --> C4
    A4 --> B1 --> B2
    B1 --> B3
    C1 --> D1
    C2 --> D2
    C3 --> C1
    C4 --> C1
    B2 --> D1
    B3 --> D1
    D2 --> D1
    D2 --> E2
    C3 --> E1
    C4 --> E1
```

#### PropRef 双通道防回环时序图（Feat-05）

```mermaid
sequenceDiagram
    participant Store as 存储侧 AbstractProperty
    participant PR as StoragePropRefDecoratedVariable
    participant Obj as 本地观测对象
    Note over Store: 存储值变更
    Store->>PR: onChange → onStorageObjChanged
    PR->>PR: updateValueFromStorage
    PR->>Obj: removePrivateWatchSubscription
    PR->>PR: set(存储最新值)（本地写入+watch）
    PR->>Obj: addPrivateWatchSubscription
    Note over Obj: 防对象属性 watch 回环
    Note over Obj: 对象属性级变更
    Obj->>PR: storageWatchFunc_ → onStorageObjPropChanged
    PR->>PR: 引用相等？短路返回
    PR->>PR: 不等 → updateValueFromStorage
```

### 数据流/控制流

| 步骤 | 调用方 | 被调用方 | 数据/接口 | 说明 |
|------|--------|----------|-----------|------|
| 1 | UIPlugin 产物 | 联动工厂 | makeXxx(owner, propName, varName, initValue, watchFunc?) | 联动变量创建（失败 TypeError） |
| 2 | 联动工厂 | LocalStorage.__makeStorageLink | StorageBase.makeStorageLink | StorageProperty 源绑定 + 订阅计数 |
| 3 | 存储门面 | StorageBase | Map 仓储（createAndSet/update/get/ref/delete） | 键语义与保护删除 |
| 4 | AppStorage API | InteropStorageBase | 静态优先 → 动态懒镜像 | 跨前端双路径 |
| 5 | persistProp | AniStorage | _PersistentStorage_Get/Set/Has/Delete/Clear | 磁盘 IO（EL1-EL5） |
| 6 | AppStorage.ref().onChange | 写盘回调 | 序列化矩阵写盘 | 值变更自动持久化 |
| 7 | envProp | AniEnvironment + AppStorage.setAndRef | 6 key 扇出注入 | 设备环境变量 |
| 8 | PropRef 双通道 | onChange/storageWatchFunc_ | updateValueFromStorage 三步 | 防回环同步 |

### 数据模型设计

#### 存储基座模型（Feat-01/02）

```typescript
// frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:28-110
class StorageProperty<T> extends StateDecoratedVariable<T> implements IDecoratedV1Variable<T>, IPropRefCounter {
    private refRegistrations_: Set<WatchIdType>;             // 订阅计数（delete/clear 保护）
    private finalizationRegistry_: FinalizationRegistry<WatchIdType>; // GC 自动解订阅
    mkRef(key): AbstractProperty<T>;                          // ref 派生
    mkNewLink(key): SubscribedAbstractProperty<T>;            // link 派生（deprecated）
    makeStorageLink(owner, key, varName, decoratorName, watchFunc?): StorageLinkDecoratedVariable<T>;
}
class StorageBase {
    private repoAllTypes: Map<string, DecoratedVariableBase>; // 键→StorageProperty 仓储
}
// 跨前端（interop/interopStorage.ts:43-48）
class InteropStorageBase extends StorageBase {
    protected interopStorage_: Map<string, InteropStorageValue>; // 动态侧 key 懒映射
    protected totalKeys_: Set<string>;                           // keys/size 并集缓存
}
```

#### 持久化类型模型（Feat-03）

```typescript
// frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:68-106
class TypedMap {
    private key2Type_: Map<string, Class>;            // key→类型锁定
    private key2Value_: Map<string, IStorageProperty>; // key→ref 引用
}
enum AreaMode { EL1=0, EL2=1, EL3=2, EL4=3, EL5=4 }    // 加密级别（:22-28）
```

### 算法与状态机

#### persistProp 四路分支状态机（Feat-03）

```mermaid
stateDiagram-v2
    [*] --> persistProp
    persistProp --> 已持久化拒绝: TypedMap 命中（false）
    persistProp --> 存量持久化: AppStorage.has(key)
    persistProp --> 磁盘回填: 磁盘有值
    persistProp --> 默认创建: 两侧均无
    磁盘回填 --> 序列化矩阵: 简单直通/自定义/parseUpdate
    默认创建 --> setOrCreate: 默认值即刻写盘
    存量持久化 --> 注册写盘回调
    序列化矩阵 --> 注册写盘回调
    setOrCreate --> 注册写盘回调
    注册写盘回调 --> [*]: onChange → 磁盘
```

### 测试性设计

| 测试层级 | 测试目标 | Mock 策略 | 验证方式 |
|----------|----------|-----------|----------|
| 单元测试（Panda SDK） | 存储读写/订阅派生/持久化分支 | storage 同目录测试 + uiplugin 系列 | `tests/Makefile:143-163` 链路 |
| 互操作桩测试 | 双存储镜像行为 | `mock/` 互操作桩 | 跨前端联动用例归 07-02-14 域承接 |
| 代码走查 | 双路径/防回环/回退矩阵 | 无 Mock | 各 Feat VM 表走查项 |
| 测试补录规划 | 保护删除/TypeError/序列化兜底/环境回退 | 无 Mock | TASK-02 承接 |

## 详细设计

### LocalStorage 门面与 StorageBase 基座（Feat-01）

`LocalStorage`（`storage/localStorage.ts:35`）持 `InteropStorageBase` 实例（:36），全部方法委托基座：构造（:55-78）Record/entries 双形态逐 key `setOrCreate`（null/undefined 跳过、异常 console.error 吞掉）；`get/set/setOrCreate/has/keys/size`（:89-164）对应 StorageBase Map 语义（get 走 rawGet 无依赖记录、set 仅更新已存在键、createAndSet 恒 true）；`ref/setAndRef`（:175-203）派生 AbstractProperty（mkRef get/set 闭包穿透 StorageProperty）；`link/setAndLink`（:217-236）deprecated 派生 SubscribedAbstractProperty；`delete/clear`（:254-270）经 refCount 保护（`storageBase.ts:196-229`：refCount>0 拒绝）。`StorageProperty`（`storageBase.ts:28`）extends StateDecoratedVariable——mkRef（:40-48）/mkNewLink（:50-58）/makeStorageLink（:60-83）三种派生 + `registerWatchToStorageSource`（:85-91）订阅注册（FinalizationRegistry 注册 + refRegistrations_ 计数）+ `__unregister`（:93-96）。`AbstractProperty`（`storageProperty.ts:36`）onChange（:67-92）单回调语义：注册清旧装新 + 首次注册源订阅（tempWatchId）；undefined 清除 + 解注册。

### AppStorage const 单例与跨前端双存储（Feat-02）

`AppStorage = new InteropAppStorage()`（`storage/appStorage.ts:25`）；`InteropAppStorage extends LocalStorage`（`interop/interopStorage.ts:700-705`）构造替换 store_ 为 `InteropAppStorageBase`——构造期 `BindDynamicStorage()`（:627-630）经全局 `bindStaticAppStorage` 注册 13 个互操作回调（:683-696：动态侧访问静态的 getValue/removeValue/getSize/getKeys + key 通知 addKeyFunc/removeKeyFunc/clearKeyFunc/checkClearKeyFunc + 静态侧访问动态的 setGetValueFunc 等四闭包装配）。双存储协议（设计注释 :26-39）：静态优先路径（`has/keys/size` :221-268 静态 Map 命中即真、并集返回；`get/ref/link/set/setOrCreate/setAndRef/delete/clear` :280-566 静态命中即路径）+ 动态兜底（`getStoragePropertyFromDynamic` :191-218：动态 ObservedPropertyPU 经 getUnmonitored 取原始值 → makeV1Observed 建静态镜像 → 双向闭包装载（动态对象 _setInteropValueForStaticState/_notifyInteropFireChange + 静态 setProxyValue/addWatch(notifyProxy)））；反向（`getStoragePropertyForDynamic` :164-188：静态 StorageProperty 经 createStateVariable 建动态代理 setProxy/setProxyValue）。

### PersistentStorage 门面与 AniStorage 桥（Feat-03）

`PersistentStorage`（`storage/persistentStorage.ts:153`）静态门面 + 懒单例（getOrCreate :167-175）。`persistProp`（:192-199）→ `persistPropInternal`（:222-280）四路：TypedMap 命中 false（:234-239）→ AppStorage 存量 `__startToPersistStorageProperty`（:241-248）→ 磁盘 `__readFromDiskSetAndPersist`（:335-389：简单类型 `JSON.parse<T>(json, ttype)` / fromJson 自定义 / `JSON.parseUpdate` 合并容错，异常 catch false）→ 默认 `__createNewAndPersist`（:324-330）。简单类型判定（:157-165 simpleTypeSet 七类型 + :218-232 BaseEnum/isSimpleOrEnumType 且无自定义函数）。`__startToPersistStorageProperty`（:393-432）：`AppStorage.ref(key)` 取引用 + `onChange(writeToDiskOnChange)` 注册写盘回调（key 一致性校验 + 序列化矩阵：简单直通 / toJson→stringifyJsonElement / 警告 + stringify 兜底）+ TypedMap 登记（:399、:430）。`AniStorage`（:108-124）五方法映射 `ArkUIAniModule._PersistentStorage_*`；`areaModeToInt`（:126-145）EL1-EL5→0-4（undefined→-1）。`deleteProp`（:290-299）双删（AniStorage + TypedMap，TypedMap.delete :92-101 附带解除 AppStorage 订阅注册）。

### Environment 门面与 6 key 扇出（Feat-04）

`Environment`（`storage/environment.ts:60`）静态门面 + 懒单例（:89-97）。`envProp`（:99-101）→ `envPropInternal`（:103-145）：AppStorage 已有 key 返回 false（:104-106）；固定 key switch 六分支经 AniEnvironment 原生方法取值（:108-132：colorMode 经 ColorModeMap（:77-80 0/1→LIGHT/DARK）、layoutDirection 经 LayoutDirectionMap（:72-76 '0'/'1'/'2'→RTL/LTR/Auto）、fontWeightScale `Math.round(x*100)/100` 圆整 :121）；非固定 key 用默认值（default :130-132）；异常值（undefined/-1/''）回退默认值（:134-136）；`AppStorage.setAndRef` 注入 + props_ 登记（:138-144）。`envProps`（:147-153）批量转发；`keys`（:155-161）已注入键集合；`aboutToBeDeleted`（:82-87）逐 key AppStorage.delete + 清空 props_。

### 存储联动装饰器（Feat-05）

工厂（`base/stateMgmtFactory.ts:528-615`）：`makeStorageLink`（:528-548）经 `AppStorage.__makeStorageLink`（初始值 makeV1Observed 包装），失败抛 TypeError（:543-546 注释 'error of unutilized variable can not be recovered, must throw'）；`makeLocalStorageLink`（:550-572）经 `owningView.__getLocalStorage__Internal()`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:630`）同构；`makeStoragePropRef`（:574-593）经 `AppStorage.__makeStoragePropRef`（`storage/localStorage.ts:292-295` setAndRef 语义）构造 `StoragePropRefDecoratedVariable`；`makeLocalStoragePropRef`（:595-615）同构。`StorageLinkDecoratedVariable`（`decoratorImpl/decoratorStorageLink.ts:25`）extends LinkDecoratedVariable（decorator 名标注 + propertyNameInAppStorage_ 记录）：`resetOnReuse` 空实现（:51-54 注释 key 绑定跨复用有效）、`aboutToBeDeletedInternal`（:55-58）先解注册存储订阅。`StoragePropRefDecoratedVariable`（`decoratorImpl/decoratorStoragePropRef.ts:37`）：构造（:45-69）双值域（backing_ + backingStorageValue_）+ 双通道（onChange(onStorageObjChanged) 订阅存储侧 + storageWatchFunc_ 订阅本地对象属性级（@Observed 类 :129-130 / 代理 handler :131-134 两形态））；`updateValueFromStorage`（:117-121）三步防回环；`onStorageObjPropChanged`（:71-76）引用相等短路；本地 set（:99-115）不回写存储；`resetOnReuse`（:82-85）存储重拉；删除（:150-158）onChange(undefined) + 解双订阅。`StoragePropDecoratedVariable`（`decoratorStorageProp.ts:18-35`）占位无行为（公共 SDK 未声明 @StorageProp）。

## 风险和开放问题

| 项 | 类型 | 影响 | 处理方式 | Owner |
|----|------|------|----------|-------|
| 公共静态 SDK 未声明 @StorageProp/@LocalStorageProp（仓内占位实现保留） | API | 中 | 规格显式记录偏差（Feat-05 兼容性声明 + ADR-8）；只读语义迁移指引固化（@StoragePropRef/@StorageLink）；SDK 是否补声明为独立事务 | ArkUI SIG |
| 仓内镜像 @since 20 注释与 SDK @since 23 static 偏差 | 维护 | 低 | 一律以 SDK 为准（ADR-9）；规格版本标注统一 23 static | ArkUI SIG |
| 保护删除/联动 TypeError/序列化兜底/环境回退等路径现无专项 ut | 测试 | 低 | 测试补录任务承接（TASK-02） | ArkUI SIG |
| InteropStorageBase 的未完结注释（setAndRef/setAndLink 存在源码待办标记 'finalization reg link'，`interopStorage.ts:463`、`:512`） | 架构 | 低 | 现状实现即规格（refCount 经 registerWatchToStorageSource 显式路径维护）；finalization 补全列为后续演进 | ArkUI SIG |
| 动态/静态两侧持久化磁盘后端实例一致性（混用时数据隔离） | 兼容 | 低 | 跨范式混用建议以一侧 persistProp 为准（单一写入源）；原生后端一致性为引擎侧事务 | ArkUI SIG |
| PersistentStorage 类型化键表与 AppStorage 键空间共享（delete 冲突语义：持久化订阅计入 refCount 使 delete 被保护） | 架构 | 低 | 现状实现即规格（保护优先）；deleteProp 为停止持久化的正确路径（Feat-03 R-13） | ArkUI SIG |
| 简单类型路径显式忽略 toJson/fromJson（`persistentStorage.ts:257-258`）——同时提供自定义函数与简单类型时自定义函数被跳过 | 边界 | 低 | 现状实现即规格（简单类型直通优先）；规格 R-7/R-8 显式记录优先级 | ArkUI SIG |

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
