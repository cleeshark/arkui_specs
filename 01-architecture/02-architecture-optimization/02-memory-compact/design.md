# 架构设计

> 确认目标仓和模块的架构约束、关键设计决策、Spec 拆分方向。

## 设计元数据

| Field | Content |
|-------|---------|
| Design ID | DESIGN-Func-01-02-02 |
| 关联需求 | 已有能力补录（无独立 requirement.md） |
| 关联 Epic | 内存优化 |
| 目标 Feature | Feat-01 视效属性内存优化（材质/渐变/光照）、Feat-02 FrameNode 低频成员懒分配内存优化、Feat-03 EventHub 事件槽位延迟分配优化 |
| 复杂度 | 复杂 |
| 目标版本 | N/A（已有实现补录） |
| Owner | ArkUI SIG |
| 状态 | Baselined（已有实现补录） |

## 需求基线

> 需求基线详见 proposal.md。以下仅列出设计阶段需要额外强调的要点。

| 项 | 补充说明（如需） |
|----|------------------|
| 优化目标 | 降低无视效特性/无事件注册/无低频回调节点的常驻内存 |
| 优化边界 | 覆盖属性值组懒分配、RS 对象懒分配、Side-data 提取、RefPtr 槽位懒分配、几何快照懒分配；不含状态标志位域压缩（后续候选） |
| 实现现状 | 全部特性已落地于 ace_engine master，本设计为补录规格与架构文档 |

## 上下文和现状

### 涉及仓和模块

| 仓库 | 补充架构说明 |
|------|-------------|
| openharmony/arkui_ace_engine | 视效属性存储于 RenderContext（components_ng/render），FrameNode 低频成员与 EventHub 槽位存储于 components_ng/base 与 components_ng/event |

### 调用链层级分析

| 层 | 模块 | 职责 | 修改类型 |
|----|------|------|----------|
| JS bridge | `frameworks/bridge/declarative_frontend/jsview/js_view_abstract.cpp` | ArkTS 属性解析、版本分支 | 已有实现补录 |
| C API | `interfaces/native/node/style_modifier.cpp` | NDK 属性校验与 modifier 分发 | 已有实现补录 |
| 框架 API | `frameworks/core/components_ng/base/view_abstract.cpp` | 通过 ACE_UPDATE_NODE_RENDER_CONTEXT 写入 RenderContext | 已有实现补录 |
| 属性存储 | `frameworks/core/components_ng/render/render_context.h` | 视效属性组懒分配（unique_ptr）+ 独立属性 optional | 已有实现补录 |
| 属性结构体 | `frameworks/core/components_ng/render/render_property.h` | 视效属性组结构体定义 | 已有实现补录 |
| 材质专用存储 | `frameworks/core/components/common/properties/ui_material.h` | UiMaterialInfo 聚合结构（shared_ptr 懒分配） | 已有实现补录 |
| 渲染适配 | `frameworks/core/components_ng/render/adapter/rosen_render_context.h` | RS Modifier 第二层懒分配（shared_ptr） | 已有实现补录 |
| FrameNode 主体 | `frameworks/core/components_ng/base/frame_node.h` | 低频成员懒分配（extensionData_/eventHub_/focusHub_/快照/RefPtr 槽位） | 已有实现补录 |
| Side-data 结构 | `frameworks/core/components_ng/base/frame_node_extension.h` | FrameNodeExtension 聚合低频成员 | 已有实现补录 |
| 几何节点 | `frameworks/core/components_ng/base/geometry_node.h` | GeometryNode 懒成员（margin/padding/safeArea） | 已有实现补录 |
| 多线程入口 | `frameworks/core/components_ng/base/frame_node_multi_thread.cpp` | 懒分配 UI 线程保护（PostAfterAttachMainTreeTask） | 已有实现补录 |
| 事件中枢 | `frameworks/core/components_ng/event/event_hub.h` | EventHub 本体延迟 + 8 回调集 + 三大子 Hub | 已有实现补录 |
| 手势 Hub | `frameworks/core/components_ng/event/gesture_event_hub.h` | 7 actuator 槽位延迟分配 | 已有实现补录 |
| 输入 Hub | `frameworks/core/components_ng/event/input_event_hub.h` | 两段式延迟（暂存→命中测试物化） | 已有实现补录 |
| 焦点 Hub | `frameworks/core/components_ng/event/focus_event_handler.h` | FocusCallbackEvents 宏驱动聚合延迟 | 已有实现补录 |

