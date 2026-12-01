# 特性规格

## 概述

| 字段 | 内容 |
|------|------|
| 特性名称 | FrameNode 低频成员懒分配内存优化 |
| 特性编号 | Func-01-02-02-Feat-02 |
| 所属 Epic | 内存优化 |
| 优先级 | P1 |
| 目标版本 | N/A（已有实现补录） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 复杂 |

本特性补录 ace_engine FrameNode 低频成员的懒分配实现。FrameNode 是 components_ng 的核心节点结构，承载大量成员。低频使用的成员（自定义属性映射、destroy 回调、几何快照、NDK 回调、各 Hub 槽位等）通过 Side-data struct 提取（FrameNodeExtension）、`std::unique_ptr<std::function>` 包裹、几何快照 `std::unique_ptr` 懒分配、`RefPtr` 槽位 `GetOrCreate` 模式、`std::optional` 值成员共五类载体降低常驻内存。本文档只描述当前实现，不提出行为修改。

## 本次变更范围（Delta）

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | `01-architecture/02-architecture-optimization/02-memory-compact/Feat-02-framenode-lazy-member-spec.md` | 新增 FrameNode 低频成员懒分配规格。 |
| MODIFIED | `index.md` | 由生成器写入 Feat-02 注册项。 |
| REMOVED | 无 | 不删除任何现有规格或源码。 |

## 输入文档

- 规格索引：`index.md`
- 设计文档：`01-architecture/02-architecture-optimization/02-memory-compact/design.md`
- 主要源码定位：
  - `frameworks/core/components_ng/base/frame_node.h`（FrameNode 成员声明与 GetExtensionData 内联懒分配）
  - `frameworks/core/components_ng/base/frame_node.cpp`（构造/析构/GetOrCreate 实现/回收）
  - `frameworks/core/components_ng/base/frame_node_extension.h`（Side-data 结构 FrameNodeExtension）
  - `frameworks/core/components_ng/base/geometry_node.h`（GeometryNode 懒成员）
  - `frameworks/core/components_ng/base/frame_node_multi_thread.cpp`（多线程入口）

## 用户故事

### US-1: Side-data struct 提取

**作为** ArkUI 框架开发者
**我想要** 将 FrameNode 低频成员（customPropertyMap/destroyCallbacks/onSizeChangeDumpInfos/nodeName 及三个自定义属性回调函数）聚合到 FrameNodeExtension side-data 结构并 `std::unique_ptr` 懒分配
**以便** 未使用自定义属性/节点名/destroy 回调的节点不承担这些容器的常驻内存

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-1.1 | WHEN 检查 FrameNode 成员声明 THEN `extensionData_` 为 `std::unique_ptr<FrameNodeExtension>`，初始 nullptr，证据为 `frameworks/core/components_ng/base/frame_node.h:1978` | 正常 |
| AC-1.2 | WHEN 首次写访问调用 `GetExtensionData()` THEN 触发 `std::make_unique<FrameNodeExtension>()` 分配 side-data 结构，证据为 `frameworks/core/components_ng/base/frame_node.h:1270` | 正常 |
| AC-1.3 | WHEN 只读访问调用 `GetMutableExtensionData()` 或 `GetConstExtensionData()` THEN 返回裸指针不触发分配，证据为 `frameworks/core/components_ng/base/frame_node.h:1270` | 正常 |
| AC-1.4 | WHEN 检查 FrameNodeExtension 结构 THEN 聚合 customPropertyMap/destroyCallbacks/onSizeChangeDumpInfos/removeCustomProperties/getCustomProperty/getCustomPropertyMapFunc/nodeName 七个低频成员，证据为 `frameworks/core/components_ng/base/frame_node_extension.h:37` | 正常 |

### US-2: std::function 包 unique_ptr 懒分配

