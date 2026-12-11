# 特性规格

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | 绘制与视效适配 |
| 特性编号 | Func-02-02-01-Feat-02 |
| 所属 Epic | 跨平台适配层 |
| 优先级 | P1 |
| 目标版本 | API 9+ |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 标准 |

## 本次变更范围（Delta）

> 全新特性补录，无存量变更。本节跳过。

## 输入文档

- 源码路径：`frameworks/core/components_ng/render/canvas_image.h` + `frameworks/core/components_ng/render/adapter/`
- 设计文档：`02-cross-platform/02-render-backend-frameworks/core/components_ng/render/adapter/01-rosen-render-backend-frameworks/core/components_ng/render/adapter/design.md`

## 用户故事

### US-1: CanvasImage 基类与 RS 命名耦合适配

**作为** ACE 引擎开发者
**我想要** CanvasImage 基类通过 DrawToRSCanvas 纯虚方法定义绘制接口，PixelMapImage/DrawingImage/SvgCanvasImage 提供不同图片数据源的适配
**以便** 渲染后端能通过统一的图片基类获取绘制数据

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN CanvasImage 基类定义 THEN 声明纯虚 `DrawToRSCanvas(RSCanvas&, const RSRect& srcRect, const RSRect& dstRect, const BorderRadiusArray& radiusXY)`（`frameworks/core/components_ng/render/canvas_image.h:84-85`），并提供 `DrawRect` 空操作虚方法和静态 `Create` 工厂 | 正常 |
| AC-1.2 | WHEN PixelMapImage 继承 CanvasImage（`frameworks/core/components_ng/render/adapter/pixelmap_image.h:27`，virtual 继承）THEN DrawToRSCanvas 通过 Rosen Drawing API 绘制 PixelMap 数据 | 正常 |
| AC-1.3 | WHEN DrawingImage（`frameworks/core/components_ng/render/adapter/drawing_image.h:26`）或 SvgCanvasImage（`frameworks/core/components_ng/render/adapter/svg_canvas_image.h:23`）继承 CanvasImage THEN 分别封装 Drawing/SVG 图片数据源并在 DrawToRSCanvas 中绘制 | 正常 |
| AC-1.4 | WHEN ACE_UNITTEST 编译 THEN DrawToRSCanvas 参数中的 RSCanvas 替换为 Testing::TestingCanvas（`frameworks/core/components_ng/render/drawing_mock.h:62`；drawing_mock.h 共 84 个 Testing alias） | 边界 |
| AC-1.5 | WHEN 基类方法名含 RS 前缀 THEN 标记为已知 RS 命名耦合风险（DrawToRSCanvas），新后端适配时需注意 | 边界 |

### US-2: Modifier 适配器体系（Content/Overlay/Foreground）

**作为** ACE 引擎开发者
**我想要** ContentModifierAdapter/OverlayModifierAdapter/ForegroundModifierAdapter 将 NG 层的 Modifier 属性适配为 RS 层对应 StyleModifier，ModifierAdapter 工具类提供 RemoveModifier 入口
**以便** 组件视效属性能分层次注入 RS 渲染管线

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN ContentModifierAdapter 定义（`frameworks/core/components_ng/render/adapter/rosen_modifier_adapter.h:65`）THEN 继承 RSContentStyleModifier，构造时 DynamicCast 持有 NG ContentModifier，提供 Draw 与 AttachProperties | 正常 |
| AC-2.2 | WHEN OverlayModifierAdapter 定义（`frameworks/core/components_ng/render/adapter/rosen_modifier_adapter.h:89`）THEN 继承 RSOverlayStyleModifier 承载 Overlay 属性 | 正常 |
| AC-2.3 | WHEN ForegroundModifierAdapter 定义（`frameworks/core/components_ng/render/adapter/rosen_modifier_adapter.h:108`）THEN 继承 RSForegroundStyleModifier 承载 Foreground 属性 | 正常 |
| AC-2.4 | WHEN 转换入口被调用 THEN ConvertContentModifier/ConvertOverlayModifier/ConvertForegroundModifier 将 NG Modifier 属性转换为对应 RS Modifier（`frameworks/core/components_ng/render/adapter/rosen_modifier_adapter.h` 尾部声明） | 正常 |
| AC-2.5 | WHEN #ifndef ENABLE_ROSEN_BACKEND THEN `frameworks/core/components_ng/render/adapter/fake_modifier_adapter.cpp:20` 的 `ModifierAdapter::RemoveModifier` 为空操作 stub（`frameworks/core/components_ng/render/modifier_adapter.h:26-30` 为 final 工具类，仅声明该静态方法） | 边界 |

