# 特性规格

## 概述

| 字段 | 内容 |
|------|------|
| 特性名称 | EventHub 事件槽位延迟分配优化 |
| 特性编号 | Func-01-02-02-Feat-03 |
| 所属 Epic | 内存优化 |
| 优先级 | P1 |
| 目标版本 | N/A（已有实现补录） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 复杂 |

本特性补录 ace_engine EventHub 事件槽位的三级延迟分配实现。EventHub 是 components_ng 节点的事件中枢，承载多种事件回调。延迟分配分三级：Level 0（EventHub 本体由 FrameNode 延迟创建）、Level 1（8 类回调集 + Gesture/Input/Focus 三大子 Hub 由 EventHub 延迟创建）、Level 2（各 actuator 槽位由子 Hub 延迟创建，其中 InputEventHub 采用两段式：注册时暂存，命中测试时才物化）。EventHub 构造函数 `= default`，零成员初始化，无事件注册的节点不分配任何事件槽位。本文档只描述当前实现，不提出行为修改。

## 本次变更范围（Delta）

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | `01-architecture/02-architecture-optimization/02-memory-compact/Feat-03-eventhub-slot-deferred-spec.md` | 新增 EventHub 槽位延迟分配规格。 |
| MODIFIED | `index.md` | 由生成器写入 Feat-03 注册项。 |
| REMOVED | 无 | 不删除任何现有规格或源码。 |

## 输入文档

- 规格索引：`index.md`
- 设计文档：`01-architecture/02-architecture-optimization/02-memory-compact/design.md`
- 主要源码定位：
  - `frameworks/core/components_ng/event/event_hub.h`（EventHub 类声明与内联回调集结构）
  - `frameworks/core/components_ng/event/event_hub.cpp`（GetOrCreate 实现、Fire* 派发、Clear* 回收）
  - `frameworks/core/components_ng/event/event_hub_callback_sets.h`（6 个回调集槽位结构体）
  - `frameworks/core/components_ng/event/gesture_event_hub.h`（GestureEventHub actuator 槽位）
  - `frameworks/core/components_ng/event/input_event_hub.h`（InputEventHub 两段式暂存载体）
  - `frameworks/core/components_ng/event/input_event_hub.cpp`（CreateXxxActuator 物化）
  - `frameworks/core/components_ng/event/focus_event_handler.h`（ACE_DEFINE_FOCUS_EVENT 宏与 FocusCallbackEvents 聚合）

## 用户故事

### US-1: EventHub 本体延迟创建

**作为** ArkUI 框架开发者
**我想要** EventHub 本体在 FrameNode 上延迟创建，构造期不分配
**以便** 无任何事件注册的纯布局节点不分配 EventHub 对象

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-1.1 | WHEN 检查 FrameNode 的 eventHub_ 成员 THEN 为 `RefPtr<EventHub>`，构造期 null，证据为 `frameworks/core/components_ng/base/frame_node.h:1966` | 正常 |
| AC-1.2 | WHEN 检查 EventHub 构造函数 THEN `EventHub::EventHub() = default`，零成员初始化，所有槽位指针默认 nullptr，证据为 `frameworks/core/components_ng/event/event_hub.cpp:26` | 正常 |
| AC-1.3 | WHEN 首次调用事件注册入口（如 SetOnAreaChangeCallback/GetOrCreateGestureEventHub 等）THEN 经 `CreateEventHubInner()` 调用 `pattern_->CreateEventHub()` 创建，证据为 `frameworks/core/components_ng/base/frame_node.cpp:826` | 正常 |
| AC-1.4 | WHEN 只读调用 `GetEventHub<T>()` THEN 若 eventHub_ 为空返回 nullptr，不触发创建，证据为 `frameworks/core/components_ng/base/frame_node.h:1966` | 正常 |

### US-2: 三大子 Hub 延迟创建