**作为** ArkUI 框架开发者
**我想要** 将 NDK 回调（ColorModeUpdate/FontUpdate/MeasureCallback）从裸 `std::function` 改为 `std::unique_ptr<std::function>`
**以便** 未注册回调的节点不承担空 std::function 的常驻体积（约 32-48 字节），仅持 8 字节指针

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-2.1 | WHEN 检查 ndkColorModeUpdateCallback_ 成员 THEN 类型为 `std::unique_ptr<std::function<void(int32_t)>>`，证据为 `frameworks/core/components_ng/base/frame_node.h:1958` | 正常 |
| AC-2.2 | WHEN 首次调用 `SetNDKColorModeUpdateCallback(callback)` THEN 若指针为空则 `std::make_unique<std::function>(...)` 再赋值，证据为 `frameworks/core/components_ng/base/frame_node.cpp:2497` | 正常 |
| AC-2.3 | WHEN 检查载体选型 THEN 选择 `unique_ptr<std::function>` 而非 `optional<std::function>`，避免 optional 二次构造开销，赋值语义为"先 make_unique 再 move"，证据为 `frameworks/core/components_ng/base/frame_node.h:1958` | 边界 |

### US-3: 几何快照懒分配与回收

**作为** ArkUI 框架开发者
**我想要** onAreaChange/onSizeChange 相关的几何快照（lastFrameRect_/lastParentOffsetToWindow_/lastHostParentOffsetToWindow_/lastFrameNodeRect_）以 `std::unique_ptr`/`std::shared_ptr` 懒分配，并在回调清除时主动 reset
**以便** 未注册 onAreaChange/onSizeChange 的节点不分配快照，回调清除后立即回收

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-3.1 | WHEN 检查 lastFrameRect_/lastParentOffsetToWindow_ 成员 THEN 类型为 `std::unique_ptr<RectF>`/`std::unique_ptr<OffsetF>`，初始 nullptr，证据为 `frameworks/core/components_ng/base/frame_node.h:1974-1977` | 正常 |
| AC-3.2 | WHEN 注册 onAreaChange 回调 THEN `InitLastArea()` 触发 lastFrameRect_/lastParentOffsetToWindow_/lastHostParentOffsetToWindow_ 分配，证据为 `frameworks/core/components_ng/base/frame_node.cpp:826`（CreateEventHubInner 由 SetOnAreaChangeCallback 触发） | 正常 |
| AC-3.3 | WHEN 调用 `ResetLastFrameNodeRect()` THEN `lastFrameNodeRect_.reset()` 释放快照，证据为 `frameworks/core/components_ng/base/frame_node.cpp:776`（OnDelete 路径） | 恢复 |
| AC-3.4 | WHEN 检查 lastHostParentOffsetToWindow_ 载体 THEN 使用 `std::shared_ptr` 而非 unique_ptr，因外部持有共享所有权，证据为 `frameworks/core/components_ng/base/frame_node.h:1976` | 边界 |

### US-4: RefPtr 槽位懒分配

**作为** ArkUI 框架开发者
**我想要** EventHub/FocusHub/AccessibilityProperty/ExtensionHandler/DragDropRelatedConfigurations/SmartGestureProperty 等槽位以 `RefPtr` 懒分配，构造期保持 null
**以便** 无事件/无障碍/无拖拽/无 DrawModifier 的节点不分配这些对象

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-4.1 | WHEN 检查 eventHub_ 成员 THEN 为 `RefPtr<EventHub>`，构造期 null，由 `CreateEventHubInner()` 延迟创建，证据为 `frameworks/core/components_ng/base/frame_node.h:1966`、`frameworks/core/components_ng/base/frame_node.cpp:826` | 正常 |
| AC-4.2 | WHEN 调用 `GetOrCreateGestureEventHub()` THEN 若 eventHub_ 为空先创建 EventHub，再创建 GestureEventHub，证据为 `frameworks/core/components_ng/base/frame_node.cpp:5242` | 正常 |
| AC-4.3 | WHEN 检查 accessibilityProperty_ 懒分配门控 THEN 用独立布尔 `isAccessibilityPropertyInitialized_` 守卫而非 RefPtr 空检查，detach 时门控条件为"曾初始化过或系统无障碍开启"，证据为 `frameworks/core/components_ng/base/frame_node.h:1950`、`frameworks/core/components_ng/base/frame_node.cpp:1075` | 边界 |
| AC-4.4 | WHEN 调用 `GetOrCreateDragDropRelatedConfigurations()` THEN 若为空则 `MakeRefPtr<DragDropRelatedConfigurations>()` 分配，证据为 `frameworks/core/components_ng/base/frame_node.cpp:5272` | 正常 |

### US-5: 双访问器范式