检查项：
- [x] 调用链每一层都已覆盖（从 JS bridge 到 RS 渲染后端）
- [x] 每层职责边界清晰，无跨层违规调用
- [x] 每层修改类型明确（均为已有实现补录）

### 适用架构规则

| Rule ID | 适用原因 | 设计结论 | 验证方式 |
|---------|----------|----------|----------|
| OH-ARCH-LAYERING | 涉及 JS bridge→API→Property→Render→Layout 多层 | 视效属性写入 RenderContext 不触发 Measure/Layout，懒分配在 Property/Render 层闭环 | 架构评审/源码审查 |
| OH-ARCH-COMPONENT-BUILD | 无新增构建目标 | 内存优化为内部机制，无 BUILD.gn/bundle.json 变更 | 构建验证 |
| OH-ARCH-ERROR-LOG | 无新增错误码 | 懒分配失败无显式错误码，依赖 nullptr 守卫 | 源码审查 |

## 不涉及项承接

| 维度 | 设计结论 |
|------|----------|
| 对外 API 变更 | 不涉及，本特性为框架内部内存优化机制 |
| 构建系统 | 不涉及，无 BUILD.gn/bundle.json 变更 |
| 跨进程/IPC | 不涉及，懒分配在进程内 UI 线程闭环 |
| 持久化/序列化 | 不涉及，存储载体变化对序列化透明 |
| 状态标志位域压缩 | 不涉及，本特性优化范围不含标志位压缩（后续候选） |

## 关键设计决策

| 决策 ID | 问题 | 推荐方案 | 探索过的替代方案 | 取舍理由 | 影响 |
|---------|------|----------|-----------------|----------|------|
| ADR-1 | 视效属性存储载体选择 | 全部归 RenderContext（RefPtr 侧结构），不进 LayoutProperty/PaintProperty | 存入 LayoutProperty；存入 PaintProperty | 视效属性不影响测量/布局，归 RenderContext 保持脏标记分层（PROPERTY_UPDATE_RENDER vs MEASURE） | Feat-01 AC-1.4 |
| ADR-2 | 视效属性懒分配机制 | 双层：属性值组 unique_ptr 懒分配 + RS Modifier shared_ptr 第二层懒分配 | 单层 unique_ptr；单层 shared_ptr | 双层独立分配/释放，未渲染节点不创建 RS 对象；代价是 Reset 值不立即释放 RS 残留 | Feat-01 AC-4.2 |
| ADR-3 | 材质数据存储结构 | 双存储：MaterialPreParams 组存原属性快照 + uiMaterial_ shared_ptr 存材质本体 | 单一材质结构；合并到 BackgroundProperty 组 | 材质生效前需保存原属性供 restore，双存储分离关注点；suppress 时 savedMaterialForSuppress_ 独立持有 | Feat-01 AC-5.3 |
| ADR-4 | 状态标志存储方式 | 普通 bool 成员，未位域压缩 | 位域（:1）；联合体 | 位域引入对齐与并发问题，bool 可读性高；优化范围限定为属性值组与 RS 对象 | Feat-01 AC-6.3 |
| ADR-5 | Gradient 重组对象回收粒度 | clear 仅清 vector 内容不释放组，reset 释放组结构体（含 vector） | reset 即 clear；合并 clear/reset | 区分"清空 stop"与"释放组"两种语义，满足不同场景 | Feat-01 AC-6.4 |
| ADR-6 | FrameNode 低频成员存储载体 | Side-data struct 提取（FrameNodeExtension）聚合 customPropertyMap/destroyCallbacks/nodeName 等 | 逐成员 unique_ptr；内嵌 FrameNode | 聚合到 side-data struct 减少指针数量，整体懒分配 | Feat-02 AC-1.4 |
| ADR-7 | NDK 回调成员载体选型 | std::unique_ptr<std::function> 而非裸 std::function 或 optional<std::function> | 裸 std::function；optional<std::function> | 空 std::function 常驻 32-48 字节，unique_ptr 压到 8 字节；优于 optional 的二次构造 | Feat-02 AC-2.3 |
| ADR-8 | GetExtensionData 线程安全策略 | 不做锁保护，标注 UI thread only，多线程经 PostAfterAttachMainTreeTask 投递 | 加 mutex；atomic 标志 | UI 线程单线程访问是 ArkUI 前提，加锁引入性能开销与死锁风险 | Feat-02 AC-6.3 |
| ADR-9 | accessibilityProperty_ 懒分配门控 | 独立布尔 isAccessibilityPropertyInitialized_ 守卫，detach 门控含系统无障碍开关 | RefPtr 空检查；纯系统开关 | 区分"节点级懒"与"系统级开关"两层门控，避免无障碍关闭时仍触发 detach | Feat-02 AC-4.3 |
| ADR-10 | 懒分配成员访问器范式 | 双访问器：GetOrCreate 写（触发分配）+ Get/IfExist 只读（不触发） | 仅 GetOrCreate；统一 Get | 只读查询路径（Inspector/dump/clone）不得触发分配，双访问器分离读写 | Feat-02 AC-5.3 |
| ADR-11 | frameProxy_ 分配时机 | 构造期立即分配，OnDelete 主动 reset | 构造期懒分配；不 reset | FrameProxy 持子节点索引快照，构造期即需要；复用前必须清空避免悬挂 | Feat-02 AC-6.2 |
| ADR-12 | EventHub 槽位延迟分配架构 | 三级：EventHub 本体（L0）→ 8 回调集/三大子 Hub（L1）→ actuator（L2） | 两级；单级整体分配 | 三级延迟使无事件节点零 EventHub，无回调集节点零槽位 | Feat-03 AC-1.2 |
| ADR-13 | InputEventHub actuator 分配时机 | 两段式：Set* 暂存到 userFunc_，命中测试时 CreateXxxActuator 物化 | Set* 时立即创建；命中测试时统一创建 | 注册与物化分离，注册后未经历命中测试不创建 actuator；暂存允许命中测试时按需创建 | Feat-03 AC-5.2 |
| ADR-14 | FocusHub 归属 | 挂 FrameNode（frameworks/core/components_ng/base/frame_node.h:1968）而非 EventHub，EventHub.GetOrCreateFocusHub 仅转发 | 挂 EventHub；挂 GestureEventHub | 焦点逻辑与事件逻辑解耦，FocusHub 可独立于 EventHub 创建 | Feat-03 AC-2.2 |
| ADR-15 | FocusCallbackEvents 延迟粒度 | 宏驱动聚合，13 回调共享一对象，全有或全无 | 逐回调延迟；逐字段 optional | 宏减少重复代码，聚合对象减少指针数量；代价是注册任一回调分配全部 13 字段 | Feat-03 AC-6.2 |
| ADR-16 | Fire* 派发方法分配语义 | null 守卫静默跳过，不触发分配 | 派发时按需创建；派发时报错 | 派发路径零分配，只有 Set*/GetOrCreate*/命中测试触发分配 | Feat-03 AC-6.3 |

