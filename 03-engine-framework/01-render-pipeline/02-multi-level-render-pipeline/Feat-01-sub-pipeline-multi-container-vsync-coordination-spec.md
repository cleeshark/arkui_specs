# 特性规格

> Func-03-01-02-Feat-01 子管线与多容器 VSync 协调：固化子管线实例创建注册、多实例 VSync fan-out 分发、跨管线 Touch 事件偏移、后台 RequestFrame 门控的行为规格。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | 子管线与多容器 VSync 协调 |
| 特性编号 | Func-03-01-02-Feat-01 |
| 所属 Epic | 无（已有能力补录） |
| 优先级 | P2 |
| 目标版本 | API 10 起支持（框架内部能力） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 复杂 |

## 本次变更范围（Delta）

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | 子管线实例创建与注册规格 | 补录 isSubPipeline_/parentPipeline_ 标记、Frontend::AttachSubPipelineContext、RenderSubContainer 桥接 |
| ADDED | 多实例 VSync 协调规格 | 补录 RosenWindow VSync fan-out、子管线独立 RequestVsync |
| ADDED | 跨管线 Touch 事件偏移规格 | 补录 SetSubPipelineGlobalOffset 坐标偏移转换 |
| ADDED | 后台 RequestFrame 门控规格 | 补录 window_->Lock/Unlock 门控、FindWindowScene 适配 |
| ADDED | 子管线类型分类规格 | 补录 7 类子管线（Form/Plugin/UIExtension/SecurityUE/DynamicComponent/IsolatedComponent/PreviewUE）的进程模型、线程模型、渲染模型、事件模型差异 |

## 输入文档

| 文档 | 路径 | 状态 |
|------|------|------|
| Design | `specs/03-engine-framework/01-render-pipeline/02-multi-level-render-pipeline/design.md` | Draft |

---

## 用户故事

### US-1: 子管线实例创建与注册

**作为** ArkUI 引擎开发者,
**我想要** 通过 isSubPipeline_/parentPipeline_ 标记建立子管线与父管线的归属关系,
**以便** Plugin/Form/DynamicComponent 等场景拥有独立的渲染管线实例。

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-1.1 | WHEN 子管线容器初始化 THEN 由 AceContainer 调用 `SetIsSubPipeline(true)`（`adapter/ohos/entrance/ace_container.cpp:3030`）标记子管线；子窗口场景由 SubWindow 实现调用 `SetParentPipeline`（`adapter/ohos/entrance/subwindow/subwindow_ohos.cpp:485-515`，NG 路径经 `frameworks/core/pipeline_ng/pipeline_context.cpp:8972` 的 SetParentPipeline 覆写） | 正常 |
| AC-1.2 | WHEN 容器初始化前端 THEN AceContainer 调用 `Frontend::AttachSubPipelineContext(pipelineContext_)`（`adapter/ohos/entrance/ace_container.cpp:3260-3266`）；基类方法为空默认实现（`frameworks/core/common/frontend.h:139`），由具体 Frontend 覆写承接 | 正常 |
| AC-1.3 | WHEN RenderSubContainer::GetSubPipelineContext() THEN 返回关联的子管线 PipelineContext 实例 | 正常 |
| AC-1.4 | WHEN 子管线 rootNode 挂载到父管线 tree THEN 子管线渲染节点仍嵌入父管线节点树 | 正常 |
| AC-1.5 | WHEN 子管线销毁 THEN `parentPipeline_` 为弱引用（`frameworks/core/pipeline/pipeline_base.h:1806`）自动失效，无悬挂指针；基类 Frontend 无子管线注册表需移除（AttachSubPipelineContext 默认空实现） | 边界 |

### US-2: 多实例 VSync 协调

**作为** ArkUI 引擎开发者,
**我想要** 主管线 VSync 到达时通过 fan-out 分发给所有子管线，
**以便** 多管线在同一 VSync 周期协同渲染。

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-2.1 | WHEN 子窗口注册 VSync 回调 THEN `SetRequestVsyncCallback` 中子窗口 `RequestFrame()` 透传到主窗口 `rsWindow_->RequestVsync`（`frameworks/core/components_ng/render/adapter/rosen_window.cpp:188-191`）；同一 Window 的多容器经 `callbacks_` 列表逐个触发（`frameworks/core/common/window.cpp:51-62`） | 正常 |
| AC-2.2 | WHEN 子管线需要主动请求帧 THEN 通过自身 RequestVsync() 独立订阅 VSync | 正常 |
| AC-2.3 | WHEN 子窗口与主窗口各自触发 FlushVsync THEN 各 PipelineContext 独立进入自身 FlushVsync；透传模型下子窗口帧请求时机独立，存在帧间偏移（与 design RISK 风险项一致） | 边界 |

