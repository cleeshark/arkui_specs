# 特性规格

## 概述

| 字段 | 内容 |
|------|------|
| 特性名称 | 视效属性内存优化（材质/渐变/光照） |
| 特性编号 | Func-01-02-02-Feat-01 |
| 所属 Epic | 内存优化 |
| 优先级 | P1 |
| 目标版本 | N/A（已有实现补录） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 复杂 |

本特性补录 ace_engine 视效属性（材质/渐变/光照/模糊/滤镜/阴影等）的内存优化实现。视效属性全部存储在 `RenderContext` 侧结构（不进 LayoutProperty/PaintProperty），通过属性组 `std::unique_ptr` 懒分配、独立属性 `std::optional` 内联、材质主信息 `std::shared_ptr` 懒分配、RosenRenderContext 的 RS Modifier `std::shared_ptr` 第二层懒分配共四层机制降低未使用视效特性的节点内存。本文档只描述当前实现，不提出行为修改。

## 本次变更范围（Delta）

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | `01-architecture/02-architecture-optimization/02-memory-compact/Feat-01-visual-effect-memory-opt-spec.md` | 新增视效属性内存优化规格。 |
| ADDED | `01-architecture/02-architecture-optimization/02-memory-compact/design.md` | 新增内存优化功能域基线设计。 |
| MODIFIED | `index.md` | 由生成器写入 Feat-01 注册项。 |
| REMOVED | 无 | 不删除任何现有规格或源码。 |

## 输入文档

- 规格索引：`index.md`
- 设计文档：`01-architecture/02-architecture-optimization/02-memory-compact/design.md`
- 主要源码定位：
  - `frameworks/core/components_ng/property/property.h`（属性组懒分配宏 `ACE_DEFINE_PROPERTY_GROUP`）
  - `frameworks/core/components_ng/render/render_property.h`（视效属性组结构体定义）
  - `frameworks/core/components_ng/render/render_context.h`（RenderContext 属性组声明与独立属性）
  - `frameworks/core/components_ng/render/render_context.cpp`（材质懒分配实现）
  - `frameworks/core/components_ng/render/adapter/rosen_render_context.h`（RosenRenderContext RS Modifier 第二层）
  - `frameworks/core/components/common/properties/ui_material.h`（UiMaterialInfo 结构）
  - `interfaces/inner_api/ace_kit/include/ui/properties/gradient_property.h`（Gradient 重组对象）

## 用户故事

### US-1: 视效属性组懒分配

**作为** ArkUI 框架开发者
**我想要** 视效属性组在 RenderContext 上按需分配，未设置视效特性的节点不占组结构体内存
**以便** 降低大量无渐变/光照/材质/模糊节点的基础内存占用

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-1.1 | WHEN 读取 RenderContext 属性组声明 THEN 渐变/点光源/材质前置/边缘光/联合效果/背景/前景/图形滤镜/阴影视觉/边框图片等组均通过 `ACE_DEFINE_PROPERTY_GROUP` 宏展开为 `std::unique_ptr<组结构体>` 成员，初始为 nullptr，证据为 `frameworks/core/components_ng/property/property.h:79`、`frameworks/core/components_ng/render/render_context.h:812` | 正常 |
| AC-1.2 | WHEN 首次对某组内属性调用 `Update##name(value)` THEN 经 `ACE_DEFINE_PROPERTY_FUNC_WITH_GROUP` 调用 `GetOrCreate##group()` 触发 `std::make_unique<组结构体>()` 分配，证据为 `frameworks/core/components_ng/property/property.h:79` | 正常 |
| AC-1.3 | WHEN 调用 `Reset##group()` THEN 执行 `prop##group##_.reset()` 释放组结构体内存，回退到未分配态，证据为 `frameworks/core/components_ng/property/property.h:99-102` | 恢复 |
| AC-1.4 | WHEN 检查视效属性存储归属 THEN 视效属性组全部声明在 RenderContext（`renderContext_` 是 FrameNode 的 `RefPtr` 成员），不进 LayoutProperty 或 PaintProperty，证据为 `frameworks/core/components_ng/base/frame_node.h:1963`、`frameworks/core/components_ng/render/render_context.h:812` | 正常 |

