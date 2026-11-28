# 架构设计

> ArkUI NG 基础渲染管线（PipelineContext）每一帧的总编排——把"VSync 信号、状态变更、布局、绘制、RS 提交"组织为可观察、可中断、可重入的固定序列。

## 设计元数据

| 字段 | 内容 |
|------|------|
| Design ID | DESIGN-Func-03-01-01 |
| 关联需求 | 已有能力补录（无独立 requirement.md） |
| 关联 Epic | 无 |
| 目标 Feature | Feat-01 渲染主流程；Feat-02 Build 阶段细化（规划）；Feat-03 Layout 阶段细化（规划）；Feat-04 Render 阶段与渲染树同步 |
| 复杂度 | 复杂 |
| 目标版本 | API 9 及以后（基线以 master HEAD 行为为准，关键差异标注 API target version） |
| Owner | ArkUI SIG / 渲染管线团队 |
| 状态 | Baselined（已有实现补录） |

## 需求基线

| 字段 | 内容 |
|------|------|
| 问题陈述 | NG 框架下，从 RenderService 产生 VSync 信号到一帧画面提交回 RS，需要在单一线程上、单次帧调度内完成：动画 tick、手势分发、状态驱动的 FrameNode 重建、Measure/Layout、Paint/Render、RSNode 变更回写。该编排是所有上层组件正确渲染的前提，错序或漏阶段会引发掉帧、闪烁、状态不一致。 |
| 核心目标 | （Feat-01）固化 PipelineContext 一帧编排：VSync → Animation → Touch/Drag → Build → Layout → Render → Modifier/FrameRate/Messages → 二次 UI Tasks。任何上层能力不得绕过该序列。（Feat-04）固化逻辑节点树到 RS 渲染节点树的同步链路、isPendingState_ 生命周期及 Render dirty/Paint 执行：MarkNeedSyncRenderTree → RebuildRenderContextTree → ProcessRenderTreeDiff → AttachToRenderTree/DetachFromRenderTree → RebuildFrame → FlushRenderTask → PaintWrapper::FlushRender。 |
| P0 AC | （Feat-01）AC-1.1 单次 VSync 触发恰好一次 FlushVsync；AC-2.1 一帧内 Flush 子阶段顺序固定；AC-6.1 FlushMessages 是 RS 提交的唯一边界；AC-7.1 后台/无 onShow 窗口不主动 RequestFrame。（Feat-04）AC-2.1..2.8 isPendingState_ 上下树配对；AC-3.1..3.3 ProcessRenderTreeDiff 时序与同帧重上树已知缺陷；AC-6.1..6.5 NodeRenderStatusMonitor 注册与上限；AC-7.1..7.6 Render dirty 与 Paint 分流。 |

## 上下文和现状

### 涉及仓和模块

| 仓库 | 模块路径 | 当前职责 | 本 Feature 影响 |
|------|----------|----------|----------------|
| foundation/arkui/ace_engine | frameworks/core/pipeline_ng/pipeline_context.cpp | NG 主管线，FlushVsync 编排各阶段 | 锁定一帧主流程顺序与入口 |
| foundation/arkui/ace_engine | frameworks/core/pipeline_ng/ui_task_scheduler.cpp | dirtyLayoutNodes_ / dirtyRenderNodes_ 调度，Layout+Render 任务泵 | 锁定 Layout/Render 子流程 |
| foundation/arkui/ace_engine | frameworks/core/components_ng/base/frame_node.cpp | FrameNode 生命周期、MarkDirtyNode、Measure/Layout/Paint 入口 | 锁定 dirty 标记与 Paint 入口 |
| foundation/arkui/ace_engine | frameworks/core/components_ng/render/paint_wrapper.cpp | PaintWrapper::FlushRender，Modifier vs Draw 路径分发 | 锁定 Paint 调用约定 |
| foundation/arkui/ace_engine | frameworks/core/components_ng/render/adapter/rosen_render_context.cpp | RenderContext 与 Rosen RSNode 桥接 | 锁定 RS 桥接接口 |
| foundation/arkui/ace_engine | frameworks/core/components_ng/render/adapter/rosen_window.cpp | VSync 接收、帧合并、SendMessages 提交 | 锁定 VSync/提交边界 |
| foundation/arkui/ace_engine | frameworks/core/common/window.cpp / window.h | Window 抽象接口（VSync 回调列表、RequestFrame） | 多容器 VSync 分发 |
| foundation/arkui/ace_engine | frameworks/core/components_ng/pattern/custom/custom_node_base.cpp | CustomNode rebuild、MarkNeedUpdate | 锁定 Build 入队边界 |
| foundation/arkui/ace_engine（Feat-04） | frameworks/core/components_ng/base/ui_node.cpp/.h | MarkNeedSyncRenderTree 调用点、disappearingChildren_ 合并 | 锁定子节点增删移触发同步 |
| foundation/arkui/ace_engine（Feat-04） | frameworks/core/components_ng/base/node_render_status_monitor.cpp/.h | NodeRenderStatusMonitor 注册/状态遍历/释放回调 | 锁定渲染状态监控 |
| foundation/arkui/ace_engine（Feat-04） | frameworks/core/components_ng/base/frame_node_multi_thread.cpp | RebuildRenderContextTreeMultiThread | 锁定跨线程投递 UI 线程 |
| foundation/arkui/ace_engine（Feat-04） | frameworks/core/components_ng/render/render_context.h | RebuildFrame 虚函数、isNeedRebuildRSTree_ | 锁定 RS 重建门控 |
| foundation/arkui/ace_engine（Feat-04） | frameworks/core/components_ng/pattern/image/image_pattern.cpp | OnAttachToMainRenderTree/OnWindowHide | 依赖方示例 |

### 调用链层级分析