**作为** ArkUI 框架开发者
**我想要** GestureEventHub/InputEventHub/FocusHub 由 EventHub（或 FrameNode）延迟创建
**以便** 未注册手势/鼠标/焦点的节点不分配对应子 Hub

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-2.1 | WHEN 调用 `GetOrCreateGestureEventHub()` THEN 若 gestureEventHub_ 为空则 `CreateGestureEventHub()` 创建，证据为 `frameworks/core/components_ng/event/event_hub.cpp:808` | 正常 |
| AC-2.2 | WHEN 检查 FocusHub 归属 THEN focusHub_ 是 FrameNode 的直接成员（非 EventHub 成员），EventHub 的 GetOrCreateFocusHub 仅转发到 FrameNode，证据为 `frameworks/core/components_ng/base/frame_node.h:1968`、`frameworks/core/components_ng/event/event_hub.cpp:844` | 边界 |
| AC-2.3 | WHEN EventHub 未创建但调用 FrameNode::GetOrCreateFocusHub THEN FocusHub 可独立创建，不依赖 EventHub 先创建，证据为 `frameworks/core/components_ng/base/frame_node.h:1968` | 边界 |

### US-3: EventHub 回调集槽位延迟分配

**作为** ArkUI 框架开发者
**我想要** Appear/Area/Size/AttachDetach/EnabledNdk/KeyboardShortcut/DragDrop/VisibleArea 等 8 类回调集以 `RefPtr` 延迟分配
**以便** 未注册对应事件的节点不分配回调集对象

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-3.1 | WHEN 检查 6 个基础回调集 GetOrCreate THEN Appear/Area/Size/AttachDetach/EnabledNdk/KeyboardShortcut 各自 `if (xxxSet_) return; xxxSet_ = MakeRefPtr<T>()` 模式，证据为 `frameworks/core/components_ng/event/event_hub.cpp:30`、`frameworks/core/components_ng/event/event_hub.cpp:39`、`frameworks/core/components_ng/event/event_hub.cpp:48`、`frameworks/core/components_ng/event/event_hub.cpp:57`、`frameworks/core/components_ng/event/event_hub.cpp:66`、`frameworks/core/components_ng/event/event_hub.cpp:75` | 正常 |
| AC-3.2 | WHEN 检查 DragDrop/VisibleArea 回调集 THEN 同样 GetOrCreate 模式延迟分配，证据为 `frameworks/core/components_ng/event/event_hub.cpp:290`、`frameworks/core/components_ng/event/event_hub.cpp:317` | 正常 |
| AC-3.3 | WHEN 调用 FireOnAppear 等派发方法 THEN 以 `if (xxxSet_ && xxxSet_->callback)` 守卫开头，槽位未分配时静默 return 不报错不分配，证据为 `frameworks/core/components_ng/event/event_hub.cpp:676` | 正常 |

### US-4: DragDrop/VisibleArea 三级嵌套延迟

**作为** ArkUI 框架开发者
**我想要** DragDropCallbackSet 与 VisibleAreaChangeCallbackSet 在外层集延迟后，内层 inner/customer 或 user/inner/throttled 各自再延迟分配
**以便** 仅注册 onDragStart 的节点不分配 customer 侧的 9 个回调槽位

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-4.1 | WHEN 检查 DragDropCallbackSet 内部 THEN innerDragDropCallback/customerDragDropCallback 各自经 GetOrCreate 延迟，dragDropCallbackSet_ 本身也延迟，构成三级嵌套，证据为 `frameworks/core/components_ng/event/event_hub.cpp:290`、`frameworks/core/components_ng/event/event_hub.h:358` | 正常 |
| AC-4.2 | WHEN 检查 VisibleAreaChangeCallbackSet 内部 THEN userVisibleAreaChange/innerVisibleAreaChange/throttledVisibleAreaChange 三个 config 各自经 GetOrCreate 延迟，证据为 `frameworks/core/components_ng/event/event_hub.cpp:317` | 正常 |
| AC-4.3 | WHEN 仅注册 onDragStart THEN 仅分配 dragDropCallbackSet_ 与 customerDragDropCallback，innerDragDropCallback 不分配，证据为 `frameworks/core/components_ng/event/event_hub.cpp:290` | 边界 |

### US-5: InputEventHub 两段式延迟

