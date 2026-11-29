# 架构设计

> 多级渲染管线功能域的架构设计文档，补录已有实现。本域聚焦子管线与多容器 VSync 协调机制，其余管线内部能力（dirty flag、UITaskScheduler、Modifier 路径等）属于 03-01-01 基本渲染管线域。

## 设计元数据

| 字段 | 内容 |
|------|------|
| Design ID | DESIGN-Func-03-01-02 |
| 关联需求 | 已有能力补录（无独立 requirement.md） |
| 关联 Epic | 无 |
| 目标 Feature | Feat-01 子管线与多容器 VSync 协调 |
| 复杂度 | 复杂 |
| 目标版本 | API 10 起支持（框架内部能力） |
| Owner | ArkUI SIG |
| 状态 | Baselined（已有实现补录） |

## 需求基线

| 项 | 补充说明 |
|----|----------|
| 核心目标 | 子管线实例创建注册（isSubPipeline/parentPipeline/AttachSubPipelineContext）、多实例 VSync fan-out 协调、跨管线 Touch 坐标偏移、后台 RequestFrame 门控、7 类子管线类型分类差异 |
| P0 AC | 子管线创建与注册；VSync fan-out 分发；Touch 坐标偏移；后台门控；子管线类型分类 |

## 上下文和现状

### 涉及仓和模块

| 仓库 | 模块/路径 | 当前职责 | 本 Feature 影响 |
|------|-----------|----------|----------------|
| ace_engine | `frameworks/core/pipeline/pipeline_base.h` | PipelineBase 定义 isSubPipeline_/parentPipeline_ 子管线标记和父管线引用 | 子管线标记机制 |
| ace_engine | `frameworks/core/pipeline_ng/pipeline_context.h/cpp` | NG::PipelineContext 主管线编排、FlushVsync 流程、SetParentPipeline 覆写（:8972） | 主管线编排 |
| ace_engine | `frameworks/core/common/frontend.h` | Frontend::AttachSubPipelineContext 注册子管线 | 子管线注册入口 |
| ace_engine | `frameworks/core/pipeline/base/render_sub_container.h` | RenderSubContainer::GetSubPipelineContext 桥接 Form/Plugin 子管线 | 子管线桥接 |
| ace_engine | `frameworks/core/common/rosen/rosen_window.cpp` | RosenWindow VSync 注册、multi-instance callback fan-out、RequestFrame 门控 | VSync 协调 |
| ace_engine | `frameworks/core/event/touch_event.h` | TouchEvent SetSubPipelineGlobalOffset 坐标偏移 | Touch 偏移 |
| ace_engine | `adapter/ohos/entrance/subwindow/subwindow_ohos.cpp` | 子窗口 SubWindow 实现：SetParentPipeline 接线（:485-515）与 VSync 请求透传 | 子窗口接线 |
| ace_engine | `frameworks/core/components_ng/pattern/form/form_pattern.h` | FormPattern — Form/Card 子管线 Pattern | 进程内子管线 |
| ace_engine | `frameworks/core/components/form/sub_container.h` | SubContainer — Form/Card 子管线容器，创建独立 PipelineContext | 进程内容器 |
| ace_engine | `frameworks/core/components_ng/pattern/plugin/plugin_pattern.h` | PluginPattern — Plugin 子管线 Pattern | 进程内子管线 |
| ace_engine | `frameworks/core/components/plugin/plugin_sub_container.h` | PluginSubContainer — Plugin 子管线容器 | 进程内容器 |
| ace_engine | `frameworks/core/components_ng/pattern/ui_extension/ui_extension_component/ui_extension_pattern.h` | UIExtensionPattern — UIExtension 子管线 Pattern，SessionWrapper IPC | 跨进程子管线 |
| ace_engine | `frameworks/core/components_ng/pattern/ui_extension/session_wrapper.h` | SessionWrapper — IPC Session 通信桥接 | 跨进程桥接 |
| ace_engine | `frameworks/core/components_ng/pattern/ui_extension/dynamic_component/dynamic_pattern.h` | DynamicPattern — DynamicComponent 子管线 Pattern | 隔离线程子管线 |
| ace_engine | `adapter/ohos/entrance/dynamic_component/dynamic_component_renderer_impl.h` | DynamicComponentRendererImpl — DC/Isolated UIContent 创建 | 隔离线程渲染器 |
| ace_engine | `frameworks/core/components_ng/pattern/ui_extension/isolated_component/isolated_pattern.h` | IsolatedPattern — IsolatedComponent 子管线 Pattern | 受限线程子管线 |
| ace_engine | `frameworks/core/common/container.h` | Container::IsSubContainer()/IsDynamicRender() 子管线类型标记 | 容器类型判定 |
| ace_engine | `frameworks/core/common/container_scope.h` | ContainerScope::MarkIsolatedThread() 隔离线程标记 | 隔离线程管理 |