**作为** ArkUI 框架开发者
**我想要** 为懒分配成员同时提供 GetOrCreate（写，触发分配）与 Get/IfExist（只读，不触发分配）两类访问器
**以便** Inspector/dump 等只读查询路径不误触发分配

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-5.1 | WHEN 调用 `GetDragPreviewOptionIfExist() const` THEN 返回裸指针或 nullptr，不触发 dragDropRelatedConfigurations_ 分配，证据为 `frameworks/core/components_ng/base/frame_node.cpp:2245` | 正常 |
| AC-5.2 | WHEN 检查 RenderContext 的 BdImage 访问器 THEN `GetOrCreateBdImage()`（写，触发分配）与 `GetBdImage() const`（只读，不触发）成对存在，证据为 `frameworks/core/components_ng/render/render_context.cpp:396`、`frameworks/core/components_ng/render/render_context.cpp:404` | 正常 |
| AC-5.3 | WHEN 只读查询路径（Inspector/dump/clone）访问懒成员 THEN 必须调用 Get/IfExist 系列，不得调用 GetOrCreate，证据为 `frameworks/core/components_ng/base/frame_node.cpp:2245` | 正常 |

### US-6: 回收机制与边界

**作为** ArkUI 框架开发者
**我想要** 明确 OnDelete/析构/ResetLastFrameNodeRect 等回收路径，并记录 frameProxy_ 构造期分配例外、UI线程only契约等边界
**以便** 节点复用与销毁时正确释放低频成员，多线程访问不破坏懒分配

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-6.1 | WHEN 节点进复用池前调用 `OnDelete()` THEN `frameProxy_.reset()` 释放子节点索引快照、`nodeAnimatablePropertyMap_.clear()` 清空动画属性映射，证据为 `frameworks/core/components_ng/base/frame_node.cpp:776` | 恢复 |
| AC-6.2 | WHEN 检查 frameProxy_ 分配时机 THEN 它是唯一构造期立即分配的 unique_ptr（`make_unique<FrameProxy>(this)`），因 FrameProxy 持子节点索引快照，证据为 `frameworks/core/components_ng/base/frame_node.cpp:710` | 边界 |
| AC-6.3 | WHEN 多线程访问 FrameNode THEN `GetExtensionData()` 等懒分配不做锁保护仅 UI 线程安全，多线程操作须经 `frame_node_multi_thread.cpp` 的 `PostAfterAttachMainTreeTask` 投递回 UI 线程，证据为 `frameworks/core/components_ng/base/frame_node.h:1270` | 边界 |
| AC-6.4 | WHEN 检查 side-data struct 内部成员 THEN removeCustomProperties/getCustomProperty/getCustomPropertyMapFunc 仍是裸 std::function（未再包 unique_ptr），因 side-data 整体已懒分配，内层成员懒由 struct 生命周期承担，证据为 `frameworks/core/components_ng/base/frame_node_extension.h:37` | 边界 |

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|-------|----------|-----------|----------|------|
| AC-1.1 | R-1, R-2 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.h:1978` |
| AC-1.2 | R-1, R-3 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.h:1270` |
| AC-1.3 | R-1, R-4 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.h:1270` |
| AC-1.4 | R-1, R-5 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node_extension.h:37` |
| AC-2.1 | R-6, R-7 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.h:1958` |
| AC-2.2 | R-6, R-8 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.cpp:2497` |
| AC-2.3 | R-6, R-9 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.h:1958` |
| AC-3.1 | R-10, R-11 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.h:1974-1977` |
| AC-3.2 | R-10, R-12 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.cpp:826` |
| AC-3.3 | R-10, R-13 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.cpp:776` |
| AC-3.4 | R-10, R-14 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.h:1976` |
| AC-4.1 | R-15, R-16 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.h:1966`、`frameworks/core/components_ng/base/frame_node.cpp:826` |
| AC-4.2 | R-15, R-17 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.cpp:5242` |
| AC-4.3 | R-15, R-18, R-19 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.h:1950`、`frameworks/core/components_ng/base/frame_node.cpp:1075` |
| AC-4.4 | R-15, R-20 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.cpp:5272` |
| AC-5.1 | R-21, R-22 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.cpp:2245` |
| AC-5.2 | R-21, R-23 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/render_context.cpp:396`、`frameworks/core/components_ng/render/render_context.cpp:404` |
| AC-5.3 | R-21, R-24 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.cpp:2245` |
| AC-6.1 | R-25, R-26 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.cpp:776` |
| AC-6.2 | R-25, R-27 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.cpp:710` |
| AC-6.3 | R-25, R-28 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.h:1270` |
| AC-6.4 | R-25, R-29 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node_extension.h:37` |