| 层 | 模块 | 职责 | 修改类型 |
|----|------|------|----------|
| VSync 入口 | `frameworks/core/components_ng/render/adapter/rosen_window.cpp/.h` | VSync 接收、RequestFrame 合并、帧超时 DFX、SendMessages RS 提交 | 无修改（规格补录） |
| Window 抽象 | `frameworks/core/common/window.cpp/.h` | Window 接口抽象、callbacks_ 多容器 VSync 扇出 | 无修改（规格补录） |
| 管线编排 | `frameworks/core/pipeline_ng/pipeline_context.cpp/.h` | FlushVsync 一帧主编排（14+ 子阶段硬序列）、FlushBuild/FlushMessages | 无修改（规格补录） |
| 任务调度 | `frameworks/core/pipeline_ng/ui_task_scheduler.cpp/.h` | dirtyLayoutNodes_/dirtyRenderNodes_ 调度、FlushTask do-while 循环驱动 Layout+Render | 无修改（规格补录） |
| Build 阶段（父级排空与轮次调度） | `frameworks/core/pipeline_ng/pipeline_context.cpp`（FlushBuild/FlushDirtyNodeUpdate） | dirtyPropertyNodes_/dirtyNodes_ 排空、maxFlushTimes=3 轮次调度 | 无修改（规格补录） |
| Build 阶段（节点侧） | `frameworks/core/components_ng/pattern/custom/custom_node_base.cpp` | CustomNode rebuild、MarkNeedUpdate 入队 | 无修改（规格补录） |
| Layout 阶段 | `frameworks/core/components_ng/base/frame_node.cpp` | FrameNode 生命周期、MarkDirtyNode、CreateLayoutTask（Measure/Layout） | 无修改（规格补录） |
| Render 阶段 | `frameworks/core/components_ng/render/paint_wrapper.cpp/.h` | PaintWrapper::FlushRender，Modifier(Content/Overlay/Foreground) vs Draw 路径分发 | 无修改（规格补录） |
| RS 桥接 | `frameworks/core/components_ng/render/adapter/rosen_render_context.cpp/.h` | RenderContext 与 Rosen RSNode 桥接、StartRecording/StopRecordingIfNeeded | 无修改（规格补录） |
| 渲染树同步（Feat-04） | `frameworks/core/components_ng/base/frame_node.cpp/.h`、`ui_node.cpp/.h` | MarkNeedSyncRenderTree → RebuildRenderContextTree → ProcessRenderTreeDiff（Attach/Detach）→ RebuildFrame | 无修改（规格补录） |
| isPendingState_ 生命周期（Feat-04） | `frameworks/core/components_ng/base/frame_node.cpp/.h` | AttachToRenderTree/DetachFromRenderTree 配对、CleanRenderTreeLifeCycle 析构兜底 | 无修改（规格补录）；R-14 同帧重上树为已知缺陷 |
| 渲染状态监控（Feat-04） | `frameworks/core/components_ng/base/node_render_status_monitor.cpp/.h` | RegisterNodeRenderStatusListener、WalkThroughAncestorForStateListener | 无修改（规格补录） |
| 渲染状态公开接口（Feat-04） | `interface/sdk-js/api/@ohos.arkui.UIContext.d.ts`、`interface/sdk-js/api/@ohos.arkui.UIContext.static.d.ets`、`interfaces/napi/kits/observer/` | API 20+ dynamic 与 API 26+ static 的 nodeRenderState 注册/注销、立即回调和 161001 错误码 | 无修改（SDK 与实现核验） |

### 适用架构规则

| 规则 | 设计结论 |
|------|----------|
| OH-ARCH-UI-单线程 | 一帧主流程全程 CHECK_RUN_ON(UI)；Render Task 可声明 BACKGROUND，但默认主线程。 |
| OH-ARCH-VSync-单源 | 每个 PipelineContext 一帧仅由一次 RS VSync 触发；ForceFlushVsync 仅作为超时恢复路径。 |
| OH-ARCH-RS-提交 | RS 状态变更必须在 FlushMessages（SendMessages）边界一次提交；任何在该边界后产生的修改进入下一帧。 |
| OH-ARCH-多实例 | SystemProperties::GetMultiInstanceEnabled() 控制子窗口 VSync 传播；多容器靠 Window::callbacks_ 扇出。 |

## 不涉及项承接

| 维度 | 结论 |
|------|------|
| 性能 | 展开设计：FlushVsync 内的耗时受 maxFlushTimes=3 / ENDORSE_LAYOUT_COUNT=2 双重保护，超额工作延入下一帧；不在本 Feat 中量化指标，仅锁定行为。 |
| 安全与权限 | N/A：基础管线不涉及权限检查，权限由上层 API 控制。 |
| 兼容性 | 展开设计：关键版本差异（如 aspect-ratio 的 VERSION_TEN 门控、IsPageOverflowEnabled）在 Feat-01-spec 兼容性章节登记；后续 Feat 增加版本差异需追加。 |
| API/SDK | 展开设计：渲染树同步主体为框架内部能力，但 NodeRenderStatusMonitor 已通过 UIContext nodeRenderState API 对外开放；动态接口 since API 20，静态接口 since API 26。 |
| IPC/跨进程 | 展开设计：与 RenderService 的 IPC 在 rsUIDirector_->SendMessages 单点收敛；FrameReport / ResSchedReport 走 OHOS 系统 API。 |
| 构建与部件 | N/A：不引入新部件/BUILD.gn 变更，纯属补录。 |

## 关键设计决策