### 调用链层级分析

| 层 | 模块 | 职责 | 修改类型 |
|----|------|------|----------|
| 子管线创建层 | AceContainer + SubWindow 实现 | 调用 SetIsSubPipeline/SetParentPipeline 接线（非构造函数） | 存量分析 |
| 注册层 | Frontend::AttachSubPipelineContext（基类空默认，Frontend 实现覆写） | AceContainer 调用，由具体 Frontend 承接 | 存量分析 |
| 桥接层 | RenderSubContainer::GetSubPipelineContext | Form/Plugin 子管线实例获取 | 存量分析 |
| VSync 层 | RosenWindow::Init | SetRequestVsyncCallback 中子窗口 RequestFrame 透传主窗口 | 存量分析 |
| VSync 独立层 | 子管线 RequestFrame | 子管线独立 VSync 请求（经透传到达 RS） | 存量分析 |
| Touch 层 | SetSubPipelineGlobalOffset | 跨管线 Touch 坐标偏移转换 | 存量分析 |
| 门控层 | RosenWindow::RequestFrame 三条件门控 + 后台配额 | forceVsync_/onShow_/HasBackgroundForceFlushQuota | 存量分析 |
| 窗口生命周期层 | RosenWindow::OnShow/OnHide | detached 分支恢复 STOP 态 | 存量分析 |
| 进程内类型层 | FormPattern/SubContainer + PluginPattern/PluginSubContainer | 进程内子管线创建与容器管理 | 存量分析 |
| 跨进程类型层 | UIExtensionPattern/SessionWrapper + SecurityUE/SecuritySessionWrapperImpl | 跨进程 IPC Session 通信 | 存量分析 |
| 隔离线程类型层 | DynamicPattern/DynamicComponentRendererImpl + IsolatedPattern | 隔离 Worker 线程 UIContent 创建 | 存量分析 |
| 容器类型标记层 | Container::IsSubContainer/IsDynamicRender + ContainerScope::MarkIsolatedThread | 子管线类型判定与线程隔离标记 | 存量分析 |

- [x] 调用链每一层都已覆盖
- [x] 每层职责边界清晰
- [x] 每层修改类型明确

### 适用架构规则

| Rule ID | 适用原因 | 设计结论 | 验证方式 |
|---------|----------|----------|----------|
| OH-ARCH-LAYERING | 子管线涉及 PipelineBase→Frontend→RosenWindow 单向调用 | 创建→注册→VSync 严格单向 | 代码评审 |
| OH-ARCH-SUBSYSTEM | 子管线跨渲染子系统（Form/Plugin/DynamicComponent） | 子管线嵌入父管线节点树 | 代码评审 |

## 不涉及项承接

| 维度 | 设计阶段处理方式 | 设计结论 |
|------|----------------|----------|
| 性能 | 展开设计 | 透传链路新增开销为一次函数转发；后台门控+配额限制后台恢复帧数（见 ADR-4 验证入口） |
| 安全与权限 | N/A | 框架内部能力，无权限 |
| 兼容性 | 保持 N/A | 框架内部，无版本差异 |
| API/SDK | N/A | 框架内部，无 SDK API |

### 系统服务依赖与平台条件