## 规则定义

> **统一规则表，取消 FR/BR/EX/RC 四分类。** 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | 声明 FrameNodeExtension side-data | `extensionData_` 为 `std::unique_ptr<FrameNodeExtension>`，初始 nullptr | 见 `frameworks/core/components_ng/base/frame_node.h:1978` | AC-1.1, AC-1.2, AC-1.3, AC-1.4 |
| R-2 | 行为 | 检查 extensionData_ 初始状态 | 构造期为 nullptr，不分配 FrameNodeExtension | 见 `frameworks/core/components_ng/base/frame_node.h:1978` | AC-1.1 |
| R-3 | 行为 | 首次写访问 GetExtensionData() | 触发 `make_unique<FrameNodeExtension>()` | 见 `frameworks/core/components_ng/base/frame_node.h:1270` | AC-1.2 |
| R-4 | 行为 | 只读访问 GetMutableExtensionData/GetConstExtensionData | 返回裸指针不触发分配 | 见 `frameworks/core/components_ng/base/frame_node.h:1270` | AC-1.3 |
| R-5 | 行为 | 读取 FrameNodeExtension 结构 | 聚合 7 个低频成员（customPropertyMap/destroyCallbacks/onSizeChangeDumpInfos/3 回调/nodeName） | 见 `frameworks/core/components_ng/base/frame_node_extension.h:37` | AC-1.4 |
| R-6 | 行为 | 声明 NDK 回调成员 | ndkColorModeUpdateCallback_/ndkFontUpdateCallback_/measureCallback_ 为 `std::unique_ptr<std::function>` | 见 `frameworks/core/components_ng/base/frame_node.h:1958` | AC-2.1, AC-2.2, AC-2.3 |
| R-7 | 行为 | 检查 ndkColorModeUpdateCallback_ 类型 | `std::unique_ptr<std::function<void(int32_t)>>` | 见 `frameworks/core/components_ng/base/frame_node.h:1958` | AC-2.1 |
| R-8 | 行为 | 首次调用 SetNDKColorModeUpdateCallback | 若指针为空则 make_unique 再赋值 | 见 `frameworks/core/components_ng/base/frame_node.cpp:2497` | AC-2.2 |
| R-9 | 边界 | 载体选型 | 选 unique_ptr<std::function> 而非 optional<std::function>，避免二次构造 | 见 `frameworks/core/components_ng/base/frame_node.h:1958` | AC-2.3 |
| R-10 | 行为 | 声明几何快照成员 | lastFrameRect_/lastParentOffsetToWindow_ 为 unique_ptr，lastHostParentOffsetToWindow_ 为 shared_ptr | 见 `frameworks/core/components_ng/base/frame_node.h:1974-1977` | AC-3.1, AC-3.2, AC-3.3, AC-3.4 |
| R-11 | 行为 | 检查几何快照初始状态 | 构造期为 nullptr | 见 `frameworks/core/components_ng/base/frame_node.h:1974-1977` | AC-3.1 |
| R-12 | 行为 | 注册 onAreaChange 回调 | InitLastArea() 触发三个快照分配 | 见 `frameworks/core/components_ng/base/frame_node.cpp:826` | AC-3.2 |
| R-13 | 恢复 | 调用 ResetLastFrameNodeRect | lastFrameNodeRect_.reset() 释放 | 见 `frameworks/core/components_ng/base/frame_node.cpp:776` | AC-3.3 |
| R-14 | 边界 | lastHostParentOffsetToWindow_ 载体 | 用 shared_ptr 因外部共享所有权，与同组 unique_ptr 不同 | 见 `frameworks/core/components_ng/base/frame_node.h:1976` | AC-3.4 |
| R-15 | 行为 | 声明 RefPtr 槽位 | eventHub_/focusHub_/accessibilityProperty_/extensionHandler_/dragDropRelatedConfigurations_ 等构造期 null | 见 `frameworks/core/components_ng/base/frame_node.h:1966-1968` | AC-4.1, AC-4.2, AC-4.3, AC-4.4 |
| R-16 | 行为 | 检查 eventHub_ 懒分配 | 由 CreateEventHubInner() 延迟创建 | 见 `frameworks/core/components_ng/base/frame_node.cpp:826` | AC-4.1 |
| R-17 | 行为 | 调用 GetOrCreateGestureEventHub | 若 eventHub_ 为空先创建，再创建 GestureEventHub | 见 `frameworks/core/components_ng/base/frame_node.cpp:5242` | AC-4.2 |
| R-18 | 边界 | accessibilityProperty_ 门控 | 用 isAccessibilityPropertyInitialized_ 布尔守卫而非 RefPtr 空检查 | 见 `frameworks/core/components_ng/base/frame_node.h:1950` | AC-4.3 |
| R-19 | 边界 | accessibility detach 门控条件 | "曾初始化过或系统无障碍开启"才触发 OnAccessibilityDetachFromMainTree | 见 `frameworks/core/components_ng/base/frame_node.cpp:1075` | AC-4.3 |
| R-20 | 行为 | 调用 GetOrCreateDragDropRelatedConfigurations | 若为空则 MakeRefPtr 分配 | 见 `frameworks/core/components_ng/base/frame_node.cpp:5272` | AC-4.4 |
| R-21 | 行为 | 双访问器范式 | GetOrCreate 写触发分配，Get/IfExist 只读不触发 | 见 `frameworks/core/components_ng/base/frame_node.cpp:2245` | AC-5.1, AC-5.2, AC-5.3 |
| R-22 | 行为 | 调用 GetDragPreviewOptionIfExist const | 返回裸指针或 nullptr，不触发分配 | 见 `frameworks/core/components_ng/base/frame_node.cpp:2245` | AC-5.1 |
| R-23 | 行为 | RenderContext BdImage 双访问器 | GetOrCreateBdImage 触发分配，GetBdImage const 不触发 | 见 `frameworks/core/components_ng/render/render_context.cpp:396`、`frameworks/core/components_ng/render/render_context.cpp:404` | AC-5.2 |
| R-24 | 行为 | 只读查询路径约束 | Inspector/dump/clone 必须用 Get/IfExist，不得用 GetOrCreate | 见 `frameworks/core/components_ng/base/frame_node.cpp:2245` | AC-5.3 |
| R-25 | 行为 | 回收机制 | OnDelete/析构/ResetLastFrameNodeRect 等路径释放低频成员 | 见 `frameworks/core/components_ng/base/frame_node.cpp:776` | AC-6.1, AC-6.2, AC-6.3, AC-6.4 |
| R-26 | 恢复 | OnDelete 调用 | frameProxy_.reset() + nodeAnimatablePropertyMap_.clear() | 见 `frameworks/core/components_ng/base/frame_node.cpp:776` | AC-6.1 |
| R-27 | 边界 | frameProxy_ 分配时机 | 唯一构造期立即分配的 unique_ptr，因持子节点索引快照 | 见 `frameworks/core/components_ng/base/frame_node.cpp:710` | AC-6.2 |
| R-28 | 边界 | 多线程访问契约 | GetExtensionData 等懒分配不做锁保护仅 UI 线程安全 | 多线程须走 PostAfterAttachMainTreeTask，见 `frameworks/core/components_ng/base/frame_node.h:1270` | AC-6.3 |
| R-29 | 边界 | side-data 内部成员载体 | removeCustomProperties 等仍是裸 std::function，因 side-data 整体已懒 | 见 `frameworks/core/components_ng/base/frame_node_extension.h:37` | AC-6.4 |

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|-----------|----------|----------|
| VM-1 | AC-1.1 | 源码审查 | extensionData_ 为 unique_ptr 初始 nullptr |
| VM-2 | AC-1.2 | 源码审查 | GetExtensionData 触发 make_unique |
| VM-3 | AC-1.3 | 源码审查 | 只读访问器不触发分配 |
| VM-4 | AC-1.4 | 源码审查 | FrameNodeExtension 聚合 7 成员 |
| VM-5 | AC-2.1 | 源码审查 | ndkColorModeUpdateCallback_ 为 unique_ptr<function> |
| VM-6 | AC-2.2 | 源码审查 | SetNDKColorModeUpdateCallback 触发 make_unique |
| VM-7 | AC-2.3 | 源码审查 | 载体选型 unique_ptr 优于 optional |
| VM-8 | AC-3.1 | 源码审查 | 几何快照 unique_ptr 初始 nullptr |
| VM-9 | AC-3.2 | 源码审查 | 注册 onAreaChange 触发 InitLastArea |
| VM-10 | AC-3.3 | 源码审查 | ResetLastFrameNodeRect 释放 |
| VM-11 | AC-3.4 | 源码审查 | lastHostParentOffsetToWindow_ 用 shared_ptr |
| VM-12 | AC-4.1 | 源码审查 | eventHub_ 构造期 null |
| VM-13 | AC-4.2 | 源码审查 | GetOrCreateGestureEventHub 链式创建 |
| VM-14 | AC-4.3 | 源码审查 | accessibility 布尔守卫门控 |
| VM-15 | AC-4.4 | 源码审查 | GetOrCreateDragDropRelatedConfigurations |
| VM-16 | AC-5.1 | 源码审查 | GetDragPreviewOptionIfExist 不触发分配 |
| VM-17 | AC-5.2 | 源码审查 | BdImage 双访问器成对 |
| VM-18 | AC-5.3 | 源码审查 | 只读路径用 Get/IfExist 约束 |
| VM-19 | AC-6.1 | 源码审查 | OnDelete 释放 frameProxy_ 与动画属性 |
| VM-20 | AC-6.2 | 源码审查 | frameProxy_ 构造期分配例外 |
| VM-21 | AC-6.3 | 源码审查 | UI 线程 only 契约 |
| VM-22 | AC-6.4 | 源码审查 | side-data 内部裸 function |