## 设计骨架

### 骨架范围

| 骨架项 | 目标 | 不包含 | 验证方式 |
|--------|------|--------|----------|
| 视效属性内存优化 | RenderContext 上视效属性组/独立属性/材质/RS Modifier 的懒分配 | 视效属性 API 参数行为（属 04-03-02） | 源码审查 |
| FrameNode 低频成员懒分配 | Side-data 提取/function 包裹/几何快照/RefPtr 槽位的懒分配与回收 | 子节点懒构建（LazyForEach，属语法层） | 源码审查 |
| EventHub 槽位延迟分配 | 三级延迟（本体/回调集/actuator）+ 两段式 + 聚合槽位 | EventManager 派发逻辑（属事件框架） | 源码审查 |

### 骨架 Spec 拆分

| Task ID | 目标 | 受影响文件 | AC |
|---------|------|----------|-----|
| TASK-SKELETON-1 | 视效属性内存优化规格 | `01-architecture/02-architecture-optimization/02-memory-compact/Feat-01-visual-effect-memory-opt-spec.md` | Feat-01 AC-1.1 至 AC-6.4 |
| TASK-SKELETON-2 | FrameNode 低频成员懒分配规格 | `01-architecture/02-architecture-optimization/02-memory-compact/Feat-02-framenode-lazy-member-spec.md` | Feat-02 AC-1.1 至 AC-6.4 |
| TASK-SKELETON-3 | EventHub 槽位延迟分配规格 | `01-architecture/02-architecture-optimization/02-memory-compact/Feat-03-eventhub-slot-deferred-spec.md` | Feat-03 AC-1.1 至 AC-6.4 |

## 后续 Task 拆分

