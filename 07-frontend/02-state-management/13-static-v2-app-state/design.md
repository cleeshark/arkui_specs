# 架构设计

> 07-02-13 静态V2应用内状态管理功能域的架构设计文档。本域覆盖 ArkUI 静态前端（ArkTS 1.2 / arkoala / Panda VM）对 V2 应用级存储的适配：AppStorageV2 内存全局存储（静态门面 + InteropAppStorageV2 跨前端互通 + AppStorageV2Impl 内存 Map）、PersistenceV2 磁盘持久化（双 Map 体系 + AreaMode EL1-EL5 + StoragePropertyV2 tracked-ref 自动追踪 + V2CollectionCoder 序列化）。本文档在域占位基线上按 5B 增量合并方式并入 Feat-01~02 的架构内容。

## 设计元数据

| 字段 | 内容 |
|------|------|
| Design ID | DESIGN-Func-07-02-13 |
| 关联需求 | 已有能力补录（无独立 requirement.md） |
| 关联 Epic | 无 |
| 目标 Feature | Feat-01（AppStorageV2 内存全局存储）、Feat-02（PersistenceV2 磁盘持久化与 V2CollectionCoder） |
| 复杂度 | 高 |
| 目标版本 | 静态范式 API 26.0.0 起（`@since 26.0.0 static`）；动态范式对照基线见 07-02-06 |
| Owner | ArkUI SIG |
| 状态 | Baselined（已有实现补录） |
| FuncID | 07-02-13 |
| 源码根 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorageV2.ts`、`storage/persistenceV2.ts`、`storage/v2CollectionCoder.ts`、`interop/interopStorageV2.ts` |
| SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/storage/appStorageV2.static.d.ets:30-85`、`persistenceV2.static.d.ets:32-220`（@since 26.0.0 static），经 `@ohos.arkui.stateManagement.static.d.ets` barrel 重导出 |
| 测试入口 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginAppStorageV2.ts`、`uipluginPersistentStorageV2.ts`（Panda SDK make 链路） |
| 前置依赖 | 07-02-06（V2 应用存储 — 动态前端语义基线）、07-02-10（V1 应用存储 — AniStorage 桥/StorageHelper 共享）、07-02-11/12（V2 组件/数据对象 — tracked-ref 与冲刷链共享） |
| 下游影响 | 07-02-14（互操作 — bindStaticAppStorageV2 桥完整契约） |
| 关键错误码 | 无专属错误码；primitive 拒绝/creator 缺失/类型不匹配/重复键/不支持类型抛运行时 Error；持久化错误经 notifyOnError 三 reason（Quota/Serialization/Unknown）回调 |

## 需求基线

| 项 | 补充说明 |
|----|----------|
| 能力边界 | 静态 V2 应用存储 = AppStorageV2（Feat-01）+ PersistenceV2/V2CollectionCoder（Feat-02）；不含 V1 存储（归 07-02-10）、互操作桥完整契约（归 07-02-14） |
| 语义基线 | 与动态前端（07-02-06）语义对齐：connect 单例语义/primitive 拒绝/globalConnect AreaMode/autoSave/V2CollectionCoder 原型链序列化 |
| 实现通道独立性 | 存储主体在 `stateManagement/storage/`（V2 独立文件）；磁盘 IO 复用 V1 AniStorage 桥；跨前端经 InteropAppStorageV2 |
| 公共契约 | AppStorageV2/PersistenceV2/ConnectOptions/PersistenceErrorCallback 等为公共 ArkTS API（@kit ArkUI）@since 26.0.0 static |

## 上下文和现状

### 涉及仓和模块

| 仓库 | 补充架构说明 |
|------|--------------|
| arkui_ace_engine | `storage/appStorageV2.ts:23-165`（门面 + AppStorageV2Impl）、`storage/persistenceV2.ts:102-1137`（PersistenceV2 门面 + PersistenceV2Impl + StoragePropertyV2 + StorageHelper）、`storage/v2CollectionCoder.ts:1085-1120`（序列化编解码）、`interop/interopStorageV2.ts:21-153`（跨前端桥）、`storage/persistentStorage.ts:108-145`（AniStorage 桥复用）、`base/observeSingleton.ts:125-265`（ID 段路由 + persistence 脏集冲刷）、`tests/`（V2 存储用例） |
| interface/sdk-js | `api/arkui/stateManagement/storage/appStorageV2.static.d.ets`、`persistenceV2.static.d.ets`（公共契约） |
| 外部模块 | `@ohos.app.ability.contextConstant`（AreaMode）、`jsonx`（JsonElement）、`std/concurrency`（AtomicInt） |

### 调用链层级分析

| 层 | 模块 | 职责 | 修改类型 |
|----|------|------|----------|
| L1 应用源码层 | AppStorageV2.connect、PersistenceV2.connect/globalConnect | V2 存储声明 | 已有实现补录（Feat-01/02 规格化） |
| L2 SDK 声明层 | `storage/appStorageV2.static.d.ets`、`persistenceV2.static.d.ets` | 存储类公共契约（@since 26.0.0 static） | 只读契约对照 |
| L3 门面层 | `storage/appStorageV2.ts:23-43`、`storage/persistenceV2.ts:102-147` | 静态门面（单例懒加载委托） | 已有实现补录 |
| L4 实现层 | AppStorageV2Impl（:59-165）/PersistenceV2Impl（:321-1137） | 内存 Map/双 Map/校验/写盘调度 | 已有实现补录 |
| L5 跨前端桥层 | `interop/interopStorageV2.ts:21-153` | InteropAppStorageV2（bindStaticAppStorageV2 6 回调 + 双路径） | 已有实现补录（完整契约归 07-02-14） |
| L6 tracked-ref 层 | `StoragePropertyV2`（persistenceV2.ts:149-248） | 持久化属性 tracked-ref（0x30000000 + observable 值域） | 已有实现补录（Feat-02 规格化） |
| L7 序列化层 | `persistenceV2.ts:778-939` + `v2CollectionCoder.ts` | 三通道序列化 + 双格式恢复 | 已有实现补录（Feat-02 规格化） |
| L8 原生桥层 | AniStorage（persistentStorage.ts:108-124 复用） | 磁盘 IO（EL1-EL5） | 已有实现补录（V1 共享） |
| L9 路由冲刷层 | `base/observeSingleton.ts:138-139`、`:261-265` | Persistence 段路由 + onChangeObserved 冲刷 | 已有实现补录（与 07-02-11/12 共享） |
| L10 测试层 | `tests/uipluginAppStorageV2*`、`uipluginPersistentStorageV2*` | V2 存储回归 | 已有实现补录 |

> 检查结论：L1 至 L10 每层职责边界清晰——门面/实现/桥/tracked-ref/序列化/原生桥分层；AniStorage 与 ID 段路由为 V1/V2 共享单点；无跨层违规调用。

### 适用架构规则

| Rule ID | 适用原因 | 设计结论 | 验证方式 |
|---------|----------|----------|----------|
| OH-ARCH-LAYERING | 门面→实现→桥/tracked-ref→序列化→原生桥 | 单向调用；V2 存储独立文件体系 | 代码评审/依赖检查 |
| OH-ARCH-SUBSYSTEM | 依赖 contextConstant/jsonx/AniStorage | 仅声明接口消费 | 代码评审 |
| OH-ARCH-IPC-SAF | 磁盘 IO 经原生桥 | 不涉及 IPC/SA；EL1-EL5 透传 | N/A |
| OH-ARCH-API-LEVEL | V2 存储公共声明 | @since 26.0.0 static；无权限；SysCap SystemCapability.ArkUI.ArkUI.Full | API 评审/XTS |
| OH-ARCH-COMPONENT-BUILD | 源随 arkoala-arkts 模块编译 | 无新增构建目标 | 构建验证 |
| OH-ARCH-ERROR-LOG | 无专属错误码 | 运行时 Error + notifyOnError 三 reason 回调双态 | 单测/走查 |

## 不涉及项承接

| 维度 | 设计结论 |
|------|----------|
| V1 存储（LocalStorage/AppStorage/PersistentStorage/Environment/联动装饰器） | 归 07-02-10（已 Baselined） |
| 互操作桥完整契约（bindStaticAppStorageV2 装配时序、动态侧存储行为） | 归 07-02-14；本域仅固化 AppStorageV2 可见的双路径行为（Feat-01） |
| @Env/@CustomEnv 与 V2 环境变量体系 | 归后续域 |
| 原生侧持久化后端（EL 分区/加密） | 归引擎 NDK 域；本域经 AniStorage 桥消费 |
| V2CollectionCoder 编解码算法细节（类型注册表/集合展开） | 公共 API 契约（stringify/parse/restoreTo/isNewFormat）已固化于 Feat-02；算法内部归实现演进 |

## 关键设计决策

| 决策 ID | 问题 | 推荐方案 | 探索过的替代方案 | 取舍理由 | 影响 |
|---------|------|----------|------------------|----------|------|
| ADR-1 | AppStorageV2 形态 | 静态门面 + InteropAppStorageV2 单例（构造期绑定；connect 静态 miss 回退动态侧；remove 双删；keys 并集） | 方案一：const 实例（V1 AppStorage 形态） | V2 静态方法契约与动态侧一致（迁移零成本）；跨前端互通为 V2 默认能力 | Feat-01 全部 AC |
| ADR-2 | V2 存储类型约束 | 仅 class 对象（primitive 13 类拒绝）；module 档拒绝集合、global 档允许集合（defaultSubCreators 支撑还原） | 方案一：全档允许（类型还原不可靠） | 集合持久化需类名匹配重建（子对象 creator 映射）；module 档面向普通 class 的最小可靠面 | Feat-01 AC-1.1、Feat-02 AC-1.1/1.2 |
| ADR-3 | 持久化自动追踪 | StoragePropertyV2 tracked-ref（0x30000000 ID 段 + RenderingPersistentStorage 相位收集）经依赖图自动写盘 | 方案一：V1 式 ref.onChange 订阅 | 与 Computed/Monitor 共享 ID 段路由与帧循环冲刷（单一调度体系）；观测对象复用 V2 数据对象通道 | Feat-02 AC-2.1~2.3 |
| ADR-4 | 双 Map 与 AreaMode | module entriesMap_（无分区）/global globalEntriesMap_ + globalMapAreaMode_（默认 EL2）；'___keys_arr' 键数组元数据 | 方案一：单 Map + key 前缀 | module/global 语义分层（模块作用域 vs 全局作用域）；键数组使 keys/remove 无需全量扫描 | Feat-02 AC-1.5、AC-3.6 |
| ADR-5 | 序列化三通道 + 双格式 | [className, payload] 记录形态；toJson/JsonElementSerializable/V2CollectionCoder 三通道；新格式 parse/restoreTo + 旧格式 parseUpdate 双兼容 | 方案一：统一 toJson 必填；方案二：仅新格式 | 默认通道零配置（类与集合可序列化）；自定义通道覆盖特殊需求；旧格式兼容防数据丢失 | Feat-02 AC-3.1、AC-3.2 |
| ADR-6 | 错误契约双态 | notifyOnError 注册回调（三 reason + oldValue 不抛）；未注册抛 Error | 方案一：全部抛 Error；方案二：全部回调 | 生产环境可观测（回调）与开发环境快速失败（抛错）双模式 | Feat-02 AC-3.4 |
| ADR-7 | 重复 connect 失败模式 | 跨档重复抛 KEYS_DUPLICATE_（V1 persistProp 幂等 false 对照） | 方案一：幂等返回 false | V2 单实例语义下重复连接为配置错误（应显式暴露） | Feat-02 AC-1.4 |

## 设计骨架

### 骨架范围

| 骨架项 | 目标 | 不包含 | 验证方式 |
|--------|------|--------|----------|
| AppStorageV2 | connect/remove/keys + 跨前端双路径 | 桥完整契约（07-02-14） | VM-1~VM-3（Feat-01） |
| PersistenceV2 | 双 Map/AreaMode/自动追踪/autoSave/save | V1 持久化（07-02-10） | VM-1~VM-4（Feat-02） |
| V2CollectionCoder | 序列化三通道/双格式恢复 | 编解码算法内部 | VM-4（Feat-02） |

### 骨架 Spec 拆分

| Task ID | 目标 | 受影响文件 | AC |
|---------|------|------------|-----|
| TASK-SKELETON-1 | 固化 AppStorageV2 行为规格 | `07-frontend/02-state-management/13-static-v2-app-state/Feat-01-appstoragev2-memory-global-storage-spec.md` | AC-1.1 至 AC-2.5 全集 |
| TASK-SKELETON-2 | 固化 PersistenceV2/V2CollectionCoder 行为规格 | `07-frontend/02-state-management/13-static-v2-app-state/Feat-02-persistencev2-v2collectioncoder-spec.md` | AC-1.1 至 AC-3.6 全集 |

## 后续 Task 拆分

| Task ID | 目标 | 受影响文件 | 依赖 |
|---------|------|------------|------|
| TASK-01 | 已有实现补录：登记静态 V2 应用存储 Feat-01~02 spec 并建立 design 基线 | `13-static-v2-app-state/Feat-01-*.md`、`Feat-02-*.md`、`design.md` | 无 |
| TASK-02 | 测试补录：AreaMode 非法值/嵌套子对象恢复矩阵/错误回调双态/新旧格式兼容专项用例 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/` | TASK-01 |

