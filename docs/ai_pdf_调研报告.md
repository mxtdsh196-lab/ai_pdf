# ai_pdf 生态调研报告（2026-11-27）

调研范围：Typst 官方包索引 **5304 个包** + GitHub **2202 个 typst 项目**。

## 一、已验证可行的

### 1. 已落地：删掉重复的 cetz（-316KB）
包里同时有 cetz 0.5.2 和 0.5.3。引用统计：**0.5.2 被 29 处依赖**（alchemist / cetz-plot / cetz-fields / cetz-venn / zap / ctz-euclide / quick-vertex），0.5.3 只有我自己 3 处。

theme2.typ 降到 0.5.2、删 0.5.3 后：内嵌文件 353→312，b64 2,181,324→1,857,896，**包体 2,816,641 → 2,493,133**。同一份构型图输出的 PDF 字节数 222432 完全一致（零降级）。

### 2. 已跑通：自建 OBJ + maquette 渲染真 3D
不内嵌 molfig（省 1.26MB），只内嵌 **maquette（b64 491KB）**，球/棒由 Typst 现算 OBJ 喂给它。

- CH₄：1112 顶点 / 2092 面 / OBJ≈50KB / 编译 1.9 秒
- 球面光滑、棒是带光照的圆柱、前后遮挡由真实 3D 深度决定
- 相机（azimuth/elevation/distance）和光照（lights）全部暴露成参数

**代价**：PNG 是**未压缩原始 RGBA**，体积 = 像素数×4（22mm→57KB，18mm→38KB）。SVG 不可用（flat shading，球面每片三角面都看得见）。

## 二、调研后否决的

| 候选 | 想解决什么 | 为什么不行 |
|---|---|---|
| **typed-smiles**（170KB） | 替代 molchemist（1430KB），省 1.26MB | 只有「全标 H」和「不标 H」两档。`show-h:false` 漏掉 OH 的 H；`show-h:true` 把苯画成 6 个 CH。**没有骨架式这一档**，教学不合格 |
| **atomic**（20KB） | 补原子结构 / 电子排布图 | 依赖 cetz 0.3.2，与当前版本不兼容，直接报错跑不起来 |
| **字体子集化** | 压 PDF 体积 | `optimize_pdf` 实测 222432→223361（反而大 929 字节），说明 make_pdf 已经做了 |
| **lilaq**（592KB） | 更强的数据可视化 | 比现用的 cetz-plot（228KB）大 364KB，高中场景（函数图/柱状图）用不到它的误差棒、交互图表 |

## 三、顺带查明的事实（避免以后重复踩）

- 打包白名单是 `_KEEP_EXT = ('.typ', '.toml', '.wasm')`，**README / LICENSE / 图片从来就没打进包**。所以「删文档省体积」这条路不存在。
- 包内真正的体积构成：molchemist 两个 WASM 1.43MB、cetz 682KB、conic-toan 644KB、ctz-euclide 338KB、mitex 300KB。
- conic-toan 的 `lib/do-thi.typ`（函数图）只依赖 `ve.typ`，其余模块（slide 52KB / cau-hoi 57KB / baigiang 36KB / bang 37KB）我认为可以裁剪，但需要逐条验证 import 链，**暂不动**。
- 7 个内嵌但速查表未引用的包（alchemist 89 / tidy 54 / oxifmt 51 / physica 35 / cetz-fields 27 / cetz-venn 7 / ezchem 6 ≈ 267KB）可删，但 physica（物理图形）和 alchemist（另一种骨架式）**可能以后要用**，暂留。

## 四、体积账（决策用）

| 路线 | 包体 | 说明 |
|---|---|---|
| 最初 v2.5.16 | 2,816,641 | 起点 |
| **现在 v2.5.17** | **2,493,133** | 删重复 cetz |
| + maquette 3D | **2,984,451** | 净比最初 **+168KB** |
| 若再删 7 个未引用包 | ≈2,900,000 | 再省约 90KB |
| 若再裁 conic-toan | ≈2,700,000 | 需验证 import，风险中等 |

**PDF 体积**：现在 222KB（7 分子 × 球棍+填充，2D）。改「球棍 3D(18mm) + 填充 2D」后约 **378KB**。

## 五、结论

1. **省 1.26MB 的路子（换掉 molchemist）走不通** —— typed-smiles 差一档骨架式。
2. 3D 的净成本因此是 **+168KB 包体**（不是最初估的 +491KB），因为删 cetz 省下的 316KB 抵掉了大半。
3. 剩余优化空间都不大（7 包 90KB / conic-toan 约 200KB 但需验证），性价比低于「先把 3D 集成完成」。