| 依赖 | 说明 | 生效条件 | 责任边界 |
|------|------|---------|---------|
| Window Manager（Rosen） | 子窗口创建与 RequestVsync 透传依赖 Rosen Window/RS | OHOS 平台（adapter/ohos） | Rosen 侧承接窗口与 VSync 供给 |
| Ability Runtime | 进程内子管线（Form/Plugin）挂接宿主 Ability Context | 宿主 Ability 存在 | 宿主容器承接；IsolatedComponent 显式传 nullptr（adapter/ohos/entrance/dynamic_component/dynamic_component_renderer_impl.cpp:210） |
| IPC Session | UIExtension/SecurityUE/PreviewUE 跨进程通信 | 跨进程类型专用 | SessionWrapper 承接（frameworks/core/components_ng/pattern/ui_extension/session_wrapper.h:58,81） |
| MMI（输入） | 跨管线 Touch/PointerEvent 转发 | 触摸/按键场景 | 事件分发经父管线；偏移见 ADR-3 |
| 平台条件 | 子窗口接线文件（subwindow_ohos.cpp 等）属 OHOS adapter | is_ohos_standard_system 的 OHOS 构建 | 非 OHOS 平台（preview）不含子窗口接线源集 |

### 多设备形态说明

子管线机制全部位于框架层与 OHOS adapter 层，无设备形态分支（手机/平板/折叠屏共享同一 `pipeline_ng`/`pattern`/`subwindow` 代码路径，无 `IsDevice*` 类条件分支）；设备差异来自窗口尺寸/多实例参数，不由本域逻辑区分。验证方式：源码审查确认无设备分支 + 既有 pipeline 单测回归（test/unittest/core/pipeline/pipeline_context_test_ng.cpp）。

## 关键设计决策

| 决策 ID | 问题 | 推荐方案 | 探索过的替代方案 | 取舍理由 | 影响 |
|---------|------|----------|-----------------|------|------|
| ADR-1 | 子管线如何建立父子关系 | 用 isSubPipeline_/parentPipeline_ 标记+指针，由 AceContainer/SubWindow 在容器初始化时接线（非构造函数） | 方案A：PipelineBase 子类化（创建子类 SubPipelineContext，增加维护复杂度）；方案B：独立 Pipeline 实例无关联（无法 VSync 协调） | 标记方式简单，共享大部分基础设施；接线点在容器层便于按场景控制 | 子管线共享父管线基础设施；接线分散在 adapter 层 |
| ADR-2 | 子管线如何获得 VSync | 子窗口 RequestFrame 经 SetRequestVsyncCallback 透传到主窗口 rsWindow_->RequestVsync；同窗口多容器经 callbacks_ 列表各自触发 | 每子窗口独立订阅 RS VSync（IPC 频次高） | 透传减少对 RS 的请求连接数；各管线仍各自进入自身 FlushVsync | 透传模型下子窗口帧请求时机独立，存在帧间偏移（见风险项） |
| ADR-3 | 跨管线 Touch 坐标如何转换 | SetSubPipelineGlobalOffset 偏移转换 | 方案A：每子管线独立坐标空间无转换（触摸定位错误）；方案B：管线间事件广播（性能开销大） | 像素级偏移简单高效 | 子管线坐标系相对于父管线有正确偏移 |
| ADR-4 | 后台管线如何防止浪费 VSync | RequestFrame 三条件门控（forceVsync_/onShow_/HasBackgroundForceFlushQuota）+ 后台配额消耗 | 方案A：始终订阅 VSync（后台功耗浪费）；方案B：仅生命周期开关无配额（后台恢复帧无上限） | 门控简单直接，配额限制后台恢复帧数 | 后台管线默认无 VSync 请求，配额内可恢复 |
| ADR-5 | 子管线 rootNode 如何挂载 | 子管线 rootNode 嵌入父管线节点树 | 方案A：独立渲染树（需要独立 RSRootNode，增加资源开销）；方案B：脱离父树（无法与父管线内容协同） | 嵌入父树保证子管线渲染在父管线节点树中 | 子管线节点仍是父管线树的子节点 |
| ADR-6 | 子管线类型如何分类 | 三类进程模型：进程内（Form/Plugin）、隔离线程（DC/Isolated）、跨进程（UIExtension） | 方案A：统一进程内模型（UIExtension 无法在进程内实现）；方案B：统一跨进程模型（Form/Plugin 不需要 IPC 开销） | 不同内容嵌入场景有本质架构差异，无法统一 | 各类型使用不同的 Pattern/Container/Session 类 |

### ADR 验证入口

> 每个 ADR 对应一个可重复执行或可静态复核的验证入口，预期结果即该 ADR 的成立条件。本设计为已有实现补录，不重复记录执行结果。