### US-3: 跨管线 Touch 事件偏移

**作为** ArkUI 引擎开发者,
**我想要** 跨管线 Touch 事件通过 SetSubPipelineGlobalOffset 进行坐标系偏移转换,
**以便** 子管线坐标相对于父管线有正确偏移。

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-3.1 | WHEN Touch 事件从父管线传递到子管线 THEN SetSubPipelineGlobalOffset 将触摸坐标转换为子管线本地坐标系 | 正常 |
| AC-3.2 | WHEN 子管线有多个层级偏移 THEN offset = parentOffset + subPipelineLocalOffset | 正常 |
| AC-3.3 | WHEN 子管线坐标偏移为零 THEN Touch 事件直接使用原始坐标 | 边界 |

### US-4: 后台 RequestFrame 门控

**作为** ArkUI 引擎开发者,
**我想要** 后台管线通过 RequestFrame 门控防止在没有渲染目标时浪费 VSync,
**以便** 节省后台场景的功耗。

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-4.1 | WHEN `!(forceVsync_ || onShow_ || HasBackgroundForceFlushQuota())` THEN `RosenWindow::RequestFrame` 直接返回不发起 VSync 请求（`frameworks/core/components_ng/render/adapter/rosen_window.cpp:293-297`；配额判定 `frameworks/core/common/window.cpp:177-181`） | 正常 |
| AC-4.2 | WHEN 管线切回前台（onShow_=true）或 forceVsync_/后台配额满足 THEN RequestFrame 门控放行；后台非 force 请求消耗配额并归零自动停用（`frameworks/core/components_ng/render/adapter/rosen_window.cpp:313-315`、`frameworks/core/common/window.cpp:183-196`） | 正常 |
| AC-4.3 | WHEN 子管线没有可见窗口 THEN 不订阅 VSync、不执行 FlushVsync | 边界 |
| AC-4.4 | WHEN 窗口 detached 状态切前台 THEN `RosenWindow::OnShow` 经 `IsWindowDetached` 分支触发 `NotifyForegroundForNodeGoResume` 恢复 STOP 态（`frameworks/core/components_ng/render/adapter/rosen_window.cpp:330-343`） | 正常 |

### US-5: 子管线类型分类