### US-3: Transition 适配（RosenTransitionEffect）

**作为** ACE 引擎开发者
**我想要** RosenTransitionEffect 将 NG 层的链式转场动效适配为 RS 层效果，使组件转场动效能映射到 RS 渲染管线
**以便** 转场动效在 Rosen 后端下可复现

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN RosenTransitionEffect 定义（`frameworks/core/components_ng/render/adapter/rosen_transition_effect.h:31`）THEN 作为转场效果基类提供基础能力 | 正常 |
| AC-3.2 | WHEN 处理链式转场 THEN 按 ChainedTransitionEffectType 分支映射（如 SLIDE_SWITCH，见 `frameworks/core/components_ng/render/adapter/rosen_transition_effect.cpp:163,262`），滑屏切换使用内置关键帧与曲线常量 | 正常 |
| AC-3.3 | WHEN ENABLE_ROSEN_BACKEND 未定义 THEN rosen_transition_effect.cpp 不进入编译（`render/BUILD.gn:78-84` rosen 源列表按宏选择） | 边界 |

### US-4: Effect 转换与毛玻璃参数

**作为** ACE 引擎开发者
**我想要** RosenEffectConverter 将 NG 层的 Effect 属性适配为 RS 层滤镜参数，包括毛玻璃 light/dark 两组参数
**以便** 视效属性能映射到 RS 渲染管线

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-4.1 | WHEN RosenEffectConverter::ConvertToFrostedGlassFilter THEN 将 FrostedGlassParam 转换为 RSNGFrostedGlassFilter 并按掩码设置 BlurParams 等参数（`frameworks/core/components_ng/render/adapter/rosen_effect_converter.cpp:59-64`） | 正常 |
| AC-4.2 | WHEN 毛玻璃 dark 参数存在 THEN 设置 darkModeBlurParams/darkModeWeightsEmboss 等 dark 组参数（`frameworks/core/components_ng/render/adapter/rosen_effect_converter.cpp:92-93`） | 正常 |
| AC-4.3 | WHEN TINTED_GLASS 场景 THEN 按 light/dark 插值背景参数组（`frameworks/core/components_ng/render/adapter/rosen_effect_converter.cpp:107-122`） | 正常 |
| AC-4.4 | WHEN 业务侧使用 STYLE_CARD_LIGHT/STYLE_CARD_DARK 等材质预设 THEN 预设参数（radius/saturation/brightness/maskColor）由外部系统主题资源加载（不在 ace_engine 仓内），本仓仅承接参数转换 | 边界 |
| AC-4.5 | WHEN 毛玻璃以外的视效 THEN 使用 converter 提供的其他转换路径（与 FrostedGlass 转换同文件维护） | 正常 |

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|-----------|----------|------|
| AC-1.1, AC-1.2, AC-1.3, AC-1.4, AC-1.5 | R-1, R-2, R-3, R-4, R-5 | TASK-F02-01 | 单测+编译检查 | `frameworks/core/components_ng/render/canvas_image.h:78-86`（基类与纯虚签名）；`frameworks/core/components_ng/render/adapter/pixelmap_image.h:27`；`frameworks/core/components_ng/render/adapter/drawing_image.h:26`；`frameworks/core/components_ng/render/adapter/svg_canvas_image.h:23`；`frameworks/core/components_ng/render/drawing_mock.h:62` |
| AC-2.1, AC-2.2, AC-2.3, AC-2.4, AC-2.5 | R-6, R-7, R-8, R-9, R-10 | TASK-F02-02 | 单测+源码审查 | `frameworks/core/components_ng/render/adapter/rosen_modifier_adapter.h:65,89,108`（三类 StyleModifier）；`frameworks/core/components_ng/render/modifier_adapter.h:26-30`（RemoveModifier 工具类）；`frameworks/core/components_ng/render/adapter/fake_modifier_adapter.cpp:20`（空操作） |
| AC-3.1, AC-3.2, AC-3.3 | R-11, R-12, R-13 | TASK-F02-03 | 单测+源码审查 | `frameworks/core/components_ng/render/adapter/rosen_transition_effect.h:31`；`frameworks/core/components_ng/render/adapter/rosen_transition_effect.cpp:163,262`（ChainedTransitionEffectType 分支）；`frameworks/core/components_ng/render/BUILD.gn:78-84`（rosen 源列表） |
| AC-4.1, AC-4.2, AC-4.3, AC-4.4, AC-4.5 | R-14, R-15, R-16, R-17, R-18 | TASK-F02-04 | 单测+源码审查 | `frameworks/core/components_ng/render/adapter/rosen_effect_converter.cpp:27-64`（FrostedGlass 参数掩码与转换）；`frameworks/core/components_ng/render/adapter/rosen_effect_converter.cpp:92-122`（dark 组与 TINTED_GLASS 插值） |