| 决策 ID | 问题 | 推荐方案 | 探索过的替代方案 | 取舍理由 | 影响 |
|---------|------|----------|------------------|----------|------|
| ADR-1 | 一帧内 Flush 子阶段如何排序 | 在 FlushVsync 中固定 Animation → ModifierAnimation → Touch/Drag → CAPI Callbacks → Build → taskScheduler.FlushTask(Layout+Render) → AfterLayout → Modifier/FrameRate → AfterModifier → Messages → AfterRender → FlushVsync → A11y 的硬序列 | 拆为多个独立 PipelineStage 接口、动态依赖图 | 硬序列可读且可观测，且与 RS 协议契合；动态图增加调试复杂度，无收益 | frameworks/core/pipeline_ng/pipeline_context.cpp:1290-1502；任何插入新子阶段必须显式定位 |
| ADR-2 | Layout 与 Render 是否各自暴露 Flush 接口 | 由同一个 UITaskScheduler::FlushTask（do-while 循环，ENDORSE_LAYOUT_COUNT=2）统一驱动 FlushLayoutTask 与 FlushRenderTask | PipelineContext 各暴露 FlushLayout/FlushRender | 统一驱动保证 Layout 完毕后立刻 Render，且支持 geometryTransition 二次布局 | frameworks/core/pipeline_ng/ui_task_scheduler.cpp:300-340-340-340 |
| ADR-3 | 一帧内重复请求 VSync 如何合并 | RosenWindow::RequestFrame 用 isRequestVsync_ 自合并，且 !forceVsync_ && !onShow_ 时整体跳过；Window::callbacks_ 多容器扇出；ForceFlushVsync 使用 frameCount=UINT64_MAX 哨兵作为 500ms 兜底 | 每次都调用 RS，依赖 RS 端去重 | 客户端合并降低 IPC 频次；后台不绘制；哨兵让 DFX 恢复路径不污染 DisplaySync | frameworks/core/components_ng/render/adapter/rosen_window.cpp:257-336 |
| ADR-4 | dirty 节点如何分级收集 | 分为 dirtyPropertyNodes_（NodeAPI diff，先排）、dirtyNodes_（CustomNode 重建，maxFlushTimes=3）、taskScheduler_.dirtyLayoutNodes_、taskScheduler_.dirtyRenderNodes_ 四条队列 | 单一 dirty 列表 + 多标志位 | 分级队列让 Build 与 Layout/Render 阶段可独立排空与去重；isLayoutDirtyMarked_/isRenderDirtyMarked_ 单帧幂等 | frameworks/core/pipeline_ng/pipeline_context.cpp:809-852, 666-708；frameworks/core/components_ng/base/frame_node.cpp:3321-3499 |
| ADR-5 | Paint 阶段是否统一接口 | PaintWrapper::FlushRender 先更新 Content/Overlay/Foreground Modifier，再无条件调用 StartRecording；每类 Modifier 仅抑制同类型 Draw，未覆盖的 Draw 经 DrawOnNode 独立录制，最后由 StopRecordingIfNeeded 收口；free RenderContext 延迟到挂载主树后执行，其他情况仅对 CanvasNode 生效并委托 FinishRecording | 全部走 Draw 或全部改为 Modifier | Modifier 路径支持属性独立动画，同时允许未迁移的绘制类型继续使用 Draw；Start/Stop 维护主 recording 生命周期，不等同于把三类 Draw 录制到同一个 canvas | `frameworks/core/components_ng/render/paint_wrapper.cpp:152-240`；`frameworks/core/components_ng/render/adapter/rosen_render_context.cpp:564-575,5150-5218`；跨仓 graphic_2d 的 RSCanvasNode 实现（BeginRecording / FinishRecording / DrawOnNode） |
| ADR-6 | RS 状态何时真正提交 | 每帧仅在 FlushMessages → Window::FlushTasks → rsUIDirector_->SendMessages 一处提交；之后的 RS 改动进入下一帧；OnShow 与组件截图等极少数路径走 FlushImplicitTransaction 旁路 | 多点提交、自动批处理 | 单点提交是一帧"完成"的语义边界；旁路严格受限，可枚举 | frameworks/core/pipeline_ng/pipeline_context.cpp:1440-1449；frameworks/core/components_ng/render/adapter/rosen_window.cpp:337-365-388 |
| ADR-F4-1 | 逻辑节点树变更如何同步到 RS 渲染节点树 | 由 MarkNeedSyncRenderTree 置 needSyncRenderTree_=true，在 RebuildRenderContextTree 中快照旧 frameChildren_、重建新 multiset、ProcessRenderTreeDiff 计算 Attach/Detach、renderContext_->RebuildFrame 重建 RS 子树、pattern_->OnRebuildFrame | 每次变更全量重建 RS 子树 | diff 仅在 ProcessRenderTreeDiff 与 ReCreateRsNodeTreeByTargetList 层做增量，避免全量 Add/Remove | `frameworks/core/components_ng/base/frame_node.cpp:3331-3364` |
| ADR-F4-2 | Attach/Detach 与 isPendingState_ 的配对语义 | isPendingState_ 仅在 isOnMainTree=true 且与当前值不同时翻转，并配对触发 OnAttachToMainRenderTree/OnDetachFromMainRenderTree；isOnMainTree=false 一律 early-return | 允许 isOnMainTree=false 时也翻转状态 | 显式守卫避免子树在非主树时误触发上下树回调，保护 Image 等依赖 Pattern | `frameworks/core/components_ng/base/frame_node.cpp:3417-3449` |
| ADR-F4-3 | 同帧跨父节点重上树时 isPendingState_ 时序 | 不保证跨父节点 ProcessRenderTreeDiff 的执行顺序；新父 Attach 因子节点 isPendingState_=true 而 early-return，旧父 Detach 错误置 false（已知缺陷，R-14） | 全局排序所有父节点的 ProcessRenderTreeDiff | 全局排序代价高且破坏帧内独立性；当前以已知缺陷+风险行承接，待修复方案另行评估 | `frameworks/core/components_ng/base/frame_node.cpp:3398,3405` |

### ADR 验证入口

> 每个 ADR 对应一个可重复执行或可静态复核的验证入口，预期结果即该 ADR 的成立条件。本设计为已有实现补录，不重复记录执行结果。

| 决策 ID | 验证入口 | 预期结果 | 关联 AC |
|---------|----------|----------|---------|
| ADR-1 | 读取 `frameworks/core/pipeline_ng/pipeline_context.cpp:1290-1502` 的 FlushVsync 子阶段调用序列。 | 阶段顺序与 ADR-1 硬序列一致，新阶段必须显式定位插入。 | Feat-01 AC-2.1, AC-2.2, AC-2.3 |
| ADR-2 | 读取 `frameworks/core/pipeline_ng/ui_task_scheduler.cpp:300-340-340` 的 do-while 主循环与 `:31` 的 ENDORSE_LAYOUT_COUNT。 | Layout/Render 由同一 FlushTask 驱动，最多 2 轮二次布局。 | Feat-01 AC-4.1 至 AC-4.5 |
| ADR-3 | 读取 `frameworks/core/components_ng/render/adapter/rosen_window.cpp:293-336`（RequestFrame）与 `:257-263`（ForceFlushVsync 哨兵）。 | isRequestVsync_ 合并；三条件门控含后台配额例外；哨兵帧跳过 DispatchDisplaySync。 | Feat-01 AC-1.3, AC-7.1 至 AC-7.4 |
| ADR-4 | 读取 `frameworks/core/pipeline_ng/pipeline_context.cpp:1014-1070`（FlushDirtyNodeUpdate）与 `:809-852`（AddDirty* 入口）。 | 四条 dirty 队列独立排空，maxFlushTimes=3 轮次上限。 | Feat-01 AC-3.1 至 AC-3.4 |
| ADR-5 | 读取 `frameworks/core/components_ng/render/paint_wrapper.cpp:152-240`。 | Modifier 抑制同类型 Draw；StartRecording 无条件；StopRecordingIfNeeded 收口。 | Feat-01 AC-5.1, AC-5.2 |
| ADR-6 | 读取 `frameworks/core/pipeline_ng/pipeline_context.cpp:1440-1449` 与 `frameworks/core/components_ng/render/adapter/rosen_window.cpp:425-431`。 | FlushMessages 单点提交；FlushImplicitTransaction 旁路可枚举。 | Feat-01 AC-6.1 至 AC-6.4 |

## 设计骨架

### 骨架范围

| 骨架项 | 目标 | 不包含 | 验证方式 |
|--------|------|--------|----------|
| FlushVsync 顺序基线 | 锁定 14+ 个子阶段顺序 | 子阶段内部算法细节 | 代码评审 + pipeline ut |
| Dirty 队列基线 | 锁定四条队列与去重标志 | 各 dirty 标志的产生策略 | frame_node ut |
| RS 提交边界 | 锁定 SendMessages 单点 | RSNode 内部增量提交细节 | rosen_window ut |
| VSync 合并 / 后台门控 | isRequestVsync_、onShow_ 行为 | DVSync、动态帧率 | rosen_window ut |

### 骨架 Spec 拆分

| Task ID | 目标 | 受影响文件 | AC |
|---------|------|------------|----|
| TASK-SKELETON-1 | 编排骨架 | pipeline_context.cpp | Feat-01 AC-1.x |
| TASK-SKELETON-2 | TaskScheduler 骨架 | ui_task_scheduler.cpp | Feat-01 AC-3.x |
| TASK-SKELETON-3 | Dirty / Paint 骨架 | frame_node.cpp、paint_wrapper.cpp | Feat-01 AC-2.x、AC-4.x |
| TASK-SKELETON-4 | RS 提交骨架 | rosen_window.cpp、rosen_render_context.cpp | Feat-01 AC-5.x |