## API 变更分析

### 新增 API

N/A，API 行为无变化。本特性为框架内部内存优化机制，不涉及对外 API 新增或变更。

### 变更/废弃 API

N/A，无 API 变更或废弃。

## 接口规格

### 接口定义

本特性为框架内部机制，无新增对外接口。以下为内部契约规格。

**[Side-data 懒分配 GetExtensionData]**

| 属性 | 值 |
|------|-----|
| 函数签名 | `FrameNodeExtension& FrameNode::GetExtensionData()` |
| 返回值 | `FrameNodeExtension&` — side-data 结构引用 |
| 开放范围 | InnerApi |
| 错误码 | N/A |
| 关联 AC | AC-1.2, AC-1.3, AC-6.3 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| 无 | — | — | — | 仅 UI 线程安全，无锁保护 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | extensionData_ 为空 | `make_unique<FrameNodeExtension>()` 分配 | AC-1.2 |
| 2 | extensionData_ 已存在 | 直接返回引用 | AC-1.2 |
| 3 | 多线程调用 | 不安全，须 PostAfterAttachMainTreeTask | AC-6.3 |

**[RefPtr 槽位懒分配 GetOrCreateGestureEventHub]**

| 属性 | 值 |
|------|-----|
| 函数签名 | `RefPtr<GestureEventHub> FrameNode::GetOrCreateGestureEventHub()` |
| 返回值 | `RefPtr<GestureEventHub>` |
| 开放范围 | InnerApi |
| 错误码 | N/A |
| 关联 AC | AC-4.1, AC-4.2 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | eventHub_ 为空 | 先 CreateEventHubInner 创建 EventHub | AC-4.1 |
| 2 | gestureEventHub_ 为空 | 创建 GestureEventHub | AC-4.2 |
| 3 | 已存在 | 直接返回 | AC-4.2 |