**作为** ArkUI 框架开发者
**我想要** InputEventHub 的 mouse/hover/axis 等 actuator 不在 Set* 注册时立即创建，而是先暂存到 userFunc_ 与 inputEvents_ 列表，命中测试收集阶段才 CreateXxxActuator 物化
**以便** 注册后未经历命中测试的节点不创建 actuator 对象，且注册与物化分离允许命中测试时按需创建

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-5.1 | WHEN 调用 Set* 注册 mouse/hover/axis 回调 THEN 回调暂存到 userMouseFunc_/userHoverFunc_ 等成员，actuator 不立即创建，证据为 `frameworks/core/components_ng/event/input_event_hub.h:352-376` | 正常 |
| AC-5.2 | WHEN 命中测试收集阶段调用 ProcessMouseTestHit THEN 调用 CreateMouseEventActuator，若暂存源全空则 CHECK_NULL_VOID 守卫直接 return 不创建，证据为 `frameworks/core/components_ng/event/input_event_hub.cpp:47`、`frameworks/core/components_ng/event/input_event_hub.cpp:175` | 正常 |
| AC-5.3 | WHEN CreateMouseEventActuator 物化 THEN 首次创建 actuator 并把暂存 userFunc/inputEvents 搬入，清空暂存列表，证据为 `frameworks/core/components_ng/event/input_event_hub.cpp:175` | 正常 |
| AC-5.4 | WHEN 对比 GestureEventHub 的 touch/click actuator THEN Gesture Hub 在 Set* 时立即创建 actuator，与 InputEventHub 两段式不同，证据为 `frameworks/core/components_ng/event/event_hub.cpp:808` | 边界 |

### US-6: FocusCallbackEvents 聚合槽位与派发不触发分配