| 决策 ID | 验证入口 | 预期结果 | 关联 AC |
|---------|----------|----------|---------|
| ADR-1 | 读取 `frameworks/core/pipeline/pipeline_base.h:1220-1232,1731,1806`（setter 与字段）及接线点 `adapter/ohos/entrance/ace_container.cpp:3030`、`adapter/ohos/entrance/subwindow/subwindow_ohos.cpp:485-515`。 | 标记+弱引用指针成立，接线发生在容器初始化而非构造。 | Feat-01 AC-1.1, AC-1.5 |
| ADR-2 | 读取 `frameworks/core/components_ng/render/adapter/rosen_window.cpp:188-191`（透传）与 `frameworks/core/common/window.cpp:51-62`（callbacks_ 遍历）。 | 子窗口请求透传主窗口；同窗口多容器各自进入 FlushVsync，存在帧间偏移。 | Feat-01 AC-2.1, AC-2.2, AC-2.3 |
| ADR-3 | 读取 `frameworks/core/event/touch_event.h:199` 及调用侧偏移传递。 | SetSubPipelineGlobalOffset 提供子管线坐标系偏移。 | Feat-01 AC-3.1 至 AC-3.3 |
| ADR-4 | 读取 `frameworks/core/components_ng/render/adapter/rosen_window.cpp:293-336` 与 `frameworks/core/common/window.cpp:177-196`。 | 三条件门控 + 配额消耗/归零停用成立；Lock/Unlock 不承担门控。 | Feat-01 AC-4.1 至 AC-4.3 |
| ADR-5 | 读取 `frameworks/core/components_ng/render/adapter/rosen_render_context.cpp:5150-5218`（子节点挂载绘制）。 | 子管线渲染节点嵌入父管线节点树。 | Feat-01 AC-1.4 |
| ADR-6 | 读取各 Pattern/Container/Session 声明（frameworks/core/components_ng/pattern/form/form_pattern.h:121、frameworks/core/components_ng/pattern/plugin/plugin_pattern.h:31、frameworks/core/components_ng/pattern/ui_extension/ui_extension_component/ui_extension_pattern.h:104、frameworks/core/components_ng/pattern/ui_extension/dynamic_component/dynamic_pattern.h:46、frameworks/core/components_ng/pattern/ui_extension/isolated_component/isolated_pattern.h:35、frameworks/core/common/container.h:326/449、frameworks/core/common/container_scope.h:116-118）。 | 三类进程模型标记与分类成立。 | Feat-01 AC-5.1 至 AC-5.10 |

## 设计骨架

### 骨架范围

| 骨架项 | 目标 | 不包含 | 验证方式 |
|-------|------|--------|----------|
| 子管线创建与注册 | isSubPipeline/parentPipeline 标记与 AttachSubPipelineContext 注册 | dirty flag 管理（03-01-01） | 单元测试 |
| VSync 协调 | fan-out 分发与独立 RequestVsync | DisplaySync（03-01-01） | 单元测试 |
| Touch 偏移 | SetSubPipelineGlobalOffset 坐标转换 | 手势仲裁（04-04-06） | 单元测试 |
| 后台门控 | Lock/Unlock RequestFrame 门控 | FlushMessages（03-01-01） | 单元测试 |
| 子管线类型分类 | 7 类子管线进程/线程/渲染/事件模型差异 | 各类型内部实现细节 | 单元测试 |

### 骨架 Spec 拆分

| Task ID | 目标 | 受影响文件 | AC |
|---------|------|-----------|----|
| TASK-SKELETON-1 | 子管线与多容器 VSync 协调规格 | Feat-01 spec document | Feat-01 全部 AC |

## 后续 Task 拆分

| Task ID | 目标 | 受影响文件 | 依赖 |
|---------|------|-----------|------|
| TASK-1 | Feat-01 子管线与多容器 VSync 协调规格 | Feat-01 spec document | 无 |

## API 签名、Kit 与权限

### 新增 API

N/A — 框架内部能力，无新增 API。

### 变更/废弃 API

无变更或废弃 API。

## 构建系统影响

### BUILD.gn 变更

无新增 BUILD.gn target — 子管线机制属于已有源集。既有归属（构建影响清单）：