**作为** ArkUI 引擎开发者,
**我想要** 了解各子管线类型（Form/Plugin/UIExtension/SecurityUE/DynamicComponent/IsolatedComponent/PreviewUE）的进程模型、线程模型、渲染模型和事件模型差异,
**以便** 正确理解不同嵌入内容场景的管线架构。

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-5.1 | WHEN Form/Card 子管线 THEN 进程内、宿主 UI 线程、SubContainer 创建 PipelineContext、CardFrontend 驱动、DrawDelegate/RSSurfaceNode 渲染 | 正常 |
| AC-5.2 | WHEN Plugin 子管线 THEN 进程内、宿主 UI 线程、PluginSubContainer 创建 PipelineContext、PluginFrontend 驱动、DrawDelegate/RSSurfaceNode 渲染 | 正常 |
| AC-5.3 | WHEN UIExtension 子管线 THEN 跨进程 IPC Session、宿主无 PipelineContext、SessionWrapper 通信、RSSurfaceNode 嵌入宿主渲染树 | 正常 |
| AC-5.4 | WHEN SecurityUIExtension THEN 跨进程 IPC Session、SecuritySessionWrapperImpl、PlatformPattern 基类 | 正常 |
| AC-5.5 | WHEN DynamicComponent THEN 进程内隔离 Worker 线程、UIContent 创建独立 PipelineContext、ContainerScope::MarkIsolatedThread、RenderContext attach | 正常 |
| AC-5.6 | WHEN IsolatedComponent THEN 进程内受限 Worker 线程、UIContent(nullptr) 创建独立 PipelineContext、无 AbilityContext、必须运行在受限线程 | 正常 |
| AC-5.7 | WHEN PreviewUIExtension THEN 继承 SecurityUIExtensionPattern、PreviewSessionWrapperImpl | 正常 |
| AC-5.8 | WHEN 子管线为进程内类型（Form/Plugin） THEN Container::IsSubContainer()=true | 边界 |
| AC-5.9 | WHEN 子管线为隔离线程类型（DC/Isolated） THEN Container::IsDynamicRender()=true 且 PipelineContext::IsIsolatedThread()=true | 边界 |
| AC-5.10 | WHEN 子管线为跨进程类型（UIExtension） THEN 宿主不创建 PipelineContext、仅持有 SessionWrapper | 边界 |

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|-----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 源码审查 | `frameworks/core/pipeline/pipeline_base.h:1220-1232,1731,1806`；`adapter/ohos/entrance/ace_container.cpp:3030`；`adapter/ohos/entrance/subwindow/subwindow_ohos.cpp:485-515` |
| AC-1.2 | R-2 | 已有实现补录 | 源码审查 | `frameworks/core/common/frontend.h:139`；`adapter/ohos/entrance/ace_container.cpp:3260-3266` |
| AC-1.3 | R-3 | 已有实现补录 | 源码审查 | `frameworks/core/pipeline/base/render_sub_container.h:29` |
| AC-1.4 | R-4 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/adapter/rosen_render_context.cpp:5150-5218`（子节点 DrawOnNode 挂载） |
| AC-1.5 | R-5 | 已有实现补录 | 源码审查 | `frameworks/core/pipeline/pipeline_base.h:1806`；`frameworks/core/common/frontend.h:139` |
| AC-2.1 | R-6 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/adapter/rosen_window.cpp:188-191`；`frameworks/core/common/window.cpp:51-62` |
| AC-2.2 | R-7 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/adapter/rosen_window.cpp:293-336` |
| AC-2.3 | R-8 | 已有实现补录 | 源码审查 | `frameworks/core/pipeline_ng/pipeline_context.cpp:1290-1502`（各管线独立 FlushVsync） |
| AC-3.1 | R-9 | 已有实现补录 | 源码审查 | `frameworks/core/event/touch_event.h:199` |
| AC-3.2 | R-10 | 已有实现补录 | 源码审查 | `frameworks/core/event/touch_event.h:199` |
| AC-3.3 | R-11 | 已有实现补录 | 源码审查 | `frameworks/core/event/touch_event.h:199` |
| AC-4.1 | R-12 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/adapter/rosen_window.cpp:293-297` |
| AC-4.2 | R-13 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/adapter/rosen_window.cpp:313-315`；`frameworks/core/common/window.cpp:183-196` |
| AC-4.3 | R-14 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/adapter/rosen_window.cpp:293-297`（门控返回即不请求） |
| AC-4.4 | R-15 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/adapter/rosen_window.cpp:330-343` |
| AC-5.1 | R-16 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/pattern/form/form_pattern.h:121`；`frameworks/core/components/form/sub_container.h:31` |
| AC-5.2 | R-17 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/pattern/plugin/plugin_pattern.h:31`；`frameworks/core/components/plugin/plugin_sub_container.h:28` |
| AC-5.3 | R-18 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/pattern/ui_extension/ui_extension_component/ui_extension_pattern.h:104`；`frameworks/core/components_ng/pattern/ui_extension/session_wrapper.h:58,81` |
| AC-5.4 | R-19 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/pattern/ui_extension/session_wrapper.h:58`（SessionType） |
| AC-5.5 | R-20 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/pattern/ui_extension/dynamic_component/dynamic_pattern.h:46`；`adapter/ohos/entrance/dynamic_component/dynamic_component_renderer_impl.h:40` |
| AC-5.6 | R-21 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/pattern/ui_extension/isolated_component/isolated_pattern.h:35`；`adapter/ohos/entrance/dynamic_component/dynamic_component_renderer_impl.cpp:210`（InitUiContent(nullptr)） |
| AC-5.7 | R-22 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/pattern/ui_extension/session_wrapper.h:58`（SessionType） |
| AC-5.8 | R-23 | 已有实现补录 | 源码审查 | `frameworks/core/common/container.h:326` |
| AC-5.9 | R-24 | 已有实现补录 | 源码审查 | `frameworks/core/common/container.h:449`；`frameworks/core/pipeline_ng/pipeline_context.h:1022-1024`；`frameworks/core/common/container_scope.h:116-118` |
| AC-5.10 | R-25 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/pattern/ui_extension/ui_extension_component/ui_extension_pattern.h:104` |

## 规则定义

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|-------|------|----------|----------|-----------|--------|
| R-1 | 行为 | 子管线容器初始化 | isSubPipeline_=true 由 AceContainer 设置，parentPipeline_ 由 SubWindow 实现设置（非构造函数） | adapter/ohos/entrance/ace_container.cpp:3030；adapter/ohos/entrance/subwindow/subwindow_ohos.cpp:485-515 | AC-1.1 |
| R-2 | 行为 | AttachSubPipelineContext | 基类空默认实现（frameworks/core/common/frontend.h:139），由具体 Frontend 覆写；调用方为 AceContainer | adapter/ohos/entrance/ace_container.cpp:3260-3266 | AC-1.2 |
| R-3 | 行为 | GetSubPipelineContext | 返回关联子管线 PipelineContext | RenderSubContainer 桥接 | AC-1.3 |
| R-4 | 行为 | 子管线 rootNode 嵌入父树 | 子管线渲染节点仍嵌入父管线节点树 | 子管线不拥有独立渲染树根 | AC-1.4 |
| R-5 | 边界 | 子管线销毁 | parentPipeline_ 弱引用自动失效；基类无注册表需移除 | frameworks/core/pipeline/pipeline_base.h:1806 | AC-1.5 |
| R-6 | 行为 | 子窗口 VSync 请求 | 子窗口经 SetRequestVsyncCallback 将 RequestFrame 透传到主窗口；同窗口多容器经 callbacks_ 列表逐个触发 | frameworks/core/components_ng/render/adapter/rosen_window.cpp:188-191；frameworks/core/common/window.cpp:51-62 | AC-2.1 |
| R-7 | 行为 | 子管线独立 RequestVsync | 通过自身 RequestVsync() 订阅 | 子管线可独立请求帧 | AC-2.2 |
| R-8 | 边界 | 透传模型时序 | 子窗口与主窗口各自进入自身 FlushVsync，帧请求时机独立，存在帧间偏移（与 design 风险项一致） | 透传模型固有时序特性 | AC-2.3 |
| R-9 | 行为 | 跨管线 Touch 偏移 | SetSubPipelineGlobalOffset 将坐标转换为子管线本地坐标系 | 像素级偏移 | AC-3.1 |
| R-10 | 行为 | 多层级偏移 | offset = parentOffset + subPipelineLocalOffset | 偏移累加 | AC-3.2 |
| R-11 | 边界 | 偏移为零 | Touch 事件直接使用原始坐标 | 无转换开销 | AC-3.3 |
| R-12 | 行为 | 后台门控 | 三条件门控（forceVsync_/onShow_/后台配额）不满足时 RequestFrame 直接返回 | frameworks/core/components_ng/render/adapter/rosen_window.cpp:293-297 | AC-4.1 |
| R-13 | 行为 | 门控放行与配额 | onShow/forceVsync/配额满足时放行；后台非 force 请求消耗配额，归零停用 | frameworks/core/components_ng/render/adapter/rosen_window.cpp:313-315；frameworks/core/common/window.cpp:183-196 | AC-4.2 |
| R-14 | 边界 | 无可见窗口 | 不订阅 VSync、不执行 FlushVsync | 子管线静默 | AC-4.3 |
| R-15 | 行为 | detached 窗口切前台 | OnShow 经 IsWindowDetached 分支恢复节点 STOP 态 | frameworks/core/components_ng/render/adapter/rosen_window.cpp:330-343 | AC-4.4 |
| R-16 | 行为 | Form/Card 子管线 | 进程内、宿主 UI 线程、SubContainer 创建 PipelineContext | CardFrontend | AC-5.1 |
| R-17 | 行为 | Plugin 子管线 | 进程内、宿主 UI 线程、PluginSubContainer 创建 PipelineContext | PluginFrontend | AC-5.2 |
| R-18 | 行为 | UIExtension 子管线 | 跨进程 IPC Session、宿主无 PipelineContext | SessionWrapper | AC-5.3 |
| R-19 | 行为 | SecurityUIExtension | 跨进程 IPC Session、SecuritySessionWrapperImpl | PlatformPattern 基类 | AC-5.4 |
| R-20 | 行为 | DynamicComponent | 进程内隔离 Worker 线程、UIContent 创建独立 PipelineContext | MarkIsolatedThread | AC-5.5 |
| R-21 | 行为 | IsolatedComponent | 进程内受限 Worker 线程、UIContent(nullptr) 无 AbilityContext | IsRestrictedWorkerThread | AC-5.6 |
| R-22 | 行为 | PreviewUIExtension | 继承 SecurityUIExtensionPattern、PreviewSessionWrapperImpl | — | AC-5.7 |
| R-23 | 边界 | 进程内类型（Form/Plugin） | Container::IsSubContainer()=true | 旧管线 SubContainer | AC-5.8 |
| R-24 | 边界 | 隔离线程类型（DC/Isolated） | Container::IsDynamicRender()=true + PipelineContext::IsIsolatedThread()=true | Worker 线程创建 | AC-5.9 |
| R-25 | 边界 | 跨进程类型（UIExtension） | 宿主不创建 PipelineContext、仅持有 SessionWrapper | RSSurfaceNode 嵌入 | AC-5.10 |

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|-----------|----------|----------|
| VM-1 | AC-1.1, AC-1.2, AC-1.3, AC-1.4, AC-1.5 | 源码审查、单元测试 | 子管线创建注册与生命周期。断言：`frameworks/core/pipeline/pipeline_base.h:1220-1232` setter、`adapter/ohos/entrance/ace_container.cpp:3030/3260-3266` 接线、`adapter/ohos/entrance/subwindow/subwindow_ohos.cpp:485-515` 父管线设置；`frameworks/core/pipeline/pipeline_base.h:1806` 弱引用。既有用例：test/unittest/core/pipeline/pipeline_context_test_ng.cpp。 |
| VM-2 | AC-2.1, AC-2.2, AC-2.3 | 源码审查、单元测试 | VSync 透传与独立请求。断言：`frameworks/core/components_ng/render/adapter/rosen_window.cpp:188-191` 子窗口 RequestFrame 透传、`frameworks/core/common/window.cpp:51-62` callbacks_ 逐容器触发；透传模型帧间偏移为固有时序特性（与 design 风险项一致）。 |
| VM-3 | AC-3.1, AC-3.2, AC-3.3 | 源码审查、单元测试 | 跨管线 Touch 坐标偏移。断言：`frameworks/core/event/touch_event.h:199` SetSubPipelineGlobalOffset 声明与调用侧偏移传递。 |
| VM-4 | AC-4.1, AC-4.2, AC-4.3, AC-4.4 | 源码审查、单元测试 | 后台门控与窗口生命周期。断言：`frameworks/core/components_ng/render/adapter/rosen_window.cpp:293-297` 三条件门控、`:313-315` 配额消耗、`frameworks/core/common/window.cpp:177-196` 判定归零、`:330-343` detached 切前台恢复。 |
| VM-5 | AC-5.1, AC-5.2, AC-5.3, AC-5.4, AC-5.5, AC-5.6, AC-5.7, AC-5.8, AC-5.9, AC-5.10 | 源码审查 | 7 类子管线类型分类差异。断言：各类 Pattern/Container/Session 声明行号（见验收追溯证据列）；三类进程模型标记（frameworks/core/common/container.h:326/449、frameworks/core/common/container_scope.h:116-118、frameworks/core/pipeline_ng/pipeline_context.h:1022-1024）。 |

## API 变更分析

N/A — 框架内部能力，无新增/变更/废弃 API。

## 接口规格

N/A — 框架内部能力，无新增接口规格。

## 兼容性声明

- **已有 API 行为变更:** 否
- **配置文件格式变更:** 否
- **数据存储格式变更:** 否
- **最低支持版本:** API 10 (框架内部能力，无版本策略)
- **API 版本号策略:** N/A（框架内部）

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|---------|--------|--------|
| 子管线用标记而非子类化 | isSubPipeline_/parentPipeline_ 是布尔标记+指针，非 PipelineBase 子类 | AC-1.1 |
| VSync fan-out 而非独立订阅 | 主管线 VSync 分发给所有子管线，而非每子管线独立订阅 | AC-2.1 |
| 子管线 rootNode 嵌入父管线树 | 子管线渲染节点仍是父管线节点树的子节点 | AC-1.4 |
| 后台门控 | RequestFrame 三条件门控（forceVsync_/onShow_/后台配额） | AC-4.1, AC-4.2 |
| 三类进程模型 | 进程内（Form/Plugin）、隔离线程（DC/Isolated）、跨进程（UIExtension） | AC-5.1, AC-5.2, AC-5.3, AC-5.4, AC-5.5, AC-5.6, AC-5.7, AC-5.8, AC-5.9, AC-5.10 |
| DC/Isolated 禁止嵌套 | 不可在 DC 内嵌套 DC 或 Isolated、不可在 Isolated 内嵌套 Isolated 或 DC | AC-5.5, AC-5.6 |
| IsolatedComponent 无 AbilityContext | InitUiContent(nullptr) 创建 UIContent，不关联宿主 Ability | AC-5.6 |

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|----------|----------|------|
| 性能 | VSync fan-out 分发延迟 < 0.5ms | 单元测试 | frameworks/core/components_ng/render/adapter/rosen_window.cpp:147 |
| 功耗 | 后台管线无 VSync 请求 | 单元测试 | window_->Lock() |
| 可靠性 | 子管线销毁不导致父管线崩溃 | 单元测试 | parentPipeline_ 弱引用 |

## 多设备适配声明

无差异（框架内部能力，设备无关）。

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 多窗口/分屏 | 是 | FindWindowScene 保证子管线挂载到正确窗口 | AC-4.4 |
| 无障碍 | 是 | 各类型使用不同 AccessibilitySessionAdapter（Form/UIExtension/IsolatedComponent） | AC-5.1, AC-5.2, AC-5.3, AC-5.4, AC-5.5, AC-5.6, AC-5.7, AC-5.8, AC-5.9, AC-5.10 |

## Spec 自审清单

- [x] 无"待定""TBD""TODO"等占位符
- [x] 所有 AC 使用 WHEN/THEN 格式
- [x] 范围边界明确（仅覆盖子管线与多容器 VSync 协调，不含 dirty flag/UITaskScheduler/Modifier/DisplaySync）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致
- [x] 规则表每条通过 5 项质量检查

## context-references

```yaml
context-queries:
  - repo: "openharmony/arkui_ace_engine"
    query: "子管线 isSubPipeline/parentPipeline 机制与 Frontend 注册流程"
  - repo: "openharmony/arkui_ace_engine"
    query: "RosenWindow VSync fan-out 多实例分发机制"
  - repo: "openharmony/arkui_ace_engine"
    query: "跨管线 Touch 事件偏移转换 SetSubPipelineGlobalOffset"
  - repo: "openharmony/arkui_ace_engine"
    query: "后台 RequestFrame 门控 Lock/Unlock"
  - repo: "openharmony/arkui_ace_engine"
    query: "子管线类型分类：Form/Plugin/UIExtension/DynamicComponent/IsolatedComponent 进程模型/线程模型/渲染模型差异"