## 后续 Task 拆分

| Task ID | 目标 | 受影响文件 | 依赖 |
|---------|------|------------|------|
| TASK-1 | 一帧主流程总体编排 | Feat-01-render-main-flow-spec.md | 无（基线） |
| TASK-2（规划） | Build 阶段细化 | Feat-02-build-stage-spec.md | TASK-1 |
| TASK-3（规划） | Layout 阶段细化 | Feat-03-layout-stage-spec.md | TASK-1 |
| TASK-4 | Render 阶段与渲染树同步 | Feat-04-render-stage-spec.md | TASK-1 |
| TASK-5（规划） | VSync 与 commit 旁路 | Feat-05-vsync-and-commit-spec.md | TASK-1 |

## API 签名、Kit 与权限

### 新增 API

| API 签名 | 类型 | d.ts 位置 | 权限要求 | SysCap |
|----------|------|-----------|----------|--------|
| — | — | — | — | — |

> 本次不新增 API。

### 关联既有 API

| API 签名 | 类型 | d.ts 位置 | 权限要求 | SysCap |
|----------|------|-----------|----------|--------|
| `on(type: 'nodeRenderState', nodeIdentity: NodeIdentity, callback: NodeRenderStateChangeCallback): void` | Public ArkTS dynamic，API 20+ | `interface/sdk-js/api/@ohos.arkui.UIContext.d.ts:2607-2621` | 无显式权限；超限抛 161001 | `SystemCapability.ArkUI.ArkUI.Full` |
| `off(type: 'nodeRenderState', nodeIdentity: NodeIdentity, callback?: NodeRenderStateChangeCallback): void` | Public ArkTS dynamic，API 20+ | `interface/sdk-js/api/@ohos.arkui.UIContext.d.ts:2623-2635` | 无显式权限 | `SystemCapability.ArkUI.ArkUI.Full` |
| `onNodeRenderState(nodeIdentity: NodeIdentity, callback: NodeRenderStateChangeCallback): void` | Public ArkTS static，API 26+ | `interface/sdk-js/api/@ohos.arkui.UIContext.static.d.ets:2035-2071` | 无显式权限；超限抛 161001 | `SystemCapability.ArkUI.ArkUI.Full` |
| `offNodeRenderState(nodeIdentity: NodeIdentity, callback?: NodeRenderStateChangeCallback): void` | Public ArkTS static，API 26+ | `interface/sdk-js/api/@ohos.arkui.UIContext.static.d.ets:2073-2082` | 无显式权限 | `SystemCapability.ArkUI.ArkUI.Full` |

### 变更/废弃 API

| 原有 API | 变更类型 | 新 API | 迁移说明 |
|----------|----------|--------|----------|
| — | — | — | 无变更/废弃 API |

## 构建系统影响

### BUILD.gn 变更

```
无变更。渲染管线代码位于 ace_core_ng_source_set，已有构建配置覆盖。
```

### bundle.json 变更

无变更。

## 可选设计扩展

### 架构图

<!-- 展开 -->

```mermaid
graph TB
    subgraph RS["RenderService (rosen / RS)"]
        direction LR
        VS_IN["VSync 信号"]
        SM_OUT["SendMessages / commit"]
    end

    subgraph NG["ArkUI NG"]
        RW["RosenWindow<br/>vsync 入口 / RequestFrame 合并"]
        W["Window<br/>callbacks_ 多容器扇出"]
        PC["PipelineContext::FlushVsync<br/><i>一帧主编排</i>"]

        subgraph Flush["FlushVsync 子阶段"]
            F1["FlushAnimation<br/>FlushModifierAnimation"]
            F2["FlushTouchEvents<br/>FlushDragEvents"]

            subgraph Build["FlushBuild → FlushDirtyNodeUpdate"]
                B1["dirtyPropertyNodes_<br/>ProcessPropertyDiff"]
                B2["dirtyNodes_ (custom)<br/>CustomNode::Update ×≤3"]
            end

            subgraph TaskSched["taskScheduler_→FlushTask do-while ≤2"]
                LT["FlushLayoutTask<br/>FrameNode::Measure/Layout"]
                subgraph Render["FlushRenderTask"]
                    RT["PaintWrapper::FlushRender"]
                    MOD["Modifier 路径<br/>Content/Overlay/Foreground"]
                    DRAW["Draw 分流<br/>StartRecording<br/>DrawOnNode by type<br/>StopRecordingIfNeeded"]
                end
            end

            FM["window_->FlushModifier<br/>FlushFrameRate"]
            FMSG["FlushMessages<br/>SendMessages <b>RS 唯一提交点</b>"]
            FEND["FlushAfterRenderTask<br/>FlushVsync / A11y"]
        end
    end

    VS_IN -->|"vsyncCallback"| RW
    RW -->|"OnVsync"| W
    W -->|"OnVsyncEvent"| PC
    PC --> F1 --> F2 --> Build
    Build --> TaskSched
    TaskSched --> FM --> FMSG --> FEND
    FMSG -->|"rsUIDirector_->SendMessages"| SM_OUT

    RT --> MOD
    RT --> DRAW
```

#### 渲染树同步架构图（Feat-04）

```mermaid
graph TD
    subgraph 触发["逻辑树变更触发"]
        A1["AddChild / RemoveChild / MovePosition<br/>frameworks/core/components_ng/base/ui_node.cpp:418/548/859/1215-1246"]
    end
    MN["FrameNode::MarkNeedSyncRenderTree<br/>needSyncRenderTree_ = true<br/>frameworks/core/components_ng/base/frame_node.cpp:6827"]
    A1 --> MN
    RR{"RebuildRenderContextTree<br/>frameworks/core/components_ng/base/frame_node.cpp:3331"}
    MN --> RR
    RR -->|"needSyncRenderTree_ = false"| SKIP["no-op 早返回 :3335"]
    RR -->|"true"| SNAP["快照旧 frameChildren_ :3342<br/>清空 :3343"]
    SNAP --> GEN["GenerateRenderTreeFrameChildren :3345→3366<br/>可见 + 转场 + overlay + a11y"]
    GEN --> REB["重建 frameChildren_ multiset :3346<br/>ZIndexComparator 升序"]
    REB --> DIFF["ProcessRenderTreeDiff :3351"]
    DIFF --> ATT["新增子节点 AttachToRenderTree :3398"]
    DIFF --> DET["移除子节点 DetachFromRenderTree :3405"]
    ATT --> P1["isPendingState_ 翻转 + OnAttachToMainRenderTree :3439/3440"]
    DET --> P2["isPendingState_ 翻转 + OnDetachFromMainRenderTree :3422/3431"]
    REB --> RB["renderContext_->RebuildFrame :3354"]
    RB --> ORF["pattern_->OnRebuildFrame :3355"]
    ORF --> DEL{"isDeleteRsNode_ ?"}
    DEL -->|"true"| PUP["父级 MarkNeedSyncRenderTree +<br/>RebuildRenderContextTree :3356-3362"]
    DEL -->|"false"| CLR["needSyncRenderTree_ = false :3363"]
    PUP --> CLR
```