**作为** ArkUI 框架开发者
**我想要** FocusHub 的 13 个焦点回调共享一个 focusCallbackEvents_ 聚合对象（宏驱动延迟），且 Fire* 派发方法不触发任何分配
**以便** 注册任一焦点回调才分配聚合对象，事件派发路径零分配

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-6.1 | WHEN 检查 FocusCallbackEvents 延迟机制 THEN `ACE_DEFINE_FOCUS_EVENT` 宏为每个回调生成 Set/Clear/Get，Set 时 `if (!focusCallbackEvents_) focusCallbackEvents_ = MakeRefPtr<FocusCallbackEvents>()`，证据为 `frameworks/core/components_ng/event/focus_event_handler.h:27` | 正常 |
| AC-6.2 | WHEN 注册任一焦点回调 THEN 分配整个 FocusCallbackEvents 对象（含全部 13 字段空 std::function），粒度为全有或全无，证据为 `frameworks/core/components_ng/event/focus_event_handler.h:27` | 边界 |
| AC-6.3 | WHEN 调用 FireOnAppear/FireOnAreaChanged/FireOnSizeChanged/FireOnDrag* 等派发方法 THEN 全部以 null 守卫静默跳过，不触发槽位分配，证据为 `frameworks/core/components_ng/event/event_hub.cpp:676` | 正常 |
| AC-6.4 | WHEN 检查分配触发时机 THEN 只有 Set*/GetOrCreate*/命中测试触发分配，Fire* 不触发，不能描述为"事件派发触发槽位分配"，证据为 `frameworks/core/components_ng/event/event_hub.cpp:676`、`frameworks/core/components_ng/event/event_hub.cpp:30` | 边界 |

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|-------|----------|-----------|----------|------|
| AC-1.1 | R-1, R-2 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.h:1966` |
| AC-1.2 | R-1, R-3 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/event/event_hub.cpp:26` |
| AC-1.3 | R-1, R-4 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.cpp:826` |
| AC-1.4 | R-1, R-5 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.h:1966` |
| AC-2.1 | R-6, R-7 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/event/event_hub.cpp:808` |
| AC-2.2 | R-6, R-8, R-9 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.h:1968`、`frameworks/core/components_ng/event/event_hub.cpp:844` |
| AC-2.3 | R-6, R-10 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.h:1968` |
| AC-3.1 | R-11, R-12 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/event/event_hub.cpp:30`、`frameworks/core/components_ng/event/event_hub.cpp:39`、`frameworks/core/components_ng/event/event_hub.cpp:48`、`frameworks/core/components_ng/event/event_hub.cpp:57`、`frameworks/core/components_ng/event/event_hub.cpp:66`、`frameworks/core/components_ng/event/event_hub.cpp:75` |
| AC-3.2 | R-11, R-13 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/event/event_hub.cpp:290`、`frameworks/core/components_ng/event/event_hub.cpp:317` |
| AC-3.3 | R-11, R-14 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/event/event_hub.cpp:676` |
| AC-4.1 | R-15, R-16 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/event/event_hub.cpp:290`、`frameworks/core/components_ng/event/event_hub.h:358` |
| AC-4.2 | R-15, R-17 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/event/event_hub.cpp:317` |
| AC-4.3 | R-15, R-18 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/event/event_hub.cpp:290` |
| AC-5.1 | R-19, R-20 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/event/input_event_hub.h:352-376` |
| AC-5.2 | R-19, R-21, R-22 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/event/input_event_hub.cpp:47`、`frameworks/core/components_ng/event/input_event_hub.cpp:175` |
| AC-5.3 | R-19, R-23 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/event/input_event_hub.cpp:175` |
| AC-5.4 | R-19, R-24 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/event/event_hub.cpp:808` |
| AC-6.1 | R-25, R-26 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/event/focus_event_handler.h:27` |
| AC-6.2 | R-25, R-27 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/event/focus_event_handler.h:27` |
| AC-6.3 | R-25, R-28 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/event/event_hub.cpp:676` |
| AC-6.4 | R-25, R-29 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/event/event_hub.cpp:676`、`frameworks/core/components_ng/event/event_hub.cpp:30` |

## 规则定义

> **统一规则表，取消 FR/BR/EX/RC 四分类。** 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | 声明 EventHub 本体存储 | eventHub_ 为 RefPtr<EventHub>，FrameNode 构造期 null | 见 `frameworks/core/components_ng/base/frame_node.h:1966` | AC-1.1, AC-1.2, AC-1.3, AC-1.4 |
| R-2 | 行为 | 检查 eventHub_ 初始状态 | FrameNode 构造期 null | 见 `frameworks/core/components_ng/base/frame_node.h:1966` | AC-1.1 |
| R-3 | 行为 | 检查 EventHub 构造函数 | `= default`，零成员初始化 | 见 `frameworks/core/components_ng/event/event_hub.cpp:26` | AC-1.2 |
| R-4 | 行为 | 首次事件注册触发 CreateEventHubInner | 调用 pattern_->CreateEventHub() | 见 `frameworks/core/components_ng/base/frame_node.cpp:826` | AC-1.3 |
| R-5 | 行为 | 只读调用 GetEventHub<T>() | eventHub_ 为空返回 nullptr，不触发创建 | 见 `frameworks/core/components_ng/base/frame_node.h:1966` | AC-1.4 |
| R-6 | 行为 | 三大子 Hub 延迟创建 | Gesture/Input 由 EventHub 延迟，Focus 由 FrameNode 直接延迟 | 见 `frameworks/core/components_ng/event/event_hub.cpp:808` | AC-2.1, AC-2.2, AC-2.3 |
| R-7 | 行为 | 调用 GetOrCreateGestureEventHub | 若为空则 CreateGestureEventHub 创建 | 见 `frameworks/core/components_ng/event/event_hub.cpp:808` | AC-2.1 |
| R-8 | 边界 | FocusHub 归属 | focusHub_ 是 FrameNode 直接成员，非 EventHub 成员 | 见 `frameworks/core/components_ng/base/frame_node.h:1968` | AC-2.2 |
| R-9 | 行为 | EventHub.GetOrCreateFocusHub | 仅转发到 FrameNode::GetOrCreateFocusHub | 见 `frameworks/core/components_ng/event/event_hub.cpp:844` | AC-2.2 |
| R-10 | 边界 | FocusHub 独立创建 | EventHub 未创建时 FocusHub 可独立创建 | 见 `frameworks/core/components_ng/base/frame_node.h:1968` | AC-2.3 |
| R-11 | 行为 | 8 类回调集延迟分配 | Appear/Area/Size/AttachDetach/EnabledNdk/KeyboardShortcut/DragDrop/VisibleArea 各自 GetOrCreate | 见 `frameworks/core/components_ng/event/event_hub.cpp:30-75` | AC-3.1, AC-3.2, AC-3.3 |
| R-12 | 行为 | 6 个基础回调集 GetOrCreate 模式 | `if (xxxSet_) return; xxxSet_ = MakeRefPtr<T>()` | 见 `frameworks/core/components_ng/event/event_hub.cpp:30` | AC-3.1 |
| R-13 | 行为 | DragDrop/VisibleArea GetOrCreate | 同样延迟模式 | 见 `frameworks/core/components_ng/event/event_hub.cpp:290`、`frameworks/core/components_ng/event/event_hub.cpp:317` | AC-3.2 |
| R-14 | 行为 | Fire* 派发方法 | null 守卫静默跳过，不触发分配 | 见 `frameworks/core/components_ng/event/event_hub.cpp:676` | AC-3.3 |
| R-15 | 行为 | 三级嵌套延迟 | 外层集延迟后内层再延迟 | 见 `frameworks/core/components_ng/event/event_hub.cpp:290` | AC-4.1, AC-4.2, AC-4.3 |
| R-16 | 行为 | DragDrop 三级嵌套 | dragDropCallbackSet_ + inner/customer 各自延迟 | 见 `frameworks/core/components_ng/event/event_hub.cpp:290` | AC-4.1 |
| R-17 | 行为 | VisibleArea 三级嵌套 | visibleAreaChangeCallbackSet_ + user/inner/throttled 各自延迟 | 见 `frameworks/core/components_ng/event/event_hub.cpp:317` | AC-4.2 |
| R-18 | 边界 | 仅注册 onDragStart | 仅分配 customer 侧，inner 不分配 | 见 `frameworks/core/components_ng/event/event_hub.cpp:290` | AC-4.3 |
| R-19 | 行为 | InputEventHub 两段式延迟 | 注册暂存，命中测试物化 | 见 `frameworks/core/components_ng/event/input_event_hub.cpp:47` | AC-5.1, AC-5.2, AC-5.3, AC-5.4 |
| R-20 | 行为 | Set* 注册回调 | 暂存到 userFunc_/inputEvents_，actuator 不立即创建 | 见 `frameworks/core/components_ng/event/input_event_hub.h:352-376` | AC-5.1 |
| R-21 | 行为 | 命中测试 ProcessMouseTestHit | 调用 CreateMouseEventActuator | 见 `frameworks/core/components_ng/event/input_event_hub.cpp:47` | AC-5.2 |
| R-22 | 边界 | CreateMouseEventActuator 守卫 | CHECK_NULL_VOID 无暂存源则不创建 | 见 `frameworks/core/components_ng/event/input_event_hub.cpp:175` | AC-5.2 |
| R-23 | 行为 | actuator 物化 | 创建 actuator 并搬运暂存回调，清空暂存 | 见 `frameworks/core/components_ng/event/input_event_hub.cpp:175` | AC-5.3 |
| R-24 | 边界 | Gesture Hub 与 Input Hub 延迟粒度差异 | Gesture Hub Set* 时立即创建，Input Hub 两段式 | 见 `frameworks/core/components_ng/event/event_hub.cpp:808` | AC-5.4 |
| R-25 | 行为 | FocusCallbackEvents 聚合延迟 + Fire* 不触发分配 | 宏驱动延迟，派发不分配 | 见 `frameworks/core/components_ng/event/focus_event_handler.h:27` | AC-6.1, AC-6.2, AC-6.3, AC-6.4 |
| R-26 | 行为 | ACE_DEFINE_FOCUS_EVENT 宏 | Set 时若 focusCallbackEvents_ 为空则 MakeRefPtr 分配 | 见 `frameworks/core/components_ng/event/focus_event_handler.h:27` | AC-6.1 |
| R-27 | 边界 | FocusCallbackEvents 聚合粒度 | 13 回调共享一对象，全有或全无 | 见 `frameworks/core/components_ng/event/focus_event_handler.h:27` | AC-6.2 |
| R-28 | 行为 | Fire* 不触发分配 | null 守卫静默跳过 | 见 `frameworks/core/components_ng/event/event_hub.cpp:676` | AC-6.3 |
| R-29 | 边界 | 分配触发时机限定 | 只有 Set*/GetOrCreate*/命中测试触发，Fire* 不触发 | 见 `frameworks/core/components_ng/event/event_hub.cpp:676` | AC-6.4 |

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|-----------|----------|----------|
| VM-1 | AC-1.1 | 源码审查 | eventHub_ 为 RefPtr 构造期 null |
| VM-2 | AC-1.2 | 源码审查 | EventHub = default 零初始化 |
| VM-3 | AC-1.3 | 源码审查 | CreateEventHubInner 触发创建 |
| VM-4 | AC-1.4 | 源码审查 | GetEventHub 只读不触发 |
| VM-5 | AC-2.1 | 源码审查 | GetOrCreateGestureEventHub 延迟 |
| VM-6 | AC-2.2 | 源码审查 | FocusHub 归属 FrameNode |
| VM-7 | AC-2.3 | 源码审查 | FocusHub 独立创建 |
| VM-8 | AC-3.1 | 源码审查 | 6 基础回调集 GetOrCreate |
| VM-9 | AC-3.2 | 源码审查 | DragDrop/VisibleArea GetOrCreate |
| VM-10 | AC-3.3 | 源码审查 | Fire* null 守卫静默跳过 |
| VM-11 | AC-4.1 | 源码审查 | DragDrop 三级嵌套 |
| VM-12 | AC-4.2 | 源码审查 | VisibleArea 三级嵌套 |
| VM-13 | AC-4.3 | 源码审查 | 仅 onDragStart 不分配 inner |
| VM-14 | AC-5.1 | 源码审查 | Set* 暂存不立即创建 |
| VM-15 | AC-5.2 | 源码审查 | 命中测试 CreateActuator + 守卫 |
| VM-16 | AC-5.3 | 源码审查 | actuator 物化搬运暂存 |
| VM-17 | AC-5.4 | 源码审查 | Gesture vs Input 延迟粒度差异 |
| VM-18 | AC-6.1 | 源码审查 | ACE_DEFINE_FOCUS_EVENT 宏延迟 |
| VM-19 | AC-6.2 | 源码审查 | FocusCallbackEvents 聚合粒度 |
| VM-20 | AC-6.3 | 源码审查 | Fire* 不触发分配 |
| VM-21 | AC-6.4 | 源码审查 | 分配时机限定 |

## API 变更分析

### 新增 API

N/A，API 行为无变化。本特性为框架内部内存优化机制，不涉及对外 API 新增或变更。

### 变更/废弃 API

N/A，无 API 变更或废弃。

## 接口规格

### 接口定义

本特性为框架内部机制，无新增对外接口。以下为内部契约规格。

**[EventHub 本体延迟创建 CreateEventHubInner]**

| 属性 | 值 |
|------|-----|
| 函数签名 | `void FrameNode::CreateEventHubInner()` |
| 返回值 | void |
| 开放范围 | InnerApi |
| 错误码 | N/A |
| 关联 AC | AC-1.3 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| 无 | — | — | — | 守卫：eventHub_ 已存在或 pattern_ 为空时跳过 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | eventHub_ 为空且 pattern_ 非空 | `eventHub_ = pattern_->CreateEventHub()` | AC-1.3 |
| 2 | eventHub_ 已存在 | 直接返回 | AC-1.3 |
| 3 | pattern_ 为空 | 直接返回不创建 | AC-1.3 |

**[InputEventHub 两段式 CreateMouseEventActuator]**

| 属性 | 值 |
|------|-----|
| 函数签名 | `void InputEventHub::CreateMouseEventActuator()` |
| 返回值 | void |
| 开放范围 | InnerApi |
| 错误码 | N/A |
| 关联 AC | AC-5.2, AC-5.3 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | userMouseFunc_ 与 mouseInputEvents_ 全空 | CHECK_NULL_VOID 守卫直接 return | AC-5.2 |
| 2 | 有暂存源且 mouseEventActuator_ 为空 | MakeRefPtr<InputEventActuator> 创建 | AC-5.3 |
| 3 | actuator 已存在 | 搬运暂存回调，清空暂存列表 | AC-5.3 |

## 兼容性声明

- **已有 API 行为变更:** 否，本特性为内部内存优化，不改变任何对外 API 的行为契约。
- **配置文件格式变更:** 否
- **数据存储格式变更:** 否，槽位延迟分配对事件注册/派发语义透明。
- **最低支持版本:** N/A（已有实现补录）
- **API 版本号策略:** N/A（不涉及 @since 标注）

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|--------|
| EventHub 构造零成本 | EventHub() = default，所有槽位默认 nullptr | AC-1.2 |
| FocusHub 归属 FrameNode | FocusHub 不挂 EventHub，可独立于 EventHub 创建 | AC-2.2, AC-2.3 |
| InputEventHub 两段式 | 注册暂存与命中测试物化分离，注册后未经历命中测试则 actuator 不存在 | AC-5.1, AC-5.2 |
| Fire* 不触发分配 | 派发路径 null 守卫静默跳过，只有 Set*/GetOrCreate*/命中测试触发分配 | AC-6.3, AC-6.4 |
| FocusCallbackEvents 聚合粒度 | 13 焦点回调共享一对象，全有或全无，与 Gesture/Input 逐 actuator 延迟不同 | AC-6.2 |

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|----------|----------|------|
| 内存 | 无任何事件注册的节点，EventHub 不创建；EventHub 创建后无回调注册，所有槽位为 nullptr | 源码审查 + 内存分析工具 | `frameworks/core/components_ng/event/event_hub.cpp:26` |
| 性能 | 命中测试阶段 CreateActuator 为单次创建，后续直接返回 | 源码审查 | `frameworks/core/components_ng/event/input_event_hub.cpp:175` |
| 可测试性 | EventHubDeferredAllocationTest 验证构造后槽位全 nullptr，注册后仅对应槽位非空 | 现有单测 | `test/unittest/core/event/event_hub_test_ng.cpp:112-138` |
| 自动化维测 | HasTreeCallbacks/HasTreeInteraction 反向查询避免无事件节点空转 | 源码审查 | `frameworks/core/components_ng/event/event_hub.cpp:1538-1559` |

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 无差异 | 延迟分配机制与设备类型无关 | 源码审查 | `frameworks/core/components_ng/event/event_hub.cpp:26` |
| 平板 | 无差异 | 同上 | 源码审查 | `frameworks/core/components_ng/event/event_hub.cpp:26` |
| 折叠屏 | 无差异 | 同上 | 源码审查 | `frameworks/core/components_ng/event/event_hub.cpp:26` |

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 是 | accessibilityHoverEventActuator_ 两段式延迟，系统无障碍开启时经命中测试物化 | AC-5.2 |
| 大字体 | 否 | 延迟分配机制与大字体无关 | 无 |
| 深色模式 | 否 | 事件槽位与深色模式无关 | 无 |
| 多窗口/分屏 | 否 | 槽位按节点延迟，多窗口不影响 | 无 |
| 多用户 | 否 | 同上 | 无 |
| 版本升级 | 否 | 已有实现补录，不引入版本分支 | 无 |
| 生态兼容 | 否 | 内部机制，对生态透明 | 无 |

## 行为场景（可选，Gherkin）

```gherkin
Feature: EventHub 槽位延迟分配
  作为 ArkUI 框架开发者
  我想要 EventHub 事件槽位三级延迟分配
  以便 降低无事件节点的内存占用

  Scenario: 无事件节点不创建 EventHub
    Given 一个新建的 FrameNode
    When 未注册任何事件回调
    Then eventHub_ 为 null RefPtr
    And 不存在任何回调集对象

  Scenario: 注册 onAppear 仅分配 AppearCallbackSet
    Given 一个 FrameNode 且 eventHub_ 已创建
    When 调用 SetOnAppear(callback)
    Then GetOrCreateAppearCallbackSet() 分配 AppearCallbackSet
    And areaCallbackSet_ 仍为 null
    And sizeCallbackSet_ 仍为 null

  Scenario: InputEventHub 两段式物化
    Given 一个 InputEventHub 且 mouseEventActuator_ 为空
    When 调用 SetMouseEvent(callback)
    Then userMouseFunc_ 暂存回调
    And mouseEventActuator_ 仍为空
    When 命中测试调用 ProcessMouseTestHit
    Then CreateMouseEventActuator() 创建 actuator
    And 暂存回调搬入 actuator
    And userMouseFunc_ 被清空

  Scenario: Fire* 不触发分配
    Given 一个 EventHub 且 appearCallbackSet_ 为 null
    When 调用 FireOnAppear()
    Then null 守卫静默返回
    And appearCallbackSet_ 仍为 null
```

## Spec 自审清单

- [x] 无"待定""TBD""TODO"等占位符
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（做什么/不做什么清晰）
- [x] 无语义模糊表述（"快速""稳定""尽可能"等）
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查（可复现/可观测/边界值/关联AC/无冲突）

## context-references

```yaml
context-queries:
  - repo: "openharmony/arkui_ace_engine"
    query: "InputEventHub 两段式延迟的暂存载体与 CreateXxxActuator 物化时机"
  - repo: "openharmony/arkui_ace_engine"
    query: "ACE_DEFINE_FOCUS_EVENT 宏的 13 个实例化与 FocusCallbackEvents 聚合结构"
  - repo: "openharmony/arkui_ace_engine"
    query: "EventHubDeferredAllocationTest 的断言覆盖与延迟分配验证"
```

**关键文档：** `frameworks/core/components_ng/event/event_hub.h`、`frameworks/core/components_ng/event/event_hub.cpp`、`frameworks/core/components_ng/event/input_event_hub.cpp`、`frameworks/core/components_ng/event/focus_event_handler.h`