### US-2: 材质主信息 shared_ptr 懒分配

**作为** ArkUI 框架开发者
**我想要** 材质相关数据（material/immersiveConfig/transparencyCallbackId/materialColorModeChangeCallback）聚合到 `UiMaterialInfo` 并用 `std::shared_ptr` 懒分配
**以便** 未使用材质的节点零材质内存开销，且材质信息可被 MaterialProcessor 跨节点共享引用

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-2.1 | WHEN 检查 `uiMaterial_` 成员 THEN 其类型为 `std::shared_ptr<UiMaterialInfo>`，初始为空 shared_ptr，证据为 `frameworks/core/components_ng/render/render_context.h:1043`、`frameworks/core/components/common/properties/ui_material.h:137` | 正常 |
| AC-2.2 | WHEN 首次调用 `SetSystemMaterial`/`SetImmersiveMaterialConfig`/`SetTransparencyCallbackId`/`SetMaterialColorModeChangeCallback` 任一 THEN 若 `uiMaterial_` 为空则 `std::make_shared<UiMaterialInfo>(...)` 分配，证据为 `frameworks/core/components_ng/render/render_context.cpp:304`、`frameworks/core/components_ng/render/render_context.cpp:342`、`frameworks/core/components_ng/render/render_context.cpp:361`、`frameworks/core/components_ng/render/render_context.cpp:371` | 正常 |
| AC-2.3 | WHEN MaterialProcessor 注册材质节点 THEN `RegisterMaterialNode` 将 host 加入材质处理列表，`UnregisterMaterialNode` 在材质移除时移除，证据为 `frameworks/core/components_ng/render/render_context.cpp:299` | 正常 |

### US-3: 独立视效属性 optional 内联存储

**作为** ArkUI 框架开发者
**我想要** 高频或独立视效属性（SphericalEffect/PixelStretchEffect/LightUpEffect/Opacity/TransformMatrix 等）以 `std::optional` 直接内联在 RenderContext
**以便** 避免这些属性走组分配的额外指针间接，同时未设置时不构造值

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-3.1 | WHEN 读取独立属性声明 THEN SphericalEffect/PixelStretchEffect/SpatialEffect/LightUpEffect/DynamicDimDegree/Opacity/TransformMatrix/Transform3DMatrix 等通过 `ACE_DEFINE_PROPERTY_ITEM_FUNC_WITHOUT_GROUP` 展开为 `std::optional<type> prop<Name>_;` 直接内联，证据为 `frameworks/core/components_ng/property/property.h:285`、`frameworks/core/components_ng/render/render_context.h:566-570` | 正常 |
| AC-3.2 | WHEN 对已设置值的独立属性再次 Update 同值 THEN `NearEqual` 判断为相等时短路返回，不触发后续 OnXxxUpdate 回调，证据为 `frameworks/core/components_ng/property/property.h:288-297` | 边界 |

### US-4: RS Modifier 第二层懒分配

**作为** ArkUI 框架开发者
**我想要** RosenRenderContext 上的 RS 渲染对象（GraphicModifiers/BackgroundModifier/GradientStyleModifier 等）独立于属性值组按需 shared_ptr 分配
**以便** 属性值层（unique_ptr 组）与 RS 渲染对象层（shared_ptr Modifier）双层独立分配/释放，未渲染的节点不创建 RS 对象

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-4.1 | WHEN 检查 RosenRenderContext 的 RS 侧成员 THEN `graphics_` 为 `std::unique_ptr<GraphicModifiers>`（内含 8 个 shared_ptr Modifier），各功能 Modifier 为 `std::shared_ptr` 独立懒分配，证据为 `frameworks/core/components_ng/render/adapter/rosen_render_context.h:1033`、`frameworks/core/components_ng/render/adapter/rosen_render_context.h:994` | 正常 |
| AC-4.2 | WHEN 属性值组被 Reset 释放 THEN 第一层组结构体内存释放，但第二层 RS Modifier 不立即释放（需 `DetachModifiers` 显式清理），可能残留一帧 RS 渲染对象，证据为 `frameworks/core/components_ng/property/property.h:99-102`、`frameworks/core/components_ng/render/adapter/rosen_render_context.h:943` | 边界 |
| AC-4.3 | WHEN 首次访问图形滤镜属性 THEN `GetOrCreate##group()` 分配第一层 GraphicsProperty 组，随后 `OnGraphicsUpdate` 回调创建/复用 `graphics_->grayScale` 等第二层 Modifier，证据为 `frameworks/core/components_ng/render/render_context.h:676`、`frameworks/core/components_ng/render/adapter/rosen_render_context.h:1033` | 正常 |