## API 签名、Kit 与权限

### 新增 API

| API 签名 | 类型 | Kit | d.ts 位置 | 权限要求 | SysCap |
|----------|------|-----|-----------|----------|--------|
| `class AppStorageV2`（connect 双 overload/remove/keys） | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/storage/appStorageV2.static.d.ets:30-85` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `class PersistenceV2`（connect 双 overload/globalConnect/keys/notifyOnError/remove/save/configureBackend） | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/storage/persistenceV2.static.d.ets:157-220` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `interface ConnectOptions<T>` / `interface BaseConnectOptions<T>` / `type PersistenceErrorCallback` / `type StorageDefaultCreator<T>` / `type StorageDefaultSubCreators` | Public | ArkUI（@kit.ArkUI） | `persistenceV2.static.d.ets:34-155` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `class AppStorageV2Impl` / `class InteropAppStorageV2` / `class PersistenceV2Impl` / `class StoragePropertyV2` / `class StorageHelper` / `class V2CollectionCoder` | InnerApi（仓内契约） | 无 | `storage/appStorageV2.ts:59`、`interop/interopStorageV2.ts:21`、`storage/persistenceV2.ts:102`/`:149`/`:250`、`storage/v2CollectionCoder.ts:1085` | 无 | N/A |

### 变更/废弃 API