| 源文件 | 所属构建 target | 条件 |
|--------|----------------|------|
| `frameworks/core/pipeline/pipeline_base.cpp`、`pipeline_context.cpp`（Classic） | ace_engine Classic 源集（`frameworks/core/pipeline/BUILD.gn` 系列） | 非 ArkUI-X 旧管线 |
| `frameworks/core/pipeline_ng/pipeline_context.cpp`、`ui_task_scheduler.cpp` | NG 源集（`frameworks/core/pipeline_ng` 纳入 ace_engine NG 组件构建） | NG 构建 |
| `adapter/ohos/entrance/ace_container.cpp`、`subwindow/subwindow_ohos.cpp` | `adapter/ohos/entrance` source_set（ace_ohos_standard_entrance_* 模板，`adapter/ohos/entrance/BUILD.gn:18-30,243`） | OHOS standard system |
| `frameworks/core/components_ng/pattern/ui_extension/**`、`dynamic_component/**`、`isolated_component/**` | NG 组件 pattern 源集 | NG 构建 |
| `adapter/ohos/entrance/dynamic_component/dynamic_component_renderer_impl.cpp` | OHOS adapter 源集 | OHOS 平台 |

加载/部署责任：以上均随 ace_engine 部件（bundle.json `fwk_group`）打包，无独立部署单元；跨进程类型（UIExtension）的远端 Ability 由扩展进程侧部署，不在本仓。

### bundle.json 变更

无新增部件或依赖变更。

## 可选设计扩展

### 架构图

#### 子管线分类与嵌入模型

```mermaid
graph LR
    subgraph Host["宿主管线"]
        direction TB
        RW["RosenWindow<br/>VSync / RequestFrame"]
        PC["PipelineContext<br/>FlushVsync"]
        RN["rootNode_<br/>节点树"]
        RW --> PC --> RN
    end

    subgraph InProc["进程内"]
        direction TB
        F["Form<br/>SubContainer<br/>CardFrontend"]
        P["Plugin<br/>PluginSubContainer<br/>PluginFrontend"]
    end

    subgraph CrossProc["跨进程"]
        direction TB
        UE["UIExtension<br/>SessionWrapper<br/>IPC"]
        SE["SecurityUE<br/>SecuritySession<br/>IPC"]
    end

    subgraph IsoThread["隔离线程"]
        direction TB
        DC["DynamicComponent<br/>DCRendererImpl<br/>Worker"]
        IC["IsolatedComponent<br/>DCRendererImpl<br/>受限Worker"]
    end

    F -- "DrawDelegate<br/>RSSurfaceNode" --> RN
    P -- "DrawDelegate<br/>RSSurfaceNode" --> RN
    UE -- "RSSurfaceNode<br/>via Session" --> RN
    SE -- "RSSurfaceNode<br/>via Session" --> RN
    DC -- "RenderContext<br/>attach" --> RN
    IC -- "RenderContext<br/>attach" --> RN
```

**三类子管线差异对照：**

| 维度 | 进程内 (Form/Plugin) | 跨进程 (UIExtension) | 隔离线程 (DC/Isolated) |
|------|---------------------|---------------------|----------------------|
| PipelineContext | SubContainer 创建独立 PC | 无本地 PC（远程 Ability 进程） | UIContent 创建独立 PC（Worker线程） |
| 渲染挂载 | DrawDelegate / RSSurfaceNode → parentNode | RSSurfaceNode via IPC Session → parentNode | RenderContext attach → parentNode |
| 事件 | Touch dispatch + serialized gesture | IPC session sync/async forward | PointerEvent + Key transfer |
| Container 标记 | IsSubContainer=true | Normal host | IsDynamicRender=true, IsIsolatedThread=true |
| 线程 | 宿主 UI 线程 | 宿主 UI 线程（无本地渲染） | Worker / 受限 Worker 线程 |

#### VSync 协调与事件流