### US-5: 材质双存储协同

**作为** ArkUI 框架开发者
**我想要** 材质相关数据分散在 MaterialPreParams 组（原属性快照）与 uiMaterial_ shared_ptr（材质本体）两处独立存储，且 suppress 时用 savedMaterialForSuppress_ 持有快照
**以便** 材质生效前保存原属性供 restore，suppress/restore 时两处协同恢复

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-5.1 | WHEN 材质生效前 THEN PreBorderWidth/PreBorderColor/PreBackShadow/PreBackgroundColor 存入 `propMaterialPreParams_` 组（unique_ptr 懒分配），证据为 `frameworks/core/components_ng/render/render_context.h:731`、`frameworks/core/components_ng/render/render_property.h:202` | 正常 |
| AC-5.2 | WHEN 材质 suppress 触发 THEN `savedMaterialForSuppress_`（RefPtr<UiMaterial>）保存材质本体，`materialSuppressed_` 标志置 true，证据为 `frameworks/core/components_ng/render/render_context.h:1052`、`frameworks/core/components_ng/render/render_context.h:1053` | 正常 |
| AC-5.3 | WHEN 材质 restore THEN 须同时恢复 `uiMaterial_`（材质本体）与 `propMaterialPreParams_`（原属性快照）两处，仅恢复一处会导致属性泄漏或材质残留，证据为 `frameworks/core/components_ng/render/render_context.h:731`、`frameworks/core/components_ng/render/render_context.h:1043` | 恢复 |
| AC-5.4 | WHEN 材质色写入 THEN `UpdateMaterialBackgroundColor` 复用 `propBackgroundColor_` 主存储而非独立材质槽（注释明确"share the same property storage"），证据为 `frameworks/core/components_ng/render/render_context.h:737-769` | 正常 |

### US-6: 双访问器范式与优化边界