### 数据流/控制流

| 步骤 | 调用方 | 被调用方 | 数据/接口 | 说明 |
|------|--------|----------|-----------|------|
| 1 | RS | RosenWindow::vsyncCallback_->onCallback | (timeStampNanos, frameCount) | frameworks/core/components_ng/render/adapter/rosen_window.cpp:63-106 |
| 2 | RosenWindow | Window::OnVsync → 注册回调列表 | 多容器扇出 | frameworks/core/common/window.cpp:51-62-58 |
| 3 | Window 回调 | PipelineBase::OnVsyncEvent | nanoTimestamp、frameCount_ | frameworks/core/pipeline/pipeline_base.cpp:806-846 |
| 4 | PipelineBase | PipelineContext::FlushVsync | 编排入口 | frameworks/core/pipeline_ng/pipeline_context.cpp:1290 |
| 5 | FlushVsync | FlushAnimation / FlushModifierAnimation | scheduleTasks_、RS modifier 动画 | frameworks/core/pipeline_ng/pipeline_context.cpp:976-978 |
| 6 | FlushVsync | FlushBuild → FlushDirtyNodeUpdate | dirtyPropertyNodes_ / dirtyNodes_ | frameworks/core/pipeline_ng/pipeline_context.cpp:1380、:1014 |
| 7 | FlushVsync | taskScheduler_->FlushTask | dirtyLayoutNodes_、dirtyRenderNodes_ | frameworks/core/pipeline_ng/pipeline_context.cpp:1020；frameworks/core/pipeline_ng/ui_task_scheduler.cpp:300-340-340 |
| 8 | FlushTask | FrameNode::CreateLayoutTask | Measure→Layout | frameworks/core/components_ng/base/frame_node.cpp:3513 |
| 9 | FlushTask | FrameNode::CreateRenderTask → PaintWrapper::FlushRender | Modifier / Draw | frameworks/core/components_ng/base/frame_node.cpp:3560；frameworks/core/components_ng/render/paint_wrapper.cpp:125 |
| 10 | FlushVsync | window_->FlushModifier / FlushFrameRate | RSNode 属性回写 | frameworks/core/pipeline_ng/pipeline_context.cpp:1046-1047 |
| 11 | FlushVsync | FlushMessages → rsUIDirector_->SendMessages | RS 提交 | frameworks/core/pipeline_ng/pipeline_context.cpp:1068-1074；frameworks/core/components_ng/render/adapter/rosen_window.cpp:425-431-388 |
| 12 | FlushVsync | FlushAfterRenderTask / FlushVsync / 上报 | 末尾收尾 | frameworks/core/pipeline_ng/pipeline_context.cpp:1111-1123 |

### 时序设计

```mermaid
sequenceDiagram
    participant RS as RenderService
    participant RW as RosenWindow
    participant PB as PipelineBase
    participant PC as PipelineContext(NG)
    participant TS as UITaskScheduler
    participant FN as FrameNode
    participant RC as RosenRenderContext
    RS-->>RW: vsync(timeStampNanos, frameCount)
    RW->>PB: OnVsyncEvent(nano, count)
    PB->>PC: FlushVsync(nano, count)
    PC->>PC: FlushAnimation / FlushModifierAnimation
    PC->>PC: FlushTouchEvents / FlushDragEvents
    PC->>PC: FlushBuild → FlushDirtyNodeUpdate
    PC->>TS: FlushTask()
    loop ≤ENDORSE_LAYOUT_COUNT=2
        TS->>FN: FlushLayoutTask → CreateLayoutTask
        FN->>FN: Measure / Layout
    end
    TS->>FN: FlushRenderTask → CreateRenderTask
    FN->>RC: PaintWrapper::FlushRender (Modifier or Draw)
    PC->>RW: FlushModifier / FlushFrameRate
    PC->>RW: FlushMessages → SendMessages
    RW-->>RS: RS commit
    PC->>PC: FlushAfterRenderTask / a11y 事件
```

### 数据模型设计

C++（框架层，简化字段）：

```cpp
// frameworks/core/pipeline_ng/pipeline_context.h（节选）
class PipelineContext : public PipelineBase {
public:
    void FlushVsync(uint64_t nanoTimestamp, uint64_t frameCount) override;  // 主编排
    void FlushBuild() override;
    void FlushPipelineImmediately() override;
    void AddDirtyPropertyNode(const RefPtr<FrameNode>& dirty);
    void AddDirtyCustomNode(const RefPtr<UINode>& dirty);
    void AddDirtyLayoutNode(const RefPtr<FrameNode>& dirty);
    void AddDirtyRenderNode(const RefPtr<FrameNode>& dirty);
private:
    std::set<RefPtr<FrameNode>> dirtyPropertyNodes_;
    std::set<RefPtr<UINode>>    dirtyNodes_;          // CustomNode 重建队列
    RefPtr<UITaskScheduler>     taskScheduler_;       // 内含 dirtyLayoutNodes_ / dirtyRenderNodes_
    bool isRebuildFinished_ = false;
    static constexpr int32_t maxFlushTimes_ = 3;      // FlushDirtyNodeUpdate 重入上限
};

// frameworks/core/pipeline_ng/ui_task_scheduler.h（节选）
class UITaskScheduler {
public:
    static constexpr int32_t ENDORSE_LAYOUT_COUNT = 2;
    void FlushTask();             // do-while 循环驱动 Layout + Render
    void FlushLayoutTask(bool forceMain);
    void FlushRenderTask(bool forceMain);
    void AddDirtyLayoutNode(const RefPtr<FrameNode>& dirty);
    void AddDirtyRenderNode(const RefPtr<FrameNode>& dirty);
};

// frameworks/core/components_ng/property/property.h（节选）
constexpr PropertyChangeFlag PROPERTY_UPDATE_NORMAL              = 0;
constexpr PropertyChangeFlag PROPERTY_UPDATE_LAYOUT              = 1;
constexpr PropertyChangeFlag PROPERTY_UPDATE_MEASURE             = 1 << 1;
constexpr PropertyChangeFlag PROPERTY_UPDATE_MEASURE_SELF        = 1 << 2;
constexpr PropertyChangeFlag PROPERTY_UPDATE_RENDER              = 1 << 3;
constexpr PropertyChangeFlag PROPERTY_UPDATE_BY_CHILD_REQUEST    = 1 << 4;
constexpr PropertyChangeFlag PROPERTY_UPDATE_RENDER_BY_CHILD_REQUEST = 1 << 5;
constexpr PropertyChangeFlag PROPERTY_UPDATE_DIFF                = 1 << 6;
```