```

**关键文档：**
- `frameworks/core/pipeline/pipeline_base.h` (1185-1204 行: isSubPipeline_/parentPipeline_)
- `frameworks/core/common/frontend.h` (138-139 行: AttachSubPipelineContext)
- `frameworks/core/pipeline/base/render_sub_container.h` (29 行: GetSubPipelineContext)
- `frameworks/core/common/rosen/rosen_window.cpp` (147-178 行: VSync fan-out, 258-289 行: RequestFrame)
- `frameworks/core/event/touch_event.h` (197 行: SetSubPipelineGlobalOffset)
- `frameworks/core/pipeline_ng/pipeline_context.cpp` (FindWindowScene:5294)
- `frameworks/core/components_ng/pattern/form/form_pattern.h` (112 行: FormPattern)
- `frameworks/core/components_ng/pattern/plugin/plugin_pattern.h` (31 行: PluginPattern)
- `frameworks/core/components_ng/pattern/ui_extension/ui_extension_component/ui_extension_pattern.h` (102 行: UIExtensionPattern)
- `frameworks/core/components_ng/pattern/ui_extension/dynamic_component/dynamic_pattern.h` (46 行: DynamicPattern)
- `frameworks/core/components_ng/pattern/ui_extension/isolated_component/isolated_pattern.h` (35 行: IsolatedPattern)
- `frameworks/core/common/container.h` (314 行: IsSubContainer, 315 行: IsDynamicRender)
- `frameworks/core/common/container_scope.h` (110 行: MarkIsolatedThread)
- `interfaces/inner_api/ace/constants.h` (44 行: UIContentType enum)
- `frameworks/core/components_ng/pattern/ui_extension/session_wrapper.h` (58 行: SessionType, 81 行: SessionWrapper)
- `adapter/ohos/entrance/dynamic_component/dynamic_component_renderer_impl.h` (40 行: DynamicComponentRendererImpl)