**作为** ArkUI 框架开发者
**我想要** 明确 GetOrCreate（写，触发分配）与 Get（只读，不触发分配）双访问器范式，并记录状态标志未位域压缩、Gradient 重组对象 clear 与 reset 区别等优化边界
**以便** 只读查询路径不误触发分配，且规格诚实限定优化范围

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-6.1 | WHEN 调用 `GetOrCreateBdImage()` THEN 若 `propBdImage_` 为空则 `std::make_unique<BorderImageProperty>()` 分配并返回引用，证据为 `frameworks/core/components_ng/render/render_context.cpp:396` | 正常 |
| AC-6.2 | WHEN 调用 `BdImage 只读访问器（const）` THEN 返回 const 引用不触发分配，未设置时返回 nullptr，证据为 `frameworks/core/components_ng/render/render_context.cpp:404` | 正常 |
| AC-6.3 | WHEN 检查材质状态标志 THEN `materialSuppressed_`/`materialLimiterUpdating_`/`materialScopeExempt_` 均为普通 `bool` 成员，未用位域（`:1`）或联合体压缩，本特性优化范围不含标志位压缩，证据为 `frameworks/core/components_ng/render/render_context.h:1053-1055` | 边界 |
| AC-6.4 | WHEN 对已设置渐变的组调用 `colors_.clear()`（清空 stop）THEN 仅清空 vector 内容，组结构体 `propGradient_` 仍常驻；WHEN 调用 `ResetGradient()` THEN `propGradient_.reset()` 释放组结构体内存（含 vector），证据为 `frameworks/core/components_ng/property/property.h:99-102`、`interfaces/inner_api/ace_kit/include/ui/properties/gradient_property.h:521` | 边界 |

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|-------|----------|-----------|----------|------|
| AC-1.1 | R-1, R-2 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/property/property.h:79`、`frameworks/core/components_ng/render/render_context.h:812` |
| AC-1.2 | R-1, R-3 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/property/property.h:79` |
| AC-1.3 | R-1, R-4 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/property/property.h:99-102` |
| AC-1.4 | R-2, R-5 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/base/frame_node.h:1963`、`frameworks/core/components_ng/render/render_context.h:812` |
| AC-2.1 | R-6, R-7 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/render_context.h:1043`、`frameworks/core/components/common/properties/ui_material.h:137` |
| AC-2.2 | R-6, R-8 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/render_context.cpp:304`、`frameworks/core/components_ng/render/render_context.cpp:342`、`frameworks/core/components_ng/render/render_context.cpp:361`、`frameworks/core/components_ng/render/render_context.cpp:371` |
| AC-2.3 | R-6, R-9 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/render_context.cpp:299` |
| AC-3.1 | R-10, R-11 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/property/property.h:285`、`frameworks/core/components_ng/render/render_context.h:566-570` |
| AC-3.2 | R-10, R-12 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/property/property.h:288-297` |
| AC-4.1 | R-13, R-14 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/adapter/rosen_render_context.h:1033`、`frameworks/core/components_ng/render/adapter/rosen_render_context.h:994` |
| AC-4.2 | R-13, R-15, R-16 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/property/property.h:99-102`、`frameworks/core/components_ng/render/adapter/rosen_render_context.h:943` |
| AC-4.3 | R-13, R-17 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/render_context.h:676`、`frameworks/core/components_ng/render/adapter/rosen_render_context.h:1033` |
| AC-5.1 | R-18, R-19 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/render_context.h:731`、`frameworks/core/components_ng/render/render_property.h:202` |
| AC-5.2 | R-18, R-20 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/render_context.h:1052`、`frameworks/core/components_ng/render/render_context.h:1053` |
| AC-5.3 | R-18, R-21 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/render_context.h:731`、`frameworks/core/components_ng/render/render_context.h:1043` |
| AC-5.4 | R-18, R-22 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/render_context.h:737-769` |
| AC-6.1 | R-23, R-24 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/render_context.cpp:396` |
| AC-6.2 | R-23, R-25 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/render_context.cpp:404` |
| AC-6.3 | R-26, R-27 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/render/render_context.h:1053-1055` |
| AC-6.4 | R-26, R-28, R-29 | 已有实现补录 | 源码审查 | `frameworks/core/components_ng/property/property.h:99-102`、`interfaces/inner_api/ace_kit/include/ui/properties/gradient_property.h:521` |

## 规则定义

> **统一规则表，取消 FR/BR/EX/RC 四分类。** 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | 声明视效属性组 | 通过 `ACE_DEFINE_PROPERTY_GROUP` 宏展开为 `std::unique_ptr<组结构体>` 成员，初始 nullptr | 宏定义见 `frameworks/core/components_ng/property/property.h:79` | AC-1.1, AC-1.2, AC-1.3 |
| R-2 | 行为 | 在 RenderContext 声明视效属性 | 所有视效属性组与独立属性声明在 RenderContext，不进 LayoutProperty/PaintProperty | FrameNode 经 `RefPtr<RenderContext> renderContext_` 持有，见 `frameworks/core/components_ng/base/frame_node.h:1963` | AC-1.1, AC-1.4 |
| R-3 | 行为 | 首次对组内属性调用 `Update##name(value)` | 经 `GetOrCreate##group()` 触发 `std::make_unique<组结构体>()` | 宏体见 `frameworks/core/components_ng/property/property.h:79` | AC-1.2 |
| R-4 | 恢复 | 调用 `Reset##group()` | 执行 `prop##group##_.reset()` 释放组结构体内存，回退未分配态 | 宏体见 `frameworks/core/components_ng/property/property.h:99-102` | AC-1.3 |
| R-5 | 行为 | 检查视效属性存储载体 | 视效属性全部在 RenderContext，FrameNode 主结构仅持 `RefPtr` 引用 | `renderContext_` 构造期强制分配，见 `frameworks/core/components_ng/base/frame_node.h:1963` | AC-1.4 |
| R-6 | 行为 | 声明材质主信息存储 | `uiMaterial_` 为 `std::shared_ptr<UiMaterialInfo>`，初始空 | 类型见 `frameworks/core/components_ng/render/render_context.h:1043` | AC-2.1, AC-2.2, AC-2.3 |
| R-7 | 行为 | 读取 UiMaterialInfo 结构 | 聚合 material/immersiveConfig/transparencyCallbackId/materialColorModeChangeCallback 四字段 | 结构定义见 `frameworks/core/components/common/properties/ui_material.h:137` | AC-2.1 |
| R-8 | 行为 | 首次调用任一材质写入方法 | 若 `uiMaterial_` 为空则 `std::make_shared<UiMaterialInfo>(...)` 分配 | 四个触发点见 `frameworks/core/components_ng/render/render_context.cpp:304` | AC-2.2 |
| R-9 | 行为 | MaterialProcessor 注册/注销材质节点 | `RegisterMaterialNode`/`UnregisterMaterialNode` 管理材质节点列表 | 入口见 `frameworks/core/components_ng/render/render_context.cpp:299` | AC-2.3 |
| R-10 | 行为 | 声明独立视效属性 | 通过 `ACE_DEFINE_PROPERTY_ITEM_FUNC_WITHOUT_GROUP` 展开为 `std::optional<type>` 内联 | 宏见 `frameworks/core/components_ng/property/property.h:285` | AC-3.1, AC-3.2 |
| R-11 | 行为 | 读取独立属性声明 | SphericalEffect/PixelStretchEffect 等内联在 RenderContext | 声明见 `frameworks/core/components_ng/render/render_context.h:566-570` | AC-3.1 |
| R-12 | 边界 | 对已设置值的独立属性 Update 同值 | `NearEqual` 判断相等时短路返回，不触发 OnXxxUpdate | 宏体见 `frameworks/core/components_ng/property/property.h:288-297` | AC-3.2 |
| R-13 | 行为 | 声明 RS 渲染对象层 | RosenRenderContext 的 Modifier 全部 `std::shared_ptr` 懒分配 | 见 `frameworks/core/components_ng/render/adapter/rosen_render_context.h:1033` | AC-4.1, AC-4.2, AC-4.3 |
| R-14 | 行为 | 读取 GraphicModifiers 结构 | `graphics_` 为 `std::unique_ptr<GraphicModifiers>`，内含 8 个 shared_ptr Modifier | 见 `frameworks/core/components_ng/render/adapter/rosen_render_context.h:1033` | AC-4.1 |
| R-15 | 边界 | 属性值组被 Reset 释放 | 第一层组内存释放，第二层 RS Modifier 不立即释放，可能残留一帧 | 需 `DetachModifiers` 显式清理，见 `frameworks/core/components_ng/render/adapter/rosen_render_context.h:943` | AC-4.2 |
| R-16 | 恢复 | 属性值 Reset 后 RS 残留 | 渲染侧可能产生一帧错误渲染，由 DetachModifiers 兜底 | 见 `frameworks/core/components_ng/render/adapter/rosen_render_context.h:943` | AC-4.2 |
| R-17 | 行为 | 首次访问图形滤镜属性 | 第一层 GetOrCreate 分配 GraphicsProperty 组，第二层 OnGraphicsUpdate 创建 Modifier | 见 `frameworks/core/components_ng/render/render_context.h:676` | AC-4.3 |
| R-18 | 行为 | 材质双存储协同 | MaterialPreParams 组存原属性快照，uiMaterial_ shared_ptr 存材质本体 | 见 `frameworks/core/components_ng/render/render_context.h:731`、`frameworks/core/components_ng/render/render_context.h:1043` | AC-5.1, AC-5.2, AC-5.3, AC-5.4 |
| R-19 | 行为 | 材质生效前保存原属性 | PreBorderWidth/PreBorderColor/PreBackShadow/PreBackgroundColor 存入 MaterialPreParams 组 | 见 `frameworks/core/components_ng/render/render_property.h:202` | AC-5.1 |
| R-20 | 行为 | 材质 suppress 触发 | `savedMaterialForSuppress_`（RefPtr<UiMaterial>）保存材质本体，`materialSuppressed_` 置 true | 见 `frameworks/core/components_ng/render/render_context.h:1052` | AC-5.2 |
| R-21 | 恢复 | 材质 restore | 须同时恢复 uiMaterial_ 与 MaterialPreParams 两处，仅恢复一处导致泄漏或残留 | 见 `frameworks/core/components_ng/render/render_context.h:731` | AC-5.3 |
| R-22 | 行为 | 材质色写入 | `UpdateMaterialBackgroundColor` 复用 `propBackgroundColor_` 主存储，不创建独立材质槽 | 见 `frameworks/core/components_ng/render/render_context.h:737-769` | AC-5.4 |
| R-23 | 行为 | 双访问器范式 | GetOrCreate 写触发分配，Get 只读不触发分配 | 见 `frameworks/core/components_ng/render/render_context.cpp:396`、`frameworks/core/components_ng/render/render_context.cpp:404` | AC-6.1, AC-6.2 |
| R-24 | 行为 | 调用 GetOrCreateBdImage | 若 propBdImage_ 为空则 make_unique 分配 | 见 `frameworks/core/components_ng/render/render_context.cpp:396` | AC-6.1 |
| R-25 | 行为 | 调用 BdImage 只读访问器（const） | 返回 const 引用不触发分配，未设置返回 nullptr | 见 `frameworks/core/components_ng/render/render_context.cpp:404` | AC-6.2 |
| R-26 | 边界 | 检查状态标志存储 | materialSuppressed_ 等为普通 bool，未位域压缩 | 本特性优化范围不含标志位压缩，见 `frameworks/core/components_ng/render/render_context.h:1053-1055` | AC-6.3, AC-6.4 |
| R-27 | 边界 | 限定优化范围 | 本特性优化范围为属性值组与 RS 对象懒分配，标志位压缩为后续候选 | 见 `frameworks/core/components_ng/render/render_context.h:1053-1055` | AC-6.3 |
| R-28 | 边界 | 对已设置渐变组调用 colors_.clear() | 仅清空 vector 内容，组结构体 propGradient_ 仍常驻 | vector 见 `interfaces/inner_api/ace_kit/include/ui/properties/gradient_property.h:521` | AC-6.4 |
| R-29 | 边界 | 调用 ResetGradient() | `propGradient_.reset()` 释放组结构体内存（含 vector） | 见 `frameworks/core/components_ng/property/property.h:99-102` | AC-6.4 |

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|-----------|----------|----------|
| VM-1 | AC-1.1 | 源码审查 | `ACE_DEFINE_PROPERTY_GROUP` 宏展开为 unique_ptr 成员 |
| VM-2 | AC-1.2 | 源码审查 | GetOrCreate 首次 make_unique 分配 |
| VM-3 | AC-1.3 | 源码审查 | Reset 调用 reset() 释放 |
| VM-4 | AC-1.4 | 源码审查 | 视效属性在 RenderContext 不在 LayoutProperty |
| VM-5 | AC-2.1 | 源码审查 | uiMaterial_ 为 shared_ptr<UiMaterialInfo> |
| VM-6 | AC-2.2 | 源码审查 | 四个材质写入方法触发 make_shared |
| VM-7 | AC-2.3 | 源码审查 | RegisterMaterialNode/UnregisterMaterialNode |
| VM-8 | AC-3.1 | 源码审查 | 独立属性 optional 内联 |
| VM-9 | AC-3.2 | 源码审查 | NearEqual 同值短路 |
| VM-10 | AC-4.1 | 源码审查 | GraphicModifiers unique_ptr 含 8 shared_ptr |
| VM-11 | AC-4.2 | 源码审查 | 组 Reset 不立即释放 RS Modifier |
| VM-12 | AC-4.3 | 源码审查 | 双层分配链 GetOrCreate→OnUpdate |
| VM-13 | AC-5.1 | 源码审查 | MaterialPreParams 组存原属性 |
| VM-14 | AC-5.2 | 源码审查 | savedMaterialForSuppress_ 持有快照 |
| VM-15 | AC-5.3 | 源码审查 | restore 须同时恢复两处 |
| VM-16 | AC-5.4 | 源码审查 | MaterialBackgroundColor 复用主存储 |
| VM-17 | AC-6.1 | 源码审查 | GetOrCreateBdImage 触发分配 |
| VM-18 | AC-6.2 | 源码审查 | BdImage 只读访问器 不触发分配 |
| VM-19 | AC-6.3 | 源码审查 | bool 标志未位域压缩 |
| VM-20 | AC-6.4 | 源码审查 | Gradient clear vs reset 区别 |