#### 渲染树同步数据模型（Feat-04）

C++（框架层，简化字段）：

```cpp
// frameworks/core/components_ng/base/frame_node.h（节选，Feat-04）
class FrameNode : public UINode, public LayoutWrapper {
private:
    bool isPendingState_ = false;                       // :1946 逻辑上下树状态，根节点构造置 true(:695)
    bool needSyncRenderTree_ = false;                   //       渲染树待同步脏标记
    bool isDeleteRsNode_ = false;                       //       删除 RS 节点后需上推父级(:3356)
    bool isLayoutNode_ = false;                         // :699  布局代理节点，MarkNeedSyncRenderTree 委托父级
    bool isActive_ = false;                             //       active 状态，影响可见子节点收集
    RefPtr<FrameNode> overlayNode_;                     //       覆盖层，追加到 traversal-order children(:3370)
    RefPtr<FrameNode> accessibilityFocusPaintNode_;     //       无障碍焦点绘制节点(:3376)
    std::multiset<WeakPtr<FrameNode>, ZIndexComparator> frameChildren_; // :1839 按 Z 序排序的可见子节点

    struct ZIndexComparator {                           // :423
        bool operator()(const WeakPtr<FrameNode>& l, const WeakPtr<FrameNode>& r) const; // :729 升序，允许重复
    };
public:
    bool IsPendingOnMainRenderTree() const { return isPendingState_; } // :1625
private:
    void AttachToRenderTree(bool isOnMainTree, bool recursive = true); // :3434
    void DetachFromRenderTree(bool isOnMainTree, bool recursive = true); // :3417
    void CleanRenderTreeLifeCycle();                    // :3410 析构兜底
    void ProcessRenderTreeDiff(...);                    // :3381
};

// frameworks/core/components_ng/base/ui_node.h（节选，Feat-04）
class UINode {
protected:
    std::list<std::tuple<RefPtr<UINode>, size_t, int32_t>> disappearingChildren_; // 转场中保留的消失子节点
};
```

```cpp
// frameworks/core/components_ng/base/node_render_status_monitor.cpp（节选，Feat-04）
constexpr size_t MAX_NODE_RENDER_STATE_LISTENERS = 64; // :27

// frameworks/core/components_ng/base/node_render_status_monitor.h（节选，Feat-04）
enum class NodeRenderState { ABOUT_TO_RENDER_IN = 0, ABOUT_TO_RENDER_OUT = 1 };
enum class RenderMonitorReason { RENDER_CHANGE = 0, NODE_RELEASE = 1 };
enum class MonitorSourceType { ... , OBSERVER = 1 };
class NodeRenderStatusMonitor {
    std::unordered_map<FrameNode*, std::shared_ptr<NodeRenderStatusSourceListener>> nodeRenderStatusListeners_;
};
```

## 详细设计

### 一帧主编排（FlushVsync）

入口：`frameworks/core/pipeline_ng/pipeline_context.cpp:1290`。子阶段顺序（受 ADR-1 锁定）：

```text
FlushVsync(nano, frameCount):
  SetVsyncTime(nano)                                      # :943
  contentChangeMgr_->OnVsyncStart()                       # :945
  ACE_SCOPED_TRACE_COMMERCIAL("UIVsyncTask[...]")          # :948
  window_->Lock(); RecordFrameTime; ResampleTimeStamp     # :950..961
  ProcessDelayTasks()                                      # :971
  if frameCount != UINT64_MAX: DispatchDisplaySync()       # :972..974
  FlushZindexUpdate                                        # :975
  FlushAnimation(nano)                                     # :976  → frameworks/core/pipeline_ng/pipeline_context.cpp:1335
  FlushFrameCallback                                       # :977
  FlushModifierAnimation(nano)                             # :978  → :7466 → window_->FlushAnimation
  if hasRunningAnimation: ...
  FlushTouchEvents / FlushCompatibleTouchEvents / FlushDragEvents  # :985..993
  FlushFrameCallbackFromCAPI                               # :1004
  if isFormRender_ && drawDelegate_: form 单次绘制         # :1008..1012
  FlushBuild()                                              # :1006 → :1745
  ReloadNodesResource()                                    # :1007
  taskScheduler_->StartRecordFrameInfo                     # :1019
  taskScheduler_->FlushTask()                              # :1020  → frameworks/core/pipeline_ng/ui_task_scheduler.cpp:300-340-340
  FlushPersistAfterLayoutTask                              # :1027
  FlushNodeChangeFlag                                      # :1029
  FlushAnimationClosure                                    # :1030
  TryCallNextFrameLayoutCallback                           # :1031
  if HasUIRunningAnimation(): RequestFrame()               # :1043..1044
  window_->FlushModifier()                                 # :1046
  FlushFrameRate()                                          # :1047 → :1718
  FlushAfterModifierTask                                    # :1054
  FlushMessages(...)                                        # :1068/1074 → :1412
  if onShow && onFocus && isWindowHasFocused_:             # :1080..1086
    FlushFocusView / FlushFocus / FlushFocusScroll
  HandleOnAreaChangeEvent / HandleVisibleAreaChangeEvent   # :1092..1099
  FlushAfterRenderTask                                      # :1111
  window_->FlushLayoutSize                                  # :1112
  window_->FlushVsync()                                     # :1113 → frameworks/core/components_ng/render/adapter/rosen_window.cpp:500
  FireAccessibilityEvents                                   # :1117
  ResSchedReport::LoadPageEvent                             # :1123
  window_->Unlock()                                         # :1125
```

观察要点：
- `frameCount==UINT64_MAX` 是 `ForceFlushVsync` 兜底哨兵（`frameworks/core/components_ng/render/adapter/rosen_window.cpp:222-228`），在此分支跳过 `DispatchDisplaySync`，避免污染 DisplaySync 时间线。
- `FlushBuild` 与 `taskScheduler_->FlushTask` 顺序硬绑定（Build 必先于 Layout/Render），否则新建节点不会进入当帧布局。
- `FlushMessages` 是 RS 提交边界（ADR-6）；在其之后的 RC 修改进入下一帧。

### Build 阶段

入口：`FlushBuild`（`frameworks/core/pipeline_ng/pipeline_context.cpp:2133`）。
```text
FlushBuild:
  vsyncListener_()                       # :1747  Arkoala hook
  FlushOnceVsyncTask()                   # :1751
  isRebuildFinished_ = false             # :1752
  FlushDirtyNodeUpdate()                 # frameworks/core/pipeline_ng/pipeline_context.cpp:1014
  isRebuildFinished_ = true
  FlushBuildFinishCallbacks()            # :1755
```
`FlushDirtyNodeUpdate`（`frameworks/core/pipeline_ng/pipeline_context.cpp:1014`）顺序：
1. `FlushFreezeNode()` (:678) — 解冻
2. `FlushDirtyPropertyNodes()` (:680) — 排空 `dirtyPropertyNodes_`，对每个节点 `ProcessPropertyDiff()`（NodeAPI 必须先于 ETS 重建）
3. `FlushPendingDeleteCustomNode()` (:682)
4. while 循环 ≤ `maxFlushTimes=3`（ADR-4）：取出 `dirtyNodes_` 局部副本，逐个 `customNode->Update()`；若 Update 又产生新 dirty，则再循环一次，最多 3 次
5. `FlushTSUpdates()` (:706) — TS 端可选增量