## 兼容性声明

- **已有 API 行为变更:** 否，本特性为内部内存优化，不改变任何对外 API 的行为契约。
- **配置文件格式变更:** 否
- **数据存储格式变更:** 否，成员存储载体变化对序列化/Inspector 透明。
- **最低支持版本:** N/A（已有实现补录）
- **API 版本号策略:** N/A（不涉及 @since 标注）

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|--------|
| 构造期最小分配 | FrameNode 构造仅分配 renderContext_/pattern_/frameProxy_/paintProperty_/layoutProperty_/geometryNode_，其余低频成员保持 null | AC-1.1, AC-2.1, AC-3.1, AC-4.1 |
| UI 线程 only 契约 | GetExtensionData 等懒分配不做锁保护，仅 UI 线程安全；多线程须经 PostAfterAttachMainTreeTask | AC-6.3 |
| 双访问器范式 | 只读查询路径必须用 Get/IfExist，不得用 GetOrCreate | AC-5.3 |
| Accessibility 布尔守卫 | accessibilityProperty_ 用 isAccessibilityPropertyInitialized_ 守卫，detach 门控含系统无障碍开关 | AC-4.3 |
| frameProxy_ 边界例外 | frameProxy_ 是唯一构造期分配的 unique_ptr，在 OnDelete 主动 reset | AC-6.2 |

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|----------|----------|------|
| 内存 | 未注册任何事件/回调/自定义属性的节点，extensionData_/eventHub_/focusHub_/各快照均为 null | 源码审查 + 内存分析工具 | `frameworks/core/components_ng/base/frame_node.h:1966-1978` |
| 性能 | 首次访问触发 make_unique 为单次堆分配，后续直接返回 | 源码审查 | `frameworks/core/components_ng/base/frame_node.h:1270` |
| 可测试性 | Get/IfExist 只读访问器可用于断言未分配状态 | 源码审查 | `frameworks/core/components_ng/base/frame_node.cpp:2245` |
| 自动化维测 | Inspector/dump 经 IfExist 访问器查询，不触发分配 | 源码审查 | `frameworks/core/components_ng/base/frame_node.cpp:2245` |
| 定界定位 | OnDelete/析构路径可追踪低频成员释放 | 源码审查 | `frameworks/core/components_ng/base/frame_node.cpp:776` |

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 无差异 | 懒分配机制与设备类型无关 | 源码审查 | `frameworks/core/components_ng/base/frame_node.h:1978` |
| 平板 | 无差异 | 同上 | 源码审查 | `frameworks/core/components_ng/base/frame_node.h:1978` |
| 折叠屏 | 无差异 | 同上 | 源码审查 | `frameworks/core/components_ng/base/frame_node.h:1978` |

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 是 | accessibilityProperty_ 懒分配受系统无障碍开关门控 | AC-4.3 |
| 大字体 | 否 | 懒分配机制与大字体无关 | 无 |
| 深色模式 | 是 | ndkColorModeUpdateCallback_ 懒分配，回调注册时才分配 | AC-2.2 |
| 多窗口/分屏 | 否 | 懒分配按节点，多窗口不影响 | 无 |
| 多用户 | 否 | 同上 | 无 |
| 版本升级 | 否 | 已有实现补录，不引入版本分支 | 无 |
| 生态兼容 | 否 | 内部机制，对生态透明 | 无 |