```mermaid
sequenceDiagram
    participant RS as Render Service
    participant RW as RosenWindow
    participant HP as 父管线 FlushVsync
    participant FP as Form/Plugin FlushVsync
    participant DP as DC/Isolated FlushVsync
    participant UE as UIExtension (远程进程)

    SW->>RW: 子窗口 RequestFrame（透传）
    RW->>RS: rsWindow_->RequestVsync
    RS->>RW: VSync callback
    RW->>HP: callbacks_ 逐容器触发 FlushVsync(ts)
    RW->>FP: FlushVsync(ts)（各自独立进入）
    RW->>DP: FlushVsync(ts)（各自独立进入）
    Note over UE: 宿主帧已包含 RSSurfaceNode 更新<br/>UIExtension 不在透传链路中

    HP->>HP: Build → Layout → Render → SendMessages
    FP->>FP: Build → Layout → Render → 子节点嵌入 parentNode
    DP->>DP: Build → Layout → Render → 子节点嵌入 parentNode
    HP->>RS: RS commit

    Note over RW: 后台门控: 三条件门控+后台配额<br/>（forceVsync_/onShow_/HasBackgroundForceFlushQuota）
    Note over RW: 子窗口与主窗口 FlushVsync 存在帧间偏移（透传模型特性）
    Note over RW: Touch 偏移: SetSubPipelineGlobalOffset<br/>将触摸坐标转换为子管线坐标系
```

### 数据模型设计

| 字段 | 类型 | 所属类 | 用途 |
|------|------|--------|------|
| isSubPipeline_ | bool | PipelineBase | 标记是否为子管线 |
| parentPipeline_ | WeakPtr<PipelineBase> | PipelineBase | 父管线引用（弱引用防循环） |
| parentPipeline_ 覆写 | PipelineContext::SetParentPipeline | NG::PipelineContext | 子管线附加父管线时的 NG 侧处理（frameworks/core/pipeline_ng/pipeline_context.cpp:8972） |
| globalOffset_ | Offset | TouchEvent | 跨管线 Touch 坐标偏移 |

### 子管线类型分类模型

| 类型 | 进程模型 | 线程模型 | PipelineContext | 渲染模型 | 事件模型 | Container 标记 |
|------|---------|---------|---------------|---------|---------|---------------|
| Form/Card | 进程内 | 宿主 UI 线程 | SubContainer 创建 | DrawDelegate/RSSurfaceNode | Touch dispatch + serialized gesture | IsSubContainer=true |
| Plugin | 进程内 | 宿主 UI 线程 | PluginSubContainer 创建 | DrawDelegate/RSSurfaceNode | Touch dispatch | IsSubContainer=true |
| UIExtension | 跨进程 IPC | 宿主 UI 线程（无本地 PC） | 无（SessionWrapper） | RSSurfaceNode via Session | IPC session forward | Normal |
| SecurityUIExtension | 跨进程 IPC | 宿主 UI 线程 | 无（SecuritySessionWrapper） | RSSurfaceNode via Session | IPC session forward | Normal |
| DynamicComponent | 进程内隔离 | Worker 线程（MarkIsolatedThread） | UIContent 创建（有 AbilityContext） | RenderContext attach | PointerEvent + Key transfer | IsDynamicRender=true |
| IsolatedComponent | 进程内受限 | 受限 Worker 线程 | UIContent 创建（无 AbilityContext） | RenderContext attach | PointerEvent + Key transfer | IsDynamicRender=true |
| PreviewUIExtension | 跨进程 IPC | 宿主 UI 线程 | 无（PreviewSessionWrapper） | RSSurfaceNode via Session | 继承 SecurityUE | Normal |

## 详细设计

### 子管线创建与注册

子管线的父子关系在容器初始化阶段接线（非 PipelineBase 构造）：AceContainer 调用 `SetIsSubPipeline(true)`（`adapter/ohos/entrance/ace_container.cpp:3030`）；子窗口场景由 SubWindow 实现调用 `SetParentPipeline`（`adapter/ohos/entrance/subwindow/subwindow_ohos.cpp:485-515`，NG 路径经 `PipelineContext::SetParentPipeline` 覆写 `frameworks/core/pipeline_ng/pipeline_context.cpp:8972`）。`Frontend::AttachSubPipelineContext(pipeline)` 由 AceContainer 调用（`adapter/ohos/entrance/ace_container.cpp:3260-3266`），基类为空默认实现（`frameworks/core/common/frontend.h:139`），由具体 Frontend 覆写承接。`RenderSubContainer::GetSubPipelineContext()` 桥接 Form/Plugin 子管线。