| 原有 API | 变更类型 | 新 API | 迁移说明 |
|----------|----------|--------|----------|
| 无 | 无 | 无 | 本域为已有实现补录，未变更或废弃既有 API |

## 构建系统影响

### BUILD.gn 变更

```text
文件路径：无变更
变更说明：本域为已有实现补录。V2 存储源随 koala_projects/arkoala-arkts 既有 BUILD 链路
编译（arkui-ohos 模块内），本域无新增/修改构建目标。
```

### bundle.json 变更

无变更。本域不新增部件、不修改依赖关系。

## 可选设计扩展

### 架构图

#### 静态 V2 应用存储架构图（Feat-01/02）

```mermaid
graph TB
    subgraph 应用
        A1["AppStorageV2.connect/remove/keys"]
        A2["PersistenceV2.connect/globalConnect<br/>save/remove/notifyOnError"]
    end
    subgraph 门面与实现
        B1["AppStorageV2 静态门面"]
        B2["PersistenceV2 静态门面"]
        C1["AppStorageV2Impl<br/>memorizedValues_ Map"]
        C2["PersistenceV2Impl<br/>entriesMap_ + globalEntriesMap_<br/>+ globalMapAreaMode_"]
    end
    subgraph 跨前端与追踪
        D1["InteropAppStorageV2<br/>bindStaticAppStorageV2"]
        D2["StoragePropertyV2 tracked-ref<br/>ID 0x30000000"]
        D3["ObserveSingleton<br/>persistence 脏集冲刷"]
    end
    subgraph 序列化与磁盘
        E1["toJsonWithType 三通道<br/>[className, payload]"]
        E2["V2CollectionCoder<br/>stringify/parse/restoreTo"]
        E3["AniStorage<br/>EL1-EL5 + ___keys_arr"]
    end
    A1 --> B1 --> C1
    B1 --> D1
    A2 --> B2 --> C2
    C2 --> D2 --> D3
    C2 --> E1 --> E2
    E1 --> E3
    D3 --> E1
</br>
```