| Task ID | 目标 | 受影响文件 | 依赖 |
|---------|------|----------|------|
| TASK-MEMORY-COMPACT-1 | 补录视效属性内存优化 spec | `Feat-01-visual-effect-memory-opt-spec.md` | 已有实现 |
| TASK-MEMORY-COMPACT-2 | 补录 FrameNode 低频成员懒分配 spec | `Feat-02-framenode-lazy-member-spec.md` | 已有实现 |
| TASK-MEMORY-COMPACT-3 | 补录 EventHub 槽位延迟分配 spec | `Feat-03-eventhub-slot-deferred-spec.md` | 已有实现 |
| TASK-MEMORY-COMPACT-4 | 后续：状态标志位域压缩（候选） | — | 本特性完成后评估 |

## API 签名、Kit 与权限

### 新增 API

N/A，本特性为框架内部内存优化机制，无新增对外 API。

### 变更/废弃 API

N/A，无 API 变更或废弃。

## 构建系统影响

### BUILD.gn 变更

```
无变更。本特性为已有内部实现，不涉及 BUILD.gn 修改。
```

### bundle.json 变更

无变更。不新增部件或修改依赖关系。

## 可选设计扩展

### 架构图

```mermaid
graph TB
    subgraph FrameNode["FrameNode (frame_node.h)"]
        FN_Main["主成员（构造期分配）<br/>renderContext_/pattern_/frameProxy_<br/>paintProperty_/layoutProperty_/geometryNode_"]
        FN_Lazy["低频成员（懒分配）<br/>extensionData_/eventHub_/focusHub_<br/>accessibilityProperty_/各快照"]
    end

    subgraph RenderContext["RenderContext (render_context.h)"]
        RC_Groups["视效属性组（unique_ptr 懒分配）<br/>Gradient/PointLight/MaterialPreParams<br/>Background/Foreground/Graphics/Visual<br/>EdgeLight/UnionEffect/BdImage"]
        RC_Independent["独立属性（optional 内联）<br/>SphericalEffect/Opacity/TransformMatrix"]
        RC_Material["材质主信息<br/>uiMaterial_ (shared_ptr)"]
    end

    subgraph RosenRenderContext["RosenRenderContext (rosen_render_context.h)"]
        RRC_Modifiers["RS Modifier 第二层（shared_ptr 懒分配）<br/>GraphicModifiers/BackgroundModifier<br/>GradientStyleModifier"]
    end

    subgraph EventHub["EventHub (event_hub.h)"]
        EH_Callbacks["8 回调集（RefPtr 懒分配）<br/>Appear/Area/Size/AttachDetach<br/>EnabledNdk/KeyboardShortcut/DragDrop/VisibleArea"]
        EH_SubHubs["三大子 Hub<br/>GestureEventHub/InputEventHub"]
    end

    subgraph FrameNodeExtension["FrameNodeExtension (side-data)"]
        FNE_Members["customPropertyMap/destroyCallbacks<br/>nodeName/3 回调函数"]
    end

    FN_Lazy --> RC_Groups
    FN_Lazy --> EH_Callbacks
    FN_Lazy --> FNE_Members
    RC_Groups --> RRC_Modifiers
    RC_Material --> RRC_Modifiers
```

### 数据模型设计

| 数据结构 | 定义位置 | 存储方案 | 懒分配机制 |
|----------|----------|----------|------------|
| GradientProperty | `frameworks/core/components_ng/render/render_property.h:280` | RenderContext 的 `propGradient_` unique_ptr | 组级 make_unique |
| PointLightProperty | `frameworks/core/components_ng/render/render_property.h:191` | RenderContext 的 `propPointLight_` unique_ptr | 组级 make_unique |
| MaterialPreProperty | `frameworks/core/components_ng/render/render_property.h:202` | RenderContext 的 `propMaterialPreParams_` unique_ptr | 组级 make_unique |
| UiMaterialInfo | `frameworks/core/components/common/properties/ui_material.h:137` | RenderContext 的 `uiMaterial_` shared_ptr | shared_ptr make_shared |
| GraphicModifiers | `frameworks/core/components_ng/render/adapter/rosen_render_context.h:1033` | RosenRenderContext 的 `graphics_` unique_ptr | 双层：unique_ptr 组 + 内含 shared_ptr Modifier |
| FrameNodeExtension | `frameworks/core/components_ng/base/frame_node_extension.h:37` | FrameNode 的 `extensionData_` unique_ptr | side-data struct make_unique |
| AppearCallbackSet | `frameworks/core/components_ng/event/event_hub_callback_sets.h:23` | EventHub 的 `appearCallbackSet_` RefPtr | RefPtr MakeRefPtr |
| FocusCallbackEvents | `frameworks/core/components_ng/event/focus_event_handler.h:74` | FocusHub 的 `focusCallbackEvents_` RefPtr | 宏驱动 MakeRefPtr |