## 规则定义

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | CanvasImage 基类定义 | 声明纯虚 `DrawToRSCanvas(RSCanvas&, RSRect, RSRect, BorderRadiusArray)`（frameworks/core/components_ng/render/canvas_image.h:84-85），另提供 `DrawRect` 空操作虚方法与静态 Create 工厂 | 方法名含 RS 前缀 | AC-1.1 |
| R-2 | 行为 | PixelMapImage DrawToRSCanvas | 通过 Rosen Drawing API 绘制 | PixelMap 数据源；virtual 继承 CanvasImage | AC-1.2 |
| R-3 | 行为 | DrawingImage/SvgCanvasImage DrawToRSCanvas | 分别封装 Drawing/SVG 图片数据源绘制 | 继承 CanvasImage | AC-1.3 |
| R-4 | 边界 | ACE_UNITTEST 编译 | RSCanvas→TestingCanvas（frameworks/core/components_ng/render/drawing_mock.h:62） | 编译时替换，84 个 Testing alias | AC-1.4 |
| R-5 | 边界 | 基类 RS 命名耦合 | 标记为风险，新后端需注意 | DrawToRSCanvas 方法名 | AC-1.5 |
| R-6 | 行为 | ContentModifierAdapter 定义 | 继承 RSContentStyleModifier，构造时 DynamicCast 持有 NG ContentModifier | frameworks/core/components_ng/render/adapter/rosen_modifier_adapter.h:65 | AC-2.1 |
| R-7 | 行为 | OverlayModifierAdapter 定义 | 继承 RSOverlayStyleModifier | frameworks/core/components_ng/render/adapter/rosen_modifier_adapter.h:89 | AC-2.2 |
| R-8 | 行为 | ForegroundModifierAdapter 定义 | 继承 RSForegroundStyleModifier | frameworks/core/components_ng/render/adapter/rosen_modifier_adapter.h:108 | AC-2.3 |
| R-9 | 行为 | Modifier 转换入口 | ConvertContentModifier/ConvertOverlayModifier/ConvertForegroundModifier 将 NG Modifier 转换为对应 RS Modifier | 转换函数声明于 rosen_modifier_adapter.h | AC-2.4 |
| R-10 | 边界 | #ifndef ENABLE_ROSEN_BACKEND | `ModifierAdapter::RemoveModifier` 空操作（frameworks/core/components_ng/render/adapter/fake_modifier_adapter.cpp:20）；ModifierAdapter 为 final 工具类（frameworks/core/components_ng/render/modifier_adapter.h:26-30） | 编译链接守卫 | AC-2.5 |
| R-11 | 行为 | RosenTransitionEffect 定义 | 转场效果基类（frameworks/core/components_ng/render/adapter/rosen_transition_effect.h:31） | RS 层转场承接 | AC-3.1 |
| R-12 | 行为 | 链式转场处理 | 按 ChainedTransitionEffectType 分支映射（如 SLIDE_SWITCH），滑屏切换使用内置关键帧/曲线常量 | frameworks/core/components_ng/render/adapter/rosen_transition_effect.cpp:163,262 | AC-3.2 |
| R-13 | 边界 | ENABLE_ROSEN_BACKEND 未定义 | rosen_transition_effect.cpp 不进入编译（render/BUILD.gn rosen 源列表按宏选择） | 无后端时 | AC-3.3 |
| R-14 | 行为 | ConvertToFrostedGlassFilter | FrostedGlassParam→RSNGFrostedGlassFilter，按掩码设置参数 | frameworks/core/components_ng/render/adapter/rosen_effect_converter.cpp:59-64 | AC-4.1 |
| R-15 | 行为 | 毛玻璃 dark 参数 | 设置 darkModeBlurParams/darkModeWeightsEmboss 等 dark 组参数 | frameworks/core/components_ng/render/adapter/rosen_effect_converter.cpp:92-93 | AC-4.2 |
| R-16 | 行为 | TINTED_GLASS 场景 | light/dark 背景参数组插值 | frameworks/core/components_ng/render/adapter/rosen_effect_converter.cpp:107-122 | AC-4.3 |
| R-17 | 行为 | 材质预设使用 | STYLE_CARD_LIGHT/DARK 等预设参数由外部系统主题资源加载，本仓仅承接转换 | 预设不在 ace_engine 仓内 | AC-4.4 |
| R-18 | 行为 | 非 FrostedGlass 视效 | 使用同文件内其他转换路径 | rosen_effect_converter.cpp 维护 | AC-4.5 |

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | AC-1.1, AC-1.2, AC-1.3, AC-1.4, AC-1.5 | 单测+编译检查 | 基类纯虚签名、子类继承、Testing 替换。断言：`frameworks/core/components_ng/render/canvas_image.h:84-85` 纯虚 4 参数签名；`frameworks/core/components_ng/render/adapter/pixelmap_image.h:27`、`frameworks/core/components_ng/render/adapter/drawing_image.h:26`、`frameworks/core/components_ng/render/adapter/svg_canvas_image.h:23` 三个子类；`frameworks/core/components_ng/render/drawing_mock.h:62` RSCanvas→TestingCanvas。 |
| VM-2 | AC-2.1, AC-2.2, AC-2.3, AC-2.4, AC-2.5 | 单测+源码审查 | 三类 StyleModifier、转换入口、空操作 stub。断言：`frameworks/core/components_ng/render/adapter/rosen_modifier_adapter.h:65/89/108` 三类继承关系；`frameworks/core/components_ng/render/modifier_adapter.h:26-30` final 工具类仅 RemoveModifier；`frameworks/core/components_ng/render/adapter/fake_modifier_adapter.cpp:20` 空操作。 |
| VM-3 | AC-3.1, AC-3.2, AC-3.3 | 单测+源码审查 | 转场基类、链式分支、编译选择。断言：`frameworks/core/components_ng/render/adapter/rosen_transition_effect.h:31` 基类；`frameworks/core/components_ng/render/adapter/rosen_transition_effect.cpp:163,262` SLIDE_SWITCH 分支；`render/BUILD.gn:78-84` 宏选择。 |
| VM-4 | AC-4.1, AC-4.2, AC-4.3, AC-4.4, AC-4.5 | 单测+源码审查 | FrostedGlass 转换、dark 组参数、预设边界。断言：`frameworks/core/components_ng/render/adapter/rosen_effect_converter.cpp:59-64` 过滤器构造；`:92-93` dark 参数；`:107-122` TINTED_GLASS 插值；材质预设参数来自外部主题资源（不在本仓）。 |