#### PersistenceV2 连接与自动写盘时序图（Feat-02）

```mermaid
sequenceDiagram
    participant App as 应用
    participant PV2 as PersistenceV2Impl
    participant SP as StoragePropertyV2
    participant Obs as ObserveSingleton
    participant Disk as AniStorage
    App->>PV2: connect(ttype, key, creator)
    alt 内存已有
        PV2-->>App: 返回存量实例（类型校验）
    else 磁盘有值
        PV2->>Disk: get(key, areaMode)
        PV2->>PV2: 三通道恢复（restoreParsedValue/…）
        PV2-->>App: 返回恢复实例
    else 全新
        PV2->>SP: createDefaultValue（creator+校验+autoProxy）
        PV2->>Obs: addDirtyRef(SP)（调度首写盘）
        PV2-->>App: 返回默认实例
    end
    Note over SP: 观测值变更 fireChange
    SP->>Obs: addDirtyRef（0x30000000 段）
    Obs->>PV2: 帧循环 onChangeObserved
    PV2->>Disk: writeAllChangedToDisk（autoSave 门控）
</br>
```

### 数据流/控制流

| 步骤 | 调用方 | 被调用方 | 数据/接口 | 说明 |
|------|--------|----------|-----------|------|
| 1 | AppStorageV2 门面 | InteropAppStorageV2 | connect/remove/keys | 静态 miss 回退动态侧 |
| 2 | PersistenceV2 门面 | PersistenceV2Impl | connect/globalConnect | 双 Map + 校验 |
| 3 | connect 新建 | createDefaultValue | creator + checkType + autoProxy | 默认实例 |
| 4 | connectNewValue | ObserveSingleton | addDirtyRef + 键数组落盘 | 首写盘调度 |
| 5 | 观测值变更 | MutableStateMeta | fireChange → persistence 脏集 | 依赖图追踪 |
| 6 | 帧循环 | onChangeObserved | writeAllChangedToDisk | autoSave 自动写盘 |
| 7 | propertyWriter | toJsonWithType/AniStorage | 三通道序列化 + 分区写 | 磁盘 IO |
| 8 | 磁盘恢复 | restoreParsedValue | V2CollectionCoder.parse/restoreTo | 新旧双格式 |