## 行为场景（可选，Gherkin）

```gherkin
Feature: FrameNode 低频成员懒分配
  作为 ArkUI 框架开发者
  我想要 FrameNode 低频成员按需分配
  以便 降低无事件/无回调节点的常驻内存

  Scenario: 新建节点的低频成员全部为 null
    Given 一个新创建的 FrameNode 实例
    When 构造完成
    Then extensionData_ 为 nullptr
    And eventHub_ 为 null RefPtr
    And focusHub_ 为 null RefPtr
    And accessibilityProperty_ 为 null RefPtr
    And lastFrameRect_ 为 nullptr

  Scenario: 首次注册 onAreaChange 触发 EventHub 与快照分配
    Given 一个 FrameNode 且 eventHub_ 为 null
    When 调用 SetOnAreaChangeCallback(callback)
    Then CreateEventHubInner() 创建 EventHub
    And InitLastArea() 分配 lastFrameRect_/lastParentOffsetToWindow_/lastHostParentOffsetToWindow_

  Scenario: OnDelete 释放 frameProxy_
    Given 一个 FrameNode 即将进复用池
    When 调用 OnDelete()
    Then frameProxy_.reset() 执行
    And nodeAnimatablePropertyMap_.clear() 执行

  Scenario: 只读查询不触发分配
    Given 一个 FrameNode 且 dragDropRelatedConfigurations_ 为 null
    When 调用 GetDragPreviewOptionIfExist() const
    Then 返回 nullptr
    And dragDropRelatedConfigurations_ 仍为 null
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
    query: "FrameNodeExtension side-data 提取的 commit 历史与低频成员迁移清单"
  - repo: "openharmony/arkui_ace_engine"
    query: "frame_node_multi_thread.cpp PostAfterAttachMainTreeTask 的多线程懒分配保护机制"
  - repo: "openharmony/arkui_ace_engine"
    query: "isAccessibilityPropertyInitialized_ 布尔守卫与系统无障碍开关的联动"
```

**关键文档：** `frameworks/core/components_ng/base/frame_node.h`、`frameworks/core/components_ng/base/frame_node.cpp`、`frameworks/core/components_ng/base/frame_node_extension.h`