## API 变更分析

N/A，框架内部适配层，无 SDK API 变更。

## 接口规格

### 接口定义

**CanvasImage::DrawToRSCanvas**

| 属性 | 值 |
|------|-----|
| 函数签名 | `virtual void CanvasImage::DrawToRSCanvas(RSCanvas& canvas, const RSRect& srcRect, const RSRect& dstRect, const BorderRadiusArray& radiusXY) = 0` |
| 返回值 | `void` |
| 开放范围 | InnerApi |
| 错误码 | N/A |
| 关联 AC | AC-1.1 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| canvas | RSCanvas& | 是 | N/A | ACE_UNITTEST 时替换为 TestingCanvas（frameworks/core/components_ng/render/drawing_mock.h:62） |
| srcRect/dstRect | const RSRect& | 是 | N/A | 源/目标绘制区域 |
| radiusXY | const BorderRadiusArray& | 是 | N/A | 圆角半径 |

**ModifierAdapter::RemoveModifier**

| 属性 | 值 |
|------|-----|
| 函数签名 | `static void ModifierAdapter::RemoveModifier(int32_t modifierId)` |
| 返回值 | `void` |
| 开放范围 | InnerApi |
| 错误码 | N/A |
| 行为说明 | ModifierAdapter 为 final 工具类（frameworks/core/components_ng/render/modifier_adapter.h:26-30）；Rosen 实现见 rosen_modifier_adapter.cpp，无后端时 frameworks/core/components_ng/render/adapter/fake_modifier_adapter.cpp:20 空操作 |
| 关联 AC | AC-2.5 |