### 数据模型设计

#### V2 存储 tracked-ref 与双 Map 模型（Feat-02）

```typescript
// frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:149-175、:366-371
class StoragePropertyV2<T> extends DecoratedVariableBase implements ITrackedDecoratorRef, IStorageKey, IStorageAutoSave {
    private backing_: IBackingValue<T> | T | undefined; // observable 值域/普通直存
    public id: RenderIdType;      // ≥ 0x30000000（原子分配）
    public key: string;
    public observable: boolean;
    public autoSave: boolean;
}
class PersistenceV2Impl {
    private entriesMap_: Map<string, DecoratedVariableBase>;        // module 路径
    private globalEntriesMap_: Map<string, DecoratedVariableBase>;  // global 路径
    private globalMapAreaMode_: Map<string, AreaMode>;              // global 分区
    private globalKeysArr_: Array<Set<string>>;                     // 5 分区键数组缓存
}
```

#### 序列化记录形态（Feat-02）

```text
[className, payload]
  className: getTargetClassName（解代理 + Array/Map/Set/Date 基名或类型短名）
  payload:   toJson() | JsonElementSerializable.toJSON() | V2CollectionCoder.stringify()
恢复: fromJson() | fromJSON() | 新格式 V2CollectionCoder.restoreTo | 旧格式 parseUpdate
```