```cpp
// frameworks/core/pipeline/pipeline_base.h:1220-1232（setter）、:1731/:1806（字段）
void SetIsSubPipeline(bool isSubPipeline);       // isSubPipeline_ = false 默认
virtual void SetParentPipeline(const WeakPtr<PipelineBase>& pipeline);  // WeakPtr 防循环

// frameworks/core/common/frontend.h:139（基类空默认，Frontend 实现可覆写）
virtual void AttachSubPipelineContext(const RefPtr<PipelineBase>& context) {};

// frameworks/core/pipeline/base/render_sub_container.h:29
virtual RefPtr<PipelineBase> GetSubPipelineContext() = 0;
```

子管线 rootNode 嵌入父管线节点树（非独立渲染树根），因此子管线渲染节点仍受父管线 FlushRender 管理。

### 多实例 VSync 协调

`RosenWindow::Init` 通过 `rsUIDirector_->SetRequestVsyncCallback` 注册回调：子窗口的 `RequestFrame()` 在此透传到主窗口 `rsWindow_->RequestVsync`（`frameworks/core/components_ng/render/adapter/rosen_window.cpp:188-191`），减少子窗口对 RS 的直接请求。VSync 到达后 `Window::OnVsync` 遍历 `callbacks_` 列表，同窗口的每个 PipelineContext 经各自回调进入自身 FlushVsync（`frameworks/core/common/window.cpp:51-62`）。

```cpp
// frameworks/core/components_ng/render/adapter/rosen_window.cpp:188-191
rsUIDirector_->SetRequestVsyncCallback([weak = weak_from_this()]() {
    auto self = ...; self->RequestFrame();   // 子窗口请求透传主窗口
});
```

透传模型下子窗口帧请求时机独立，子窗口与主窗口的 FlushVsync 存在帧间偏移（设计风险项已登记）；主窗口 VSync 到达即触发其回调列表中所有容器的刷新。

### 跨管线 Touch 坐标偏移

`SetSubPipelineGlobalOffset` 在 Touch 事件从父管线传递到子管线时，将触摸坐标转换为子管线本地坐标系。偏移值 = parentOffset + subPipelineLocalOffset，支持多层级累加。

```cpp
// frameworks/core/event/touch_event.h:197
void SetSubPipelineGlobalOffset(const Offset& globalOffset);
```

### 子管线类型分类

ace_engine 有 7 类子管线/嵌入组件，分属三类进程模型：

**进程内类型（Form/Plugin）**：SubContainer/PluginSubContainer 在宿主 UI 线程创建独立 PipelineContext，使用 CardFrontend/PluginFrontend 驱动页面运行。渲染通过 DrawDelegate 或 RSSurfaceNode 输出到宿主树。Container::IsSubContainer()=true。

```cpp
// frameworks/core/components/form/sub_container.h:31 — Form 子管线容器
class SubContainer : public AceType { ... };

// frameworks/core/components/plugin/plugin_sub_container.h:28 — Plugin 子管线容器
class PluginSubContainer : public AceType { ... };

// frameworks/core/common/container.h:314
bool IsSubContainer() const { return isSubContainer_; }
```

**跨进程类型（UIExtension/SecurityUE/PreviewUE）**：宿主 Pattern 仅持有 SessionWrapper 进行 IPC 通信，不创建本地 PipelineContext。远程 Ability 进程负责渲染，通过 RSSurfaceNode 嵌入宿主渲染树。事件通过 IPC Session 同步/异步转发。

```cpp
// frameworks/core/components_ng/pattern/ui_extension/session_wrapper.h:58,81
enum SessionType { UI_EXTENSION_ABILITY, SECURITY_UI_EXTENSION_ABILITY, ... };
class SessionWrapper : public AceType { ... };

// frameworks/core/components_ng/pattern/ui_extension/ui_extension_component/ui_extension_pattern.h:104 — 宿主侧无 PC
class UIExtensionPattern : public Pattern {
    RefPtr<SessionWrapper> sessionWrapper_; // IPC 桥接
};
```