### 资源所有权矩阵

| 资源 | 创建方 | 持有方 | 销毁触发 | 实际释放 | 异常回收 |
|------|--------|--------|----------|----------|----------|
| RenderContext 视效属性组 | GetOrCreate##group | RenderContext unique_ptr | Reset##group / 析构 | reset() | nullptr 守卫 |
| uiMaterial_ | SetSystemMaterial 等 | RenderContext shared_ptr | 析构 | 引用计数归零 | MaterialProcessor Unregister |
| RS Modifier | OnXxxUpdate | RosenRenderContext shared_ptr | DetachModifiers / 析构 | 引用计数归零 | 残留一帧由 Detach 兜底 |
| extensionData_ | GetExtensionData | FrameNode unique_ptr | 析构 | reset() | UI 线程 only |
| eventHub_ | CreateEventHubInner | FrameNode RefPtr | 析构 | 引用计数归零 | nullptr 守卫 |
| 回调集槽位 | GetOrCreateXxxSet | EventHub RefPtr | 析构 | 引用计数归零 | Fire* null 守卫 |
| InputEventHub actuator | CreateXxxActuator | InputEventHub RefPtr | 析构 | 引用计数归零 | CHECK_NULL_VOID 守卫 |

### 线程与并发模型

| 操作 | 发起线程 | 回调线程 | 跨进程边界 | 线程安全 | 重入约束 |
|------|----------|----------|------------|----------|----------|
| GetExtensionData 懒分配 | UI 线程 | UI 线程 | 无 | 仅 UI 线程安全 | 多线程须 PostAfterAttachMainTreeTask |
| GetOrCreate 视效属性组 | UI 线程 | UI 线程 | 无 | 仅 UI 线程安全 | 同上 |
| EventHub 槽位 GetOrCreate | UI 线程 | UI 线程 | 无 | 仅 UI 线程安全 | 同上 |
| InputEventHub 命中测试物化 | UI 线程 | UI 线程 | 无 | 仅 UI 线程安全 | 同上 |

## 详细设计

### 视效属性内存优化

视效属性（材质/渐变/光照/模糊/滤镜/阴影）的内存优化通过四层机制实现：

1. **属性组懒分配**（`frameworks/core/components_ng/property/property.h:79`）：`ACE_DEFINE_PROPERTY_GROUP` 宏展开为 `std::unique_ptr<组结构体>` 成员 + GetOrCreate/Get/Reset 三方法。首次 Update 触发 make_unique，Reset 释放。

2. **独立属性 optional 内联**（`frameworks/core/components_ng/property/property.h:285`）：高频或独立属性（Opacity/TransformMatrix/SphericalEffect 等）以 `std::optional` 直接内联在 RenderContext，NearEqual 同值短路。

3. **材质主信息 shared_ptr 懒分配**（`frameworks/core/components_ng/render/render_context.cpp:304`）：`uiMaterial_` 聚合 material/immersiveConfig/transparencyCallbackId/materialColorModeChangeCallback，首次任一材质写入触发 make_shared。

4. **RS Modifier 第二层懒分配**（`frameworks/core/components_ng/render/adapter/rosen_render_context.h:1033`）：`graphics_` unique_ptr 包 8 个 shared_ptr Modifier，各功能 Modifier 独立 shared_ptr 懒分配。

材质双存储协同：MaterialPreParams 组（`frameworks/core/components_ng/render/render_context.h:731`）存原属性快照，uiMaterial_（`frameworks/core/components_ng/render/render_context.h:1043`）存材质本体，suppress 时 savedMaterialForSuppress_（`frameworks/core/components_ng/render/render_context.h:1052`）持有快照，restore 须同时恢复两处。

### FrameNode 低频成员懒分配

FrameNode 低频成员通过五类载体实现懒分配：

1. **Side-data struct 提取**（`frameworks/core/components_ng/base/frame_node_extension.h:37`）：customPropertyMap/destroyCallbacks/nodeName 等聚合到 FrameNodeExtension，`extensionData_` unique_ptr 懒分配（`frameworks/core/components_ng/base/frame_node.h:1978`）。