### 算法与状态机

#### connect 路径判定状态机（Feat-02）

```mermaid
stateDiagram-v2
    [*] --> connect
    connect --> 类型档位校验: ttype
    类型档位校验 --> 抛错: 不支持类型
    connect --> 键校验: '___keys_arr'/isKeyValid
    键校验 --> undefined: 保留键或非法
    connect --> 交叉重复判定
    交叉重复判定 --> 抛错: 跨档已存在
    交叉重复判定 --> 返回存量: 同档存在（类型校验）
    connect --> 磁盘判定
    磁盘判定 --> 恢复路径: 磁盘有值
    磁盘判定 --> 创建默认: 两侧均无
    恢复路径 --> [*]
    创建默认 --> [*]: addDirtyRef 首写盘
</br>
```

### 测试性设计

| 测试层级 | 测试目标 | Mock 策略 | 验证方式 |
|----------|----------|-----------|----------|
| 单元测试（Panda SDK） | connect 矩阵/自动写盘计数/序列化恢复 | backendUpdateCountForTesting + instanceReset/instanceExists 助手 | `tests/uipluginAppStorageV2*.ts`、`uipluginPersistentStorageV2*.ts`（Makefile 链路） |
| 后端替换测试 | 自定义 IAniStorage | configureBackend 注入 | StorageHelper/键数组路径 |
| 代码走查 | 双路径/相位/错误双态 | 无 Mock | 各 Feat VM 表走查项 |

## 详细设计

### AppStorageV2 门面与跨前端（Feat-01）

`AppStorageV2`（`storage/appStorageV2.ts:23-43`）三静态方法委托 `InteropAppStorageV2.instance()`：构造期 `BindDynamicStorageV2`（`interop/interopStorageV2.ts:47-94`）经全局 `bindStaticAppStorageV2` 注册 6 回调（动态侧访问静态 getValue/removeKey/getKeys + 静态侧动态访问三闭包装配）。connect（:96-125）：primitive 13 类抛错（:97-112）→ isKeyValid → 静态 hasKey miss 时 `getDynamicValue_(key)` 动态回退（命中返回动态实例）→ `AppStorageV2Impl.connect`（首建：defaultCreator 必需 + checkTypeByInstanceOf + memorizedValues_ 存入；复连：checkTypeByType 后返回存量）。remove（:131-140）：静态 removeByInterop 优先（不存在 warn false）→ removeDynamicValue_ 删动态侧。keys（:142-152）：两侧并集。

### PersistenceV2 双 Map 与连接（Feat-02）

`PersistenceV2`（`storage/persistenceV2.ts:102-147`）门面委托 `PersistenceV2Impl.instance()`。connect（:411-475）：后端缺失 errorHelper → checkTypeIsValidClassObject（module 档 14 类拒绝）→ primitive 拒绝 → isPersistentKeyValid（'___keys_arr' Quota 拒绝 + isKeyValid）→ 跨档重复抛 KEYS_DUPLICATE_ → 同档 checkTypeByType 返回存量 → 磁盘有值 readValueFromDisk → createDefaultValue（creator + checkTypeByInstanceOf + isNotAValidClassObject + autoProxyObject）+ connectNewValue（propertyWriters_ 注册 + Map/类型登记 + addDirtyRef 首写盘 + storeKeyToPersistenceV2 键数组）。globalConnect（:477-557）：global 档类型校验 + key 缺省类型短名 + areaMode 映射（默认 EL2）+ defaultSubCreators 构建 classNameToCreator（接口运行时名补注册 :514-534）+ 磁盘恢复/创建双路径。