## API 变更分析

### 新增 API

N/A，API 行为无变化。本特性为框架内部内存优化机制，不涉及对外 API 新增或变更。

### 变更/废弃 API

N/A，无 API 变更或废弃。

## 接口规格

### 接口定义

本特性为框架内部机制，无新增对外接口。以下为内部契约规格，供框架维护者遵循。

**[属性组懒分配宏 ACE_DEFINE_PROPERTY_GROUP]**

| 属性 | 值 |
|------|-----|
| 函数签名 | `ACE_DEFINE_PROPERTY_GROUP(group, type)` |
| 返回值 | 展开为 `GetOrCreate##group()`/`Get##group()`/`Reset##group()` 三方法 + `std::unique_ptr<type> prop##group##_` 成员 |
| 开放范围 | InnerApi |
| 错误码 | N/A |
| 关联 AC | AC-1.1, AC-1.2, AC-1.3 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| group | 标识符 | 是 | 无 | 命名组名，生成方法名后缀 |
| type | 类型名 | 是 | 无 | 必须是定义在 render_property.h 的组结构体 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 首次调用 `Update##name(value)` | `GetOrCreate##group()` 触发 `make_unique<type>()` | AC-1.2 |
| 2 | 调用 `Get##group()` const | 返回 const 引用，未设置返回 nullptr，不触发分配 | AC-6.2 |
| 3 | 调用 `Reset##group()` | `prop##group##_.reset()` 释放组内存 | AC-1.3 |