2. **std::function 包 unique_ptr**（`frameworks/core/components_ng/base/frame_node.h:1958`）：ndkColorModeUpdateCallback_/ndkFontUpdateCallback_/measureCallback_ 从裸 function 改为 unique_ptr<function>，未注册时仅 8 字节。

3. **几何快照懒分配与回收**（`frameworks/core/components_ng/base/frame_node.h:1974-1977`）：lastFrameRect_/lastParentOffsetToWindow_ 为 unique_ptr，lastHostParentOffsetToWindow_ 为 shared_ptr，InitLastArea 触发分配，ResetLastFrameNodeRect 释放。

4. **RefPtr 槽位懒分配**（`frameworks/core/components_ng/base/frame_node.h:1966-1968`）：eventHub_/focusHub_/accessibilityProperty_/extensionHandler_/dragDropRelatedConfigurations_ 等构造期 null，GetOrCreate 时创建。accessibilityProperty_ 用 isAccessibilityPropertyInitialized_ 布尔守卫（`frameworks/core/components_ng/base/frame_node.h:1950`）。

5. **回收机制**（`frameworks/core/components_ng/base/frame_node.cpp:776`）：OnDelete 释放 frameProxy_ 与 nodeAnimatablePropertyMap_，析构释放 extensionData_ 与各槽位。

双访问器范式（`frameworks/core/components_ng/base/frame_node.cpp:2245`）：GetDragPreviewOptionIfExist 只读不触发分配，GetOrCreateDragDropRelatedConfigurations 写触发分配。

### EventHub 槽位延迟分配

EventHub 三级延迟分配：

1. **Level 0：EventHub 本体**（`frameworks/core/components_ng/event/event_hub.cpp:26`）：EventHub() = default 零初始化，FrameNode 构造期 eventHub_ 为 null，首次事件注册触发 CreateEventHubInner（`frameworks/core/components_ng/base/frame_node.cpp:826`）。

2. **Level 1：8 回调集 + 三大子 Hub**（`frameworks/core/components_ng/event/event_hub.cpp:30-82`）：Appear/Area/Size/AttachDetach/EnabledNdk/KeyboardShortcut/DragDrop/VisibleArea 各自 RefPtr GetOrCreate。GestureEventHub/InputEventHub 由 EventHub 延迟（`frameworks/core/components_ng/event/event_hub.cpp:808`），FocusHub 由 FrameNode 直接延迟（`frameworks/core/components_ng/base/frame_node.h:1968`）。

3. **Level 2：actuator 槽位**：GestureEventHub 7 actuator（touch/click/parallelClick/longPress/pan/drag/scrollable）在 Set* 时立即创建。InputEventHub 7 actuator（mouse/hover/hoverMove/hoverEffect/axis/coastingAxis/accessibilityHover）两段式：Set* 暂存到 userFunc_，命中测试时 CreateXxxActuator 物化（`frameworks/core/components_ng/event/input_event_hub.cpp:175`）。

FocusCallbackEvents 聚合槽位（`frameworks/core/components_ng/event/focus_event_handler.h:27`）：ACE_DEFINE_FOCUS_EVENT 宏为 13 个焦点回调生成 Set/Clear/Get，Set 时 MakeRefPtr 分配整个 FocusCallbackEvents 对象。

Fire* 派发不触发分配（`frameworks/core/components_ng/event/event_hub.cpp:676`）：所有 Fire* 方法以 null 守卫静默跳过，只有 Set*/GetOrCreate*/命中测试触发分配。

## 风险和开放问题

| 项 | 类型 | 影响 | 处理方式 | Owner |
|----|------|------|----------|-------|
| RS Modifier 残留一帧 | 架构 | 中 | 属性值 Reset 后 RS Modifier 不立即释放，由 DetachModifiers 兜底 | ArkUI SIG |
| GetExtensionData UI 线程 only | 架构 | 中 | 多线程访问须 PostAfterAttachMainTreeTask，文档已标注 | ArkUI SIG |
| FocusCallbackEvents 聚合粒度全有或全无 | 架构 | 低 | 注册任一焦点回调分配全部 13 字段，后续可拆分 | ArkUI SIG |
| 状态标志未位域压缩 | 架构 | 低 | 本特性优化范围不含标志压缩，列为后续候选 Task | ArkUI SIG |
| uiMaterial_ shared_ptr 引用计数 | 架构 | 中 | MaterialProcessor 跨节点持有引用，需验证无循环引用 | ArkUI SIG |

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