dirty 入队（`frame_node.cpp`）：
- `MarkDirtyNode(extraFlag)` (:3321)：Freeze 短路 → property diff 走 `AddDirtyPropertyNode` → 其余走 `MarkDirtyNode(measureBoundary, renderBoundary, flag)` (:3473)。
- 布局 dirty：`AddDirtyLayoutNode` (:3495)；渲染 dirty：`MarkNeedRender` (:3430)→`AddDirtyRenderNode`。
- `isPropertyDiffMarked_` / `isLayoutDirtyMarked_` / `isRenderDirtyMarked_` 保证单帧幂等。

### Layout 阶段

入口：`UITaskScheduler::FlushTask`（`frameworks/core/pipeline_ng/ui_task_scheduler.cpp:300-340-340`）。do-while 主循环（ADR-2）：

```text
multiLayoutCount_ = 1
do:
  if isLayouting_: multiLayoutCount_++; break       # :294
  FlushLayoutTask(force)                            # :313 → :131
  if NeedAdditionalLayout(): FlushLayoutTask 再一次  # :315
  FlushAfterLayoutTask                              # :318
  FlushSafeAreaPaddingProcess                       # :322
  FlushAfterLayoutCallbackInImplicitAnimationTask    # :326
while (--ENDORSE_LAYOUT_COUNT > 0 && needAdditional)
FlushAllSingleNodeTasks                             # :334
FlushRenderTask                                     # :337
```
- `FlushLayoutTask`：每个 dirty page 取 `FrameNode::CreateLayoutTask`（`frameworks/core/components_ng/base/frame_node.cpp:3513`）→ `Measure(parentConstraint)`（`:5895`）→ `Layout()`（`:6042`）。
- 重入：若布局阶段又产生 dirty，`FlushUITaskWithSingleDirtyNode` (`frameworks/core/pipeline_ng/pipeline_context.cpp:1471-1476`) 会延入 `AddSingleNodeToFlush` 由 `FlushAllSingleNodeTasks` 在末尾统一处理。

### Render 阶段

入口：`UITaskScheduler::FlushRenderTask`（`frameworks/core/pipeline_ng/ui_task_scheduler.cpp:230-266-266`）。
- 移动 `dirtyRenderNodes_` 到局部 → 逐个 `node->CreateRenderTask(force)`（`frameworks/core/components_ng/base/frame_node.cpp:3560`）。
- `CreateRenderTask` 通过 `CreatePaintWrapper` 构建 PaintWrapper：调用 `pattern_->BeforeCreatePaintWrapper`，清 `isRenderDirtyMarked_`（`:3078`），由 pattern 的 `CreateNodePaintMethod` 返回绘制方法或默认实现。
- `PaintWrapper::FlushRender`（`frameworks/core/components_ng/render/paint_wrapper.cpp:152-240`）：先更新 Content/Overlay/Foreground Modifier，再无条件调用 `StartRecording`；每类 Modifier 仅跳过同类型 Draw，未被覆盖的 Draw 按 Content → Foreground → Overlay 经 `FlushXxxDrawFunction → RSNode::DrawOnNode` 独立录制，最后调用 `StopRecordingIfNeeded`。free RenderContext 通过 `FREE_RS_CONTEXT_CHECK` 延迟到挂载主树后执行；其他情况仅对 CanvasNode 生效并委托 `RSCanvasNode::FinishRecording`，无活动录制或空 command list 不产生新的 recording 更新（ADR-5）。

### RS 提交边界

入口：`FlushMessages`（`frameworks/core/pipeline_ng/pipeline_context.cpp:1442-1449`）→ `Window::FlushTasks(callback)` → `RosenWindow::FlushTasks`（`frameworks/core/components_ng/render/adapter/rosen_window.cpp:425-431`）→ `rsUIDirector_->SendMessages(...)`（:382/385）。
- 旁路：`RosenWindow::FlushImplicitTransaction` (`:309`) 仅在 OnShow（多实例）与组件截图等极少数路径调用；`RosenRenderContext::FlushImplicitTransaction()` (`frameworks/core/components_ng/render/adapter/rosen_window.cpp:337-365`) 用于离帧推属性。
- 在 `FlushMessages` 之后才被产生的 RS modifier/属性变更，等待下一帧 `RequestFrame`。

### VSync 接收与帧合并

入口：`RosenWindow::RequestFrame`（`frameworks/core/components_ng/render/adapter/rosen_window.cpp:293`）：
- `!forceVsync_ && !onShow_` → 直接返回（后台不绘制，ADR-3）。
- `isRequestVsync_` 自合并（:265/268），同帧多次请求只产生一次 `rsWindow_->RequestVsync`（:272）。
- 注册超时 DFX：`PostVsyncTimeoutDFXTask`（:275 / 230-256）。500 ms 内无响应 → `ForceFlushVsync` 调用 `vsyncCallback_->onCallback(now, UINT64_MAX)`。

`Window::SetVsyncCallback`（`frameworks/core/common/window.cpp:64-75`）维护多容器回调列表，单次 VSync 经 `Window::OnVsync`（`frameworks/core/common/window.cpp:51-62`）扇出，再进入 `PipelineBase::OnVsyncEvent`（`frameworks/core/pipeline/pipeline_base.cpp:806`）。

### 渲染树同步与 isPendingState_ 生命周期

入口：`FrameNode::RebuildRenderContextTree`（`frameworks/core/components_ng/base/frame_node.cpp:3331`），在 `FlushTask` 阶段由各 dirty FrameNode 触发。链路：

```text
RebuildRenderContextTree(node):                            # frameworks/core/components_ng/base/frame_node.cpp:3331
  if !needSyncRenderTree_: return                          # :3335
  oldFrameChildren = move(frameChildren_)                   # :3342
  frameChildren_.clear()                                   # :3343
  GenerateRenderTreeFrameChildren(children)                # :3345 → :3366
    GenerateOneDepthVisibleFrameWithTransition(children)   # :3369
    if overlayNode_ visible: children.push_back            # :3370-3375
    if accessibilityFocusPaintNode_: children.push_back   # :3376-3378
  for child in children: frameChildren_.emplace(child)     # :3346-3348；另存 multiset 按 ZIndex 排序
  ProcessRenderTreeDiff(children, oldFrameChildren)         # :3351
    for new in children not in old: AttachToRenderTree(isPendingState_)  # :3398
    for old in old not in new: DetachFromRenderTree(isPendingState_)     # :3405
  renderContext_->RebuildFrame(node, children)            # :3354
  pattern_->OnRebuildFrame()                               # :3355
  if isDeleteRsNode_: parent->MarkNeedSyncRenderTree + RebuildRenderContextTree  # :3356-3362
  needSyncRenderTree_ = false                              # :3363
```