## 兼容性声明

- **已有 API 行为变更:** 否
- **配置文件格式变更:** 否
- **数据存储格式变更:** 否
- **最低支持版本:** API 9
- **API 版本号策略:** InnerApi

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 基类 RS 耦合 | CanvasImage::DrawToRSCanvas 方法名含 RS 前缀 | AC-1.1, AC-1.5 |
| 三模式 Modifier | Content/Overlay/Foreground 三类 StyleModifier 分层注入 RS 渲染管线 | AC-2.1, AC-2.2, AC-2.3, AC-2.4 |
| 毛玻璃参数 | light/dark 两组参数由 RosenEffectConverter 转换；业务侧材质预设参数由外部系统主题资源加载（不在 ace_engine 仓内） | AC-4.2, AC-4.3, AC-4.4 |
| 空操作 Stub | fake_modifier_adapter 在无后端时提供空操作 | AC-2.5 |

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | Modifier 转换与挂载不引入额外拷贝 | 源码审查 | `frameworks/core/components_ng/render/adapter/rosen_modifier_adapter.cpp` |
| 内存 | ModifierAdapter 子类持 NG Modifier 弱引用 + RS 属性数据 | 内存分析 | `frameworks/core/components_ng/render/adapter/rosen_modifier_adapter.h` |
| 可测试性 | CanvasImage 可通过 Testing 假类测试 | 单测覆盖率 | UT 报告 |

## 多设备适配声明

无差异。所有设备类型使用相同的绘制与视效适配代码。

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 适配层不直接影响 | N/A |
| 大字体 | 否 | 适配层不直接影响 | N/A |
| 深色模式 | 是 | 毛玻璃转换区分 light/dark 参数组 | AC-4.2, AC-4.3 |
| 多窗口/分屏 | 否 | 适配层不直接影响 | N/A |
| 版本升级 | 否 | 适配层内部变更 | N/A |
| 生态兼容 | 是 | CROSS_PLATFORM 编译控制适配层选择 | AC-2.5 |

## Spec 自审清单

- [x] 无"待定""TBD""TODO"等占位符
- [x] 所有 AC 使用 WHEN/THEN 格式
- [x] 范围边界明确
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致
- [x] 规则表每条通过 5 项质量检查

## context-references

```yaml
context-queries:
  - repo: "openharmony/ace_engine"
    query: "CanvasImage 基类 DrawToRSCanvas 方法与 RS 前缀命名耦合设计"
  - repo: "openharmony/ace_engine"
    query: "RosenModifierAdapter Content/Overlay/Extended 三模式适配器设计"
  - repo: "openharmony/ace_engine"
    query: "RosenEffectAdapter 毛玻璃材质 Regular/Dark 预设参数映射"
  - repo: "openharmony/ace_engine"
    query: "fake_modifier_adapter.cpp 空操作 stub 与 ENABLE_ROSEN_BACKEND 宏守卫"
```

**关键文档：** ace_engine `frameworks/core/components_ng/render/adapter/`