**[材质主信息懒分配 SetSystemMaterial]**

| 属性 | 值 |
|------|-----|
| 函数签名 | `void RenderContext::SetSystemMaterial(const RefPtr<UiMaterial>& material)` |
| 返回值 | void |
| 开放范围 | InnerApi |
| 错误码 | N/A |
| 关联 AC | AC-2.2, AC-2.3 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| material | `RefPtr<UiMaterial>` | 是 | 无 | 为空时跳过分配 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | `uiMaterial_` 为空且 material 非空 | `std::make_shared<UiMaterialInfo>(...)` 分配 | AC-2.2 |
| 2 | `uiMaterial_` 已存在 | 直接赋值 `uiMaterial_->material = material` | AC-2.2 |
| 3 | material 为空 | 触发 `UnregisterMaterialNode` | AC-2.3 |

## 兼容性声明

- **已有 API 行为变更:** 否，本特性为内部内存优化，不改变任何对外 API 的行为契约。
- **配置文件格式变更:** 否
- **数据存储格式变更:** 否，属性存储载体变化对序列化/Inspector 透明（Inspector 仍经 Get 系列访问）。
- **最低支持版本:** N/A（已有实现补录）
- **API 版本号策略:** N/A（不涉及 @since 标注）

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|--------|
| 视效属性归属 RenderContext | 所有视效属性组与独立属性必须声明在 RenderContext，不得迁入 LayoutProperty 或 PaintProperty | AC-1.4 |
| 双层懒分配独立性 | 属性值层（unique_ptr 组）与 RS 渲染对象层（shared_ptr Modifier）独立分配/释放，Reset 值不保证立即释放 RS 对象 | AC-4.2 |
| 双访问器范式 | 只读查询路径（Inspector/dump/clone）必须调用 Get 系列或 IfExist 访问器，不得调用 GetOrCreate 以免误触发分配 | AC-6.1, AC-6.2 |
| 材质双存储协同 | suppress/restore 必须同时处理 MaterialPreParams 组与 uiMaterial_ shared_ptr 两处 | AC-5.3 |
| 优化边界诚实性 | 本特性优化范围限定为属性值组与 RS 对象懒分配，状态标志位压缩为后续候选，不得声称"全部视效内存已优化" | AC-6.3 |

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|----------|----------|------|
| 内存 | 未设置任何视效属性的节点，RenderContext 上所有视效属性组为 nullptr，独立属性为 nullopt，材质主信息为空 shared_ptr | 源码审查 + 内存分析工具 | `frameworks/core/components_ng/property/property.h:79` |
| 性能 | 首次写入触发 make_unique 的开销为单次堆分配，后续写入直接赋值 | 源码审查 | `frameworks/core/components_ng/property/property.h:79` |
| 可测试性 | Get 系列只读访问器可用于断言未分配状态，GetOrCreate 可用于验证分配触发 | 源码审查 | `frameworks/core/components_ng/render/render_context.cpp:396-404` |
| 自动化维测 | Inspector 经 Get 系列读取视效属性，不得触发分配 | 源码审查 | `frameworks/core/components_ng/render/render_context.cpp:404` |

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 无差异 | 视效属性内存优化机制与设备类型无关 | 源码审查 | `frameworks/core/components_ng/property/property.h:79` |
| 平板 | 无差异 | 同上 | 源码审查 | `frameworks/core/components_ng/property/property.h:79` |
| 折叠屏 | 无差异 | 同上 | 源码审查 | `frameworks/core/components_ng/property/property.h:79` |

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 视效属性内存优化不影响无障碍语义 | 无 |
| 大字体 | 否 | 内存优化机制与大字体无关 | 无 |
| 深色模式 | 否 | 深色模式经 materialColorModeChangeCallback 触发，本特性仅优化其存储载体 | AC-2.2 |
| 多窗口/分屏 | 否 | 视效属性按节点存储，多窗口不影响懒分配机制 | 无 |
| 多用户 | 否 | 同上 | 无 |
| 版本升级 | 否 | 本特性为已有实现补录，不引入版本分支 | 无 |
| 生态兼容 | 否 | 内部机制，对生态透明 | 无 |