### StoragePropertyV2 与自动写盘（Feat-02）

`StoragePropertyV2`（:149-248）：tracked-ref（原子 ID 0x30000000 起 + weakThis/reverseBindings 注册 tracked registry）；构造按 isIObservedObject/接口代理判定 observable（观测值走 mkDecoratorValue 值域，普通对象直存）；get/set 按 observable 分流（观测路径 BackingValue.get(shouldAddRef)/set）。propertyWriter（:650-673）：startObservation（RenderingPersistentStorage 相位）→ toJsonWithType 序列化 → stopObservation → AniStorage.set（module 无分区/global 带 areaMode）→ backendUpdateCountForTesting++。自动写盘链：fireChange → addDirtyRef（observeSingleton.ts:138-139 Persistence 段）→ 帧循环 persistencePropRefsChanged_ → onChangeObserved（:628-630）→ writeAllChangedToDisk（:941-960，autoSave 门控 + 逐项异常处理）。save/remove/keys（:597-622、:588-595、:559-586）按双 Map 与键数组元数据执行。

### 序列化与错误契约（Feat-02）

toJsonWithType（:836-850）：`[className, payload]`（className 经 getTargetClassName :798-806 解代理 + 集合基名/类型短名；payload 三通道 toJson/JsonElementSerializable/V2CollectionCoder.stringify）。readValueFromDisk（:874-939）：fromJson 通道（fromJsonWithType :808-825 双校验 + autoProxyObject）/ JsonElementDeserializable 通道（fromJSON 协议）/ restoreParsedValue（:852-872 新格式 isNewFormat → parse + restoreTo（classNameToCreator 嵌套重建 + 错误回调）；旧格式 parseUpdateWithType :827-834）。恢复路径 connectNewValue(writeFlag=false) 不重复落盘。errorHelper（:1127-1136）双态：errorCB_ 注册时回调（key, reason, message, oldValue?）不抛；未注册抛 Error。reason 三值 Quota/Serialization/Unknown（:82-84）。

## 风险和开放问题

| 项 | 类型 | 影响 | 处理方式 | Owner |
|----|------|------|----------|-------|
| V2 存储类 SDK 版本为 @since 26.0.0 static——与仓内无版本注释差异，但晚于 V1（23）两代 | 兼容 | 低 | V2 存储为新体系（动态侧 API 12 起/静态 26 起）；规格以 SDK 为准 | ArkUI SIG |
| 重复 connect 跨档抛错（V1 幂等 false）——迁移应用需显式处理 | 兼容 | 低 | 迁移指引（V1 persistProp → V2 connect 前先 remove）；规格 R-3 显式记录 | ArkUI SIG |
| InteropAppStorageV2 动态未注册时默认闭包抛 'not implement'（静态 miss 触达场景） | 架构 | 低 | 纯静态场景不触达（hasKey 命中）；桥接装配时序归 07-02-14 | ArkUI SIG |
| '___keys_arr' 键数组与业务键冲突由 Quota reason 拒绝保护——但键数组损坏（磁盘异常）会使 keys/remove 退化 | 可靠性 | 低 | keys 异常路径 errorCB_ 回调返回空数组（:578-584）；键数组重建走 remove 全分区扫描兜底 | ArkUI SIG |
| V2CollectionCoder 旧格式（parseUpdate）与新格式并存——升级期数据兼容矩阵现无专项 ut | 测试 | 低 | 测试补录任务承接（TASK-02） | ArkUI SIG |
| AppStorageV2 实例强引用全局生命周期——remove 前实例不可回收（与 V1 AppStorage 同语义） | 内存 | 低 | 现状实现即规格；remove 为显式生命周期管理入口 | ArkUI SIG |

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