`children` 保持 `GenerateRenderTreeFrameChildren` 的遍历/追加顺序并传给 `ProcessRenderTreeDiff` 与 `RebuildFrame`；只有另存的 `frameChildren_` multiset 按 `ZIndexComparator` 排序。overlay 与 accessibility 节点被追加到 `children`，但不能据此推导其必定位于排序后的 `frameChildren_` 末尾。

isPendingState_ 配对（`frameworks/core/components_ng/base/frame_node.cpp:3417-3449`）：
- `AttachToRenderTree(isOnMainTree, recursive)`：`!isOnMainTree || isPendingState_` early-return；否则置 `isPendingState_=true` → `OnAttachToMainRenderTree()` → 递归子节点 Attach。
- `DetachFromRenderTree(isOnMainTree, recursive)`：`!isOnMainTree || !isPendingState_` early-return；否则置 `isPendingState_=false` → 递归子节点 Detach → `OnDetachFromMainRenderTree()`。
- 根节点构造时 `isPendingState_=true`（`frameworks/core/components_ng/base/frame_node.cpp:695-696`）；析构经 `CleanRenderTreeLifeCycle` 兜底 Detach（`:799`、`:3410-3415`）。
- `ProcessRenderTreeDiff` 传父节点 `isPendingState_` 作子节点 `isOnMainTree` 参数（`:3398/3405`）。

RS 子树重建（`frameworks/core/components_ng/render/adapter/rosen_render_context.cpp`）：`RebuildFrame`（`:5107`）按 `MountPolicy::MIXED` 分流。普通路径 `ReCreateRsNodeTree`（`:5459`）使用传入 `children`；MIXED 路径 `ReCreateMixedRsNodeTree`（`:5479`）忽略该参数，仅从宿主的 mixed render child list 构造目标列表（`:5266-5280`）。两条路径在本重建链路内最终由 `ReCreateRsNodeTreeByTargetList`（`:5498`）做 diff。源码另有独立的直接 RS 子节点操作路径，因此不把该结论扩展为全局“禁止绕过”。

渲染状态监控（`frameworks/core/components_ng/base/node_render_status_monitor.cpp`）：注册返回 ID+当前 state，`interfaces/napi/kits/observer/ui_observer.cpp:1747-1788` 随后立即执行首次回调。`resourceId=0` 的 OBSERVER 每节点仅一份，非零 resourceId 按 resourceId 去重。64 上限统计 FrameNode map key；公开 API 在注册前先检查上限，达到 64 条后拒绝后续注册并报告 161001。状态算法先检查目标节点的 visible/active/on-main-tree；目标无 parent 返回 OUT；遍历到 root 时直接返回 IN且不检查 root 状态；遍历未到 root 返回 OUT。该算法不读取 `isPendingState_` 或 RS 物理树状态。`WalkThroughAncestorForStateListener` 在 `PipelineContext::FlushVsync` 的 `FlushTask` 与资源重载之后执行（`frameworks/core/pipeline_ng/pipeline_context.cpp:1294-1303`），早于 `FlushAfterRenderTask`。

## 风险和开放问题

| 项 | 类型 | 影响 | 处理方式 | Owner |
|----|------|------|----------|-------|
| FlushDirtyNodeUpdate 单帧最多 3 轮重入，超出后剩余 dirtyNodes_ 漏到下一帧，可能引发视觉延迟 | 架构 | 中 | 在 Feat-02 Build 细化 spec 中加入边界场景 + 日志告警建议；当前不修复 | 渲染管线团队 |
| `ENDORSE_LAYOUT_COUNT=2` 之外的二次布局会 `RequestFrameOnLayoutCountExceeds` 延入下一帧，复杂布局/geometryTransition 易触发 | 架构 | 中 | 在 Feat-03 Layout spec 中量化触发条件，并保留行为 | 渲染管线团队 |
| `RosenWindow::RequestFrame` 用 `onShow_` 而非更细致的可见性，后台短暂前台切换可能错过一次 vsync 请求；需要 `ForceFlushVsync` 兜底 | 兼容性 | 低 | 文档化为已知行为；ForceFlushVsync 500ms 兜底保证不卡死 | 渲染管线团队 |
| Paint 阶段 Modifier 与 Draw fallback 并存，Draw 路径修改不会触发离帧动画，迁移过程中可能出现新旧组件行为不一致 | API | 中 | 在 Feat-04 Render spec 标注每个组件路径；不强制统一 | 渲染管线团队 |
| `FlushMessages` 之后的 RC 修改进入下一帧，组件代码在该边界后写属性会有一帧延迟 | 文档 | 低 | 文档化"RS 提交边界"概念；不在管线层做防御 | 渲染管线团队 |
| `frameCount==UINT64_MAX` 哨兵语义与 RS 真实 frameCount 共享同一参数，未来 RS 协议变更需注意 | 兼容性 | 低 | 在 Feat-05 vsync spec 标注；保留至少一处常量 | 渲染管线团队 |
| `ProcessRenderTreeDiff` 中 `isPendingState_` 作 `isOnMainTree` 传递，同帧跨父节点重上树时新父 Attach 因 `isPendingState_=true` early-return、旧父 Detach 错误置 false（R-14 已知缺陷） | 架构 | 中：导致 `OnAttachToMainRenderTree`/`OnDetachFromMainRenderTree` 回调错乱，依赖该回调的 Pattern（如 `ImagePattern::OnAttachToMainRenderTree`）受影响 | 当前以已知缺陷承接，不在本 Feat 修复；修复需保证跨父节点 ProcessRenderTreeDiff 时序，并同步验证 `OnAttachToMainRenderTree`/`OnDetachFromMainRenderTree` 重写方 | 渲染管线团队 |
| SDK 将 nodeRenderState 描述为参与/离开渲染树，源码却同时用 visible/active/on-main-tree 判定，且遇到 root 时不检查 root 状态 | 兼容性 | 中：应用收到的状态可能与仅按 RS 物理树理解的结果不同 | SDK 作为外部契约；源码偏差显式保留，后续行为变更需做 API 兼容评估 | ArkUI API / 渲染管线团队 |

## 设计审批

- [x] 需求基线已确认，设计覆盖 P0/P1 AC
- [x] 不涉及项已承接，N/A 和展开项都有结论
- [x] 涉及仓和模块职责清楚
- [x] 适用架构规则已识别并形成设计结论
- [x] 分层和子系统边界合规
- [x] API 变更有签名、权限、错误码和兼容性说明
- [x] BUILD.gn/bundle.json 影响明确
- [x] 设计输出和后续 Task 拆分明确
- [x] 关键设计决策有理由和影响说明
- [x] 风险和开放问题有 Owner

**结论:** 通过（已有实现补录）