## 行为场景（可选，Gherkin）

```gherkin
Feature: 视效属性组懒分配
  作为 ArkUI 框架开发者
  我想要 视效属性组在 RenderContext 上按需分配
  以便 降低未使用视效特性的节点内存占用

  Scenario: 未设置视效属性的节点零组内存
    Given 一个新创建的 RenderContext 实例
    When 未调用任何视效属性 Update 方法
    Then propGradient_ 为 nullptr
    And propPointLight_ 为 nullptr
    And propMaterialPreParams_ 为 nullptr
    And uiMaterial_ 为空 shared_ptr

  Scenario: 首次写入渐变触发组分配
    Given 一个 RenderContext 实例且 propGradient_ 为 nullptr
    When 调用 UpdateLinearGradient(value)
    Then GetOrCreateGradient() 触发 make_unique<GradientProperty>()
    And propGradient_ 非空

  Scenario: Reset 渐变组释放内存
    Given 一个 RenderContext 实例且 propGradient_ 已分配
    When 调用 ResetGradient()
    Then propGradient_.reset() 执行
    And propGradient_ 为 nullptr

  Scenario Outline: 双访问器范式
    Given 一个 RenderContext 实例且 propBdImage_ 为 nullptr
    When 调用 <方法>
    Then <结果>

    Examples:
      | 方法 | 结果 |
      | GetOrCreateBdImage() | propBdImage_ 被分配 |
      | BdImage 只读访问器（const） | propBdImage_ 仍为 nullptr |
```

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（做什么/不做什么清晰）
- [x] 无语义模糊表述（"快速""稳定""尽可能"等）
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查（可复现/可观测/边界值/关联AC/无冲突）

## context-references

```yaml
context-queries:
  - repo: "openharmony/arkui_ace_engine"
    query: "ACE_DEFINE_PROPERTY_GROUP 宏的完整展开与 GetOrCreate/Get/Reset 三方法生成逻辑"
  - repo: "openharmony/arkui_ace_engine"
    query: "RosenRenderContext GraphicModifiers 结构与 RS Modifier 第二层懒分配机制"
  - repo: "openharmony/arkui_ace_engine"
    query: "材质 suppress/restore 时 MaterialPreParams 与 uiMaterial_ 的协同恢复路径"
```

**关键文档：** `frameworks/core/components_ng/property/property.h`、`frameworks/core/components_ng/render/render_context.h`、`frameworks/core/components_ng/render/adapter/rosen_render_context.h`