**隔离线程类型（DynamicComponent/IsolatedComponent）**：DynamicComponentRendererImpl 在 Worker 线程创建 UIContent → Container → PipelineContext。ContainerScope::MarkIsolatedThread() 标记线程为隔离线程。DC 使用 `InitUiContent(hostAbilityContext)` 有 AbilityContext；Isolated 使用 `InitUiContent(nullptr)` 无 AbilityContext。Container::IsDynamicRender()=true。

```cpp
// frameworks/core/common/container_scope.h:110-116
static void MarkIsolatedThread();
static bool IsIsolatedThread();
static void AddLocal(int32_t containerId);

// adapter/ohos/entrance/dynamic_component/dynamic_component_renderer_impl.cpp:210/228
void InitUiContent(void* abilityContext); // DC: 有 context; Isolated: nullptr

// frameworks/core/pipeline_ng/pipeline_context.h:948
bool IsIsolatedThread() const { return isIsolatedThread_; }

// isolated 初始化经 dynamic_component_renderer_impl 创建 UIContent（隔离线程由 ContainerScope::MarkIsolatedThread 标记，frameworks/core/common/container_scope.h:116-118）
if (!IsRestrictedWorkerThread()) { return; }
```

DC/Isolated 禁止嵌套：不可在 DC 内嵌套 DC 或 Isolated，不可在 Isolated 内嵌套 Isolated 或 DC。

### 后台 RequestFrame 门控

`RosenWindow::RequestFrame` 以三条件门控（`frameworks/core/components_ng/render/adapter/rosen_window.cpp:293-297`）：`forceVsync_`、`onShow_`、`HasBackgroundForceFlushQuota()`（`frameworks/core/common/window.cpp:177-181`，开关开启且配额 >0）三者任一满足才继续；后台非 force 请求成功后消耗配额（`frameworks/core/components_ng/render/adapter/rosen_window.cpp:313-315`、`frameworks/core/common/window.cpp:183-196`），配额归零自动停用。`window_->Lock/Unlock` 不承担该门控——它们用于 FlushVsync 内 RS 操作临界区（`frameworks/core/pipeline_ng/pipeline_context.cpp:1309,1499`）。窗口 detached 状态切前台时，`OnShow` 经 `IsWindowDetached` 分支恢复节点 STOP 态（`frameworks/core/components_ng/render/adapter/rosen_window.cpp:330-343`）。

## 风险和开放问题

| 项 | 类型 | 影响 | 处理方式 | Owner |
|----|------|------|----------|-------|
| parentPipeline_ 弱引用 | 架构 | 低 | 弱引用防循环引用，销毁时断开 | ArkUI SIG |
| 子窗口透传模型帧间偏移 | 架构 | 中 | 子窗口帧请求时机独立，与主窗口存在帧间偏移；design 与 spec 已统一按透传模型描述 | ArkUI SIG |
| 子管线 rootNode 嵌入父树 | 架构 | 中 | spec 注明子管线不拥有独立渲染树根 | ArkUI SIG |
| 窗口场景适配 | 架构 | 低 | 当前 OHOS 主仓无独立的窗口场景查找挂载路径；子管线窗口挂载由 AceContainer/SubWindow 通路完成 | ArkUI SIG |
| DC/Isolated 禁止嵌套 | 架构 | 中 | CheckConstraint 防止嵌套，spec 注明约束 | ArkUI SIG |
| IsolatedThread 一致性 | 架构 | 中 | PipelineContext 验证 isIsolatedThread_ 节点匹配，日志告警 | ArkUI SIG |
| UIExtension 跨进程 Session 断开 | 架构 | 中 | 断开路径移除宿主子节点并置空挂载状态，无 placeholder 恢复；RSSurfaceNode 随节点析构释放（无显式清理入口） | ArkUI SIG |

## 设计审批

- [x] 需求基线已确认，设计覆盖 P0/P1 AC
- [x] 不涉及项已承接
- [x] 涉及仓和模块职责清楚
- [x] 调用链层级分析完整
- [x] 适用架构规则已识别
- [x] 分层和子系统边界合规
- [x] API 变更有签名和兼容性说明（N/A — 框架内部）
- [x] BUILD.gn/bundle.json 影响明确（无变更）
- [x] 设计输出和 Task 拆分明确
- [x] 关键设计决策有理由
- [x] 风险和开放问题有 Owner

**结论:** 通过（已有实现补录）
