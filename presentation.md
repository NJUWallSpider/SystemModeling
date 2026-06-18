---
marp: true
theme: default
paginate: true
math: katex
html: true
size: 16:9
style: |
  @import url('https://fonts.googleapis.com/css2?family=EB+Garamond:ital,wght@0,400;0,600;0,700;1,400&display=swap');

  :root {
    --navy: #1a2a4a;
    --navy-light: #2c4a7c;
    --grey-dark: #3a3a3a;
    --grey-mid: #6b6b6b;
    --grey-light: #f4f4f6;
    --red: #8b1a1a;
    --red-light: #fff0f0;
    --blue-light: #dce8ff;
    --accent-gold: #c9a84c;
  }

  section {
    font-family: 'EB Garamond', 'Times New Roman', 'Microsoft YaHei UI', serif;
    background: #ffffff;
    color: var(--grey-dark);
    padding: 38px 56px 30px 56px;
    font-size: 18px;
    line-height: 1.55;
  }

  /* ── Headings ── */
  h1 {
    font-size: 1.75em;
    color: var(--navy);
    margin: 0 0 0.25em 0;
    letter-spacing: 0.01em;
  }
  h2 {
    font-size: 1.25em;
    color: var(--navy);
    border-bottom: 3px solid var(--navy);
    padding-bottom: 0.2em;
    margin: 0 0 0.6em 0;
    letter-spacing: 0.01em;
  }
  h3 {
    font-size: 1.05em;
    color: var(--navy-light);
    margin: 0.4em 0 0.3em 0;
  }

  /* ── Pagination ── */
  section::after {
    color: var(--grey-mid);
    font-size: 0.75em;
    font-family: 'Times New Roman', serif;
  }

  /* ── Math ── */
  .katex { font-size: 1.05em; }

  /* ── Shared Utility ── */
  strong { color: var(--navy); }
  em { color: var(--grey-mid); font-style: italic; }

  /* ── Warning / callout box ── */
  .warn {
    border-left: 5px solid var(--red);
    background: var(--red-light);
    color: var(--red);
    padding: 10px 16px;
    border-radius: 0 6px 6px 0;
    margin: 10px 0;
    font-size: 0.92em;
    font-weight: 600;
  }

  /* ── Info box (navy) ── */
  .info {
    border-left: 5px solid var(--navy-light);
    background: var(--blue-light);
    color: var(--navy);
    padding: 10px 16px;
    border-radius: 0 6px 6px 0;
    margin: 10px 0;
    font-size: 0.92em;
  }

  /* ── Card row ── */
  .cards {
    display: flex;
    gap: 14px;
    margin-top: 12px;
  }
  .card {
    flex: 1;
    border-top: 4px solid var(--navy);
    background: var(--grey-light);
    padding: 12px 14px;
    border-radius: 0 0 6px 6px;
    font-size: 0.85em;
    line-height: 1.5;
  }
  .card .card-title {
    font-weight: 700;
    color: var(--navy);
    font-size: 1em;
    margin-bottom: 6px;
    display: block;
  }

  /* ── Two-column ── */
  .cols {
    display: flex;
    gap: 32px;
    height: calc(100% - 60px);
    align-items: flex-start;
  }
  .col-l { min-width: 0; }
  .col-r { min-width: 0; }

  /* ── Pipeline steps (chevron look) ── */
  .pipeline {
    display: flex;
    gap: 0;
    margin-top: 10px;
  }
  .step {
    flex: 1;
    background: var(--navy);
    color: white;
    padding: 14px 10px 14px 18px;
    position: relative;
    font-size: 0.82em;
    line-height: 1.45;
    clip-path: polygon(0 0, calc(100% - 16px) 0, 100% 50%, calc(100% - 16px) 100%, 0 100%, 16px 50%);
  }
  .step:first-child {
    clip-path: polygon(0 0, calc(100% - 16px) 0, 100% 50%, calc(100% - 16px) 100%, 0 100%);
    padding-left: 14px;
  }
  .step:last-child {
    clip-path: polygon(0 0, 100% 0, 100% 100%, 0 100%, 16px 50%);
  }
  .step .step-num {
    font-size: 1.4em;
    font-weight: 700;
    display: block;
    margin-bottom: 4px;
    color: var(--accent-gold);
  }
  .step .step-title {
    font-weight: 700;
    font-size: 0.95em;
    display: block;
    margin-bottom: 4px;
  }
  .step-even { background: var(--navy-light); }

  /* ── Comparison table ── */
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.88em;
  }
  thead tr th {
    background: var(--navy);
    color: white;
    padding: 9px 14px;
    text-align: center;
    font-weight: 600;
  }
  tbody tr td {
    padding: 8px 14px;
    border-bottom: 1px solid #ddd;
    text-align: center;
  }
  tbody tr:nth-child(even) td { background: #f8f8fb; }
  tbody tr.best td {
    background: var(--blue-light);
    font-weight: 700;
    color: var(--navy);
  }
  tbody tr td:first-child { text-align: left; font-weight: 500; }

  /* ── Limitation cards ── */
  .lim-card {
    flex: 1;
    border: 1.5px solid #ddd;
    border-top: 4px solid var(--red);
    border-radius: 0 0 8px 8px;
    padding: 14px 16px;
    background: #fff;
    font-size: 0.84em;
    box-shadow: 0 2px 8px rgba(0,0,0,0.07);
  }
  .lim-card .lim-title {
    font-weight: 700;
    color: var(--red);
    font-size: 1em;
    margin-bottom: 8px;
    display: block;
  }

  /* ── DRO formula box ── */
  .dro-box {
    background: var(--navy);
    color: white;
    border-radius: 10px;
    padding: 22px 28px;
    text-align: center;
  }
  .dro-box .katex { color: white; font-size: 1.2em; }
  .dro-box .dro-note {
    margin-top: 14px;
    font-size: 0.88em;
    color: #c8d8ff;
    line-height: 1.5;
  }

  /* ── System diagram boxes ── */
  .sys-box {
    border-radius: 10px;
    padding: 18px 22px;
    font-size: 0.84em;
    line-height: 1.55;
    height: 100%;
    box-sizing: border-box;
  }
  .sys-outer { background: #dce8ff; border: 2px solid var(--navy-light); }
  .sys-inner { background: #ffe8e8; border: 2px solid var(--red); }
  .sys-title {
    font-weight: 700;
    font-size: 1.05em;
    margin-bottom: 10px;
    display: block;
  }

  /* ── Scenario tree ── */
  .tree-svg { width: 100%; height: 100%; }

  /* ── TITLE SLIDE ── */
  section.cover {
    background: linear-gradient(145deg, var(--navy) 0%, #2c4a7c 60%, #1a3a6a 100%);
    color: white;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    text-align: center;
    padding: 60px 80px;
  }
  section.cover h1 {
    color: white;
    font-size: 2.0em;
    line-height: 1.25;
    margin-bottom: 0.1em;
  }
  section.cover h2 {
    color: var(--accent-gold);
    border: none;
    font-size: 1.15em;
    margin-bottom: 0.8em;
    font-weight: 400;
    font-style: italic;
  }
  section.cover .subtitle {
    color: #b0c4e8;
    font-size: 0.92em;
    line-height: 1.7;
    margin-top: 10px;
  }
  section.cover .meta {
    margin-top: 30px;
    border-top: 1px solid rgba(255,255,255,0.25);
    padding-top: 18px;
    color: #c8d8ff;
    font-size: 0.88em;
    letter-spacing: 0.03em;
  }

  /* ── SECTION DIVIDER ── */
  section.divider {
    background: var(--navy);
    color: white;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    text-align: center;
  }
  section.divider h1 { color: var(--accent-gold); font-size: 1.5em; }
  section.divider h2 { color: white; border: none; font-size: 1.1em; font-weight: 400; font-style: italic; }
  section.divider .part-num {
    font-size: 5em;
    color: rgba(255,255,255,0.08);
    font-weight: 700;
    position: absolute;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -60%);
    pointer-events: none;
    z-index: 0;
    letter-spacing: -0.05em;
  }

  /* ── blockquote override ── */
  blockquote {
    border-left: 4px solid var(--navy-light);
    padding: 6px 14px;
    color: var(--grey-mid);
    font-style: italic;
    margin: 10px 0;
    background: var(--grey-light);
    border-radius: 0 5px 5px 0;
  }
  blockquote strong { color: var(--navy-light); }

  /* ── summary comparison table ── */
  .sum-table { font-size: 0.82em; }
  .sum-table thead tr th:last-child {
    background: var(--accent-gold);
    color: var(--navy);
  }
  .sum-table tbody tr td:last-child {
    background: #fdf6e3;
    color: var(--navy);
    font-weight: 600;
  }

  /* ── final slide ── */
  section.final {
    background: linear-gradient(145deg, var(--navy) 0%, #2c4a7c 100%);
    color: white;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    text-align: center;
  }
  section.final h1 { color: var(--accent-gold); font-size: 2em; }
  section.final p { color: #c8d8ff; font-size: 1em; margin: 6px 0; }
---

<!-- _class: cover -->

# Improving Portfolio Efficiency
## A Genetic Algorithm Approach

<div class="subtitle">
基于 Xiaolou Yang (2006) 论文的深度解析与 DRO 前沿拓展<br>
<em style="color:#8ab0e0;">Computational Economics, Vol. 28, pp. 1–14</em>
</div>

<div class="meta">
汇报人：[姓名] &nbsp;·&nbsp; 课程：系统建模 &nbsp;·&nbsp; 总时长：约 10–12 分钟
</div>

---

<!-- _class: divider -->

<div class="part-num">Ⅰ</div>

# Part I · 原论文核心方法深度解析

## 研究动机 · 模型构建 · 情景树 · 运作实例 · 实证结果

---

## Slide 1 · 研究动机：均值方差 (MV) 模型的痛点

<div class="cols">
<div class="col-l" style="width:42%; background:var(--grey-light); padding:18px 20px; border-radius:8px;">

**经典 Markowitz 模型**

$$\max_\omega \; \omega'\mu \;-\; \frac{\delta}{2}\,\omega'\Sigma\omega$$

其中 $\mu$ 为**真实**期望收益，$\Sigma$ 为协方差矩阵，$\delta$ 为风险厌恶系数。

<div class="warn">

<strong>核心痛点：估计风险 (Estimation Risk)</strong><br>
真实 $\mu$ 未知，只能以 $\hat{\mu}$ 代替，导致权重 $\omega$ 剧烈震荡、极端化。

</div>

> **Chopra & Ziemba (1993)：** 均值估计误差的影响约为方差误差的 **10 倍**。

**传统贝叶斯方法的局限：**
- 依赖单一先验，泛化性不足
- 多期动态场景下计算量爆炸
- 无法纳入多种未来不确定性情景

</div>
<div class="col-r" style="width:58%; padding-left:8px;">

**现有方法无法同时回答：**

<div style="background: var(--blue-light); border-radius:8px; padding:16px 20px; margin-bottom:16px;">

历史数据估计误差 &nbsp;+&nbsp; 未来市场不确定性，如何<strong>同时</strong>处理？

</div>

**本文创新性解法：**

<div style="background:var(--navy); color:white; border-radius:10px; padding:20px 24px; text-align:center;">
<div style="font-size:1.1em; font-weight:700; color:var(--accent-gold); margin-bottom:10px;">
遗传算法 (Genetic Algorithm)
<br>+<br>
状态相依情景树 (Scenario Tree)
</div>
<div style="font-size:0.88em; color:#b0c4e8; line-height:1.6;">
Forward-looking：利用历史信息预测多状态未来路径<br>
Backward-induction：从终期最优解逐步倒推当前决策
</div>
</div>

<div style="margin-top:12px; font-size:0.85em; color:var(--grey-mid);">
数据来源：MSCI 8国股票/债券月度指数，样本区间 1970.01–2004.12
</div>

</div>
</div>

---

## Slide 2 · 模型构建：适应度函数与 GA 机制映射

<div style="background:var(--grey-light); border-radius:8px; padding:16px 24px; margin-bottom:16px;">

**核心目标函数（投资者最大化期望效用）**

$$\text{Max EU} \;=\; \sum_{s} \pi_t^s \; u\!\left(w_t^s\right)$$

<div style="display:flex; gap:32px; margin-top:10px; font-size:0.88em;">

<div> 

<strong>$\pi_t^s$</strong>：时间 $t$，状态 $s$ 发生的<strong>预测概率</strong>

</div>

<div> 

<strong>$u(\cdot)$</strong>：<strong>对数效用函数</strong>（体现风险厌恶偏好）

</div>

<div> 

约束：$\displaystyle\sum_i \delta_{i,t}^s = 1,\;\; \delta_{i,t}^s \ge 0$（无卖空）

</div>

</div>

</div>

**GA 机制与投资组合要素的对照**

<div class="cards">
<div class="card">
<span class="card-title">🧬 基因 (Gene)</span>

单个资产权重 $w_i$<br>

<em>如：30% MSFT</em>
</div>
<div class="card">
<span class="card-title">🧬 染色体 (Chromosome)</span>
候选投资组合<br>

$[w_1, w_2, \ldots, w_8]$<br>

<em>种群大小：<strong>40</strong>（最优）</em>
</div>
<div class="card">
<span class="card-title">⚡ 适应度 (Fitness)</span>
目标函数值 Max EU<br>
<em>以对数效用衡量</em>
</div>
<div class="card">
<span class="card-title">🔄 进化算子</span>

① 轮盘赌选择<br>
② 加权平均交叉<br>

③ 变异率 $= 0.05 \times r_n$

</div>
</div>

<div style="margin-top:12px; font-size:0.84em; color:var(--grey-mid);">
🔬 <strong>实验确定参数：</strong> 迭代次数 30 次（适应度在第 18 次后收敛，标准差在第 30 次趋零）；候选数 40（综合收敛速度与稳健性最优）。
</div>

---

## Slide 3 · 动态扩展：多期情景树 (Scenario Tree) 机制

<div class="cols">
<div class="col-l" style="width:60%;">

**情景树结构示意（参照 Yang (2006) Figure 3 重绘）**

<div style="background:var(--grey-light); border-radius:10px; padding:16px; margin-top:4px;">
<svg viewBox="0 0 500 280" style="width:100%; height:220px;" xmlns="http://www.w3.org/2000/svg">
  <!-- Arrows for Forward / Backward -->
  <defs>
    <marker id="arrowR" markerWidth="8" markerHeight="6" refX="8" refY="3" orient="auto">
      <polygon points="0 0, 8 3, 0 6" fill="#1a2a4a"/>
    </marker>
    <marker id="arrowL" markerWidth="8" markerHeight="6" refX="0" refY="3" orient="auto">
      <polygon points="8 0, 0 3, 8 6" fill="#8b1a1a"/>
    </marker>
  </defs>
  <!-- Forward arrow -->
  <line x1="60" y1="22" x2="440" y2="22" stroke="#1a2a4a" stroke-width="2" marker-end="url(#arrowR)"/>
  <text x="220" y="17" fill="#1a2a4a" font-size="12" font-weight="bold" text-anchor="middle">Forward-looking（概率与收益预测）</text>
  <!-- Backward arrow -->
  <line x1="440" y1="258" x2="60" y2="258" stroke="#8b1a1a" stroke-width="2" marker-end="url(#arrowL)"/>
  <text x="250" y="272" fill="#8b1a1a" font-size="12" font-weight="bold" text-anchor="middle">Backward-induction（贝尔曼方程倒推）</text>
  <!-- t labels -->
  <text x="80" y="145" fill="#555" font-size="13" font-weight="bold" text-anchor="middle">t=0</text>
  <text x="230" y="105" fill="#555" font-size="13" font-weight="bold" text-anchor="middle">t=1</text>
  <text x="400" y="75" fill="#555" font-size="13" font-weight="bold" text-anchor="middle">t=2</text>
  <!-- Root node -->
  <circle cx="100" cy="140" r="18" fill="#1a2a4a"/>
  <text x="100" y="145" fill="white" font-size="11" text-anchor="middle" font-weight="bold">t=0</text>
  <!-- t=1 nodes -->
  <circle cx="240" cy="90" r="16" fill="#2c4a7c"/>
  <text x="240" y="95" fill="white" font-size="10" text-anchor="middle">S=1 ↑</text>
  <circle cx="240" cy="190" r="16" fill="#2c4a7c"/>
  <text x="240" y="195" fill="white" font-size="10" text-anchor="middle">S=2 ↓</text>
  <!-- t=2 nodes from S=1 -->
  <circle cx="380" cy="55" r="15" fill="#4a7cc0"/>
  <text x="380" y="60" fill="white" font-size="9" text-anchor="middle">↑↑</text>
  <circle cx="380" cy="125" r="15" fill="#4a7cc0"/>
  <text x="380" y="130" fill="white" font-size="9" text-anchor="middle">↑↓</text>
  <!-- t=2 nodes from S=2 -->
  <circle cx="380" cy="165" r="15" fill="#4a7cc0"/>
  <text x="380" y="170" fill="white" font-size="9" text-anchor="middle">↓↑</text>
  <circle cx="380" cy="228" r="15" fill="#4a7cc0"/>
  <text x="380" y="233" fill="white" font-size="9" text-anchor="middle">↓↓</text>
  <!-- Edges t=0 → t=1 -->
  <line x1="117" y1="130" x2="224" y2="98" stroke="#555" stroke-width="1.8"/>
  <line x1="117" y1="150" x2="224" y2="182" stroke="#555" stroke-width="1.8"/>
  <!-- π labels -->
  <text x="165" y="105" fill="#1a2a4a" font-size="11" font-style="italic">π₁=0.6</text>
  <text x="162" y="172" fill="#1a2a4a" font-size="11" font-style="italic">π₂=0.4</text>
  <!-- Edges t=1→t=2 -->
  <line x1="256" y1="80" x2="365" y2="62" stroke="#888" stroke-width="1.5"/>
  <line x1="256" y1="98" x2="365" y2="118" stroke="#888" stroke-width="1.5"/>
  <line x1="256" y1="182" x2="365" y2="158" stroke="#888" stroke-width="1.5"/>
  <line x1="256" y1="198" x2="365" y2="220" stroke="#888" stroke-width="1.5"/>
</svg>
</div>
<div style="font-size:0.8em; color:var(--grey-mid); text-align:center; margin-top:4px;">T=10期，5种状态；实验中节点数呈指数扩展</div>

</div>
<div class="col-r" style="width:40%; padding-left:4px;">

<div style="margin-bottom:14px;">
<div style="background:var(--blue-light); border-radius:8px; padding:12px 16px;">
<strong style="color:var(--navy);">➡ Forward-looking</strong><br>
<span style="font-size:0.88em;">结合历史信息，沿树形路径预测各状态下的资产收益率 $r_i^s$ 与状态概率 $\pi^s$，形成"多重未来情景"。</span>
</div>
</div>

<div>
<div style="background:#fff0e8; border-radius:8px; padding:12px 16px; border-left:4px solid #c86400;">
<strong style="color:#7a3b00;">⬅ Backward-induction</strong><br>
<span style="font-size:0.88em;">从 $T=10$ 终期最优解出发，基于贝尔曼方程思想逐期倒推，克服单期模型的短视缺陷，得到 $t=0$ 的最优权重。</span>
</div>
</div>

<div class="info" style="margin-top:14px; font-size:0.84em;">
💡 <strong>Multi-state vs Single-state</strong><br>
单状态 GA 无法捕捉跨期风险不一致性；多状态 GA 将离散化状态空间注入模型，显著提升样本外表现。
</div>

</div>
</div>

---

## Slide 4 · 【运作实例】GA 如何在情景树上搜索最优组合？

<div style="font-size:0.85em; color:var(--grey-mid); margin-bottom:10px; text-align:center; font-style:italic;">
简化示例：单期 2 状态，2 种候选组合（说明 GA 核心计算流程）
</div>

<div class="pipeline">
<div class="step">
<span class="step-num">①</span>
<span class="step-title">初始化种群</span>
随机生成两个候选组合：<br><br>
<strong style="color:var(--accent-gold);">组合 A</strong><br>
标普 70% + 美债 30%<br><br>
<strong style="color:#a0d0ff;">组合 B</strong><br>
标普 10% + 美债 90%
</div>
<div class="step step-even">
<span class="step-num">②</span>
<span class="step-title">情景树设定</span>
Forward-looking<br>预测 t=1 两种状态：<br><br>
🐂 牛市 $\pi=0.6$<br>
&ensp;&ensp;标普 +10%，债 +2%<br><br>
🐻 熊市 $\pi=0.4$<br>
&ensp;&ensp;标普 −8%，债 +3%
</div>
<div class="step">
<span class="step-num">③</span>
<span class="step-title">适应度计算</span>
$\text{EU}(A)$<br>
$= 0.6\ln(R_A^{bull})$<br>
$+\,0.4\ln(R_A^{bear})$<br>
$= \mathbf{0.85}$ ✅ 胜出<br><br>
$\text{EU}(B)$<br>
$= 0.6\ln(R_B^{bull})$<br>
$+\,0.4\ln(R_B^{bear})$<br>
$= 0.60$
</div>
<div class="step step-even">
<span class="step-num">④</span>
<span class="step-title">进化：交叉＋变异</span>
A 适应度高 → 存活概率大<br><br>
与次优个体<strong>加权平均交叉</strong>，并施加微小<strong>变异</strong><br>
（变异率 $= 0.05 \times r_n$）<br><br>
新生代：<br>
标普 <strong style="color:var(--accent-gold);">65%</strong> + 美债 <strong style="color:var(--accent-gold);">35%</strong><br><br>
重复直至收敛（≤30次）
</div>
</div>

<div class="info" style="margin-top:14px; font-size:0.86em;">
💡 每次迭代，GA <strong>不依赖梯度信息</strong>，通过种群进化在高维权重空间中搜索；多状态情景树确保适应度函数充分考虑了"未来不确定性"。
</div>

---

## Slide 5 · 实证结果：预防效应 (Precautionary Effect)

<div class="cols">
<div class="col-l" style="width:52%;">

**Table II · 样本外表现对比（MSCI 8国，1975.01–2004.12）**

<table>
<thead>
<tr><th style="text-align:left;">策略</th><th>月均收益<br><em style="font-weight:400;font-size:0.9em;">(×10⁻²)</em></th><th>波动率<br><em style="font-weight:400;font-size:0.9em;">(×10⁻²)</em></th><th>Sharpe<br>Ratio</th></tr>
</thead>
<tbody>
<tr><td>均值方差 (MV)</td><td>0.5238</td><td>4.3561</td><td>0.1435</td></tr>
<tr><td>贝叶斯方法</td><td>0.5122</td><td>4.3359</td><td>0.1428</td></tr>
<tr><td>GA 单状态</td><td>0.5847</td><td>3.9836</td><td>0.1632</td></tr>
<tr class="best"><td>GA 多状态 ⭐</td><td><strong>0.5936</strong></td><td><strong>3.6589</strong></td><td><strong>0.1816</strong></td></tr>
</tbody>
</table>

<div style="font-size:0.82em; color:var(--grey-mid); margin-top:6px;">
数据来源：Yang (2006) Table II；25 次重复实验取均值。
</div>

<div class="warn" style="margin-top:12px; font-size:0.86em;">
<strong>关键结论：</strong> Multi-state GA Sharpe 0.1816 &gt; Single-state GA 0.1632 &gt; MV 0.1435<br>
纳入越多不确定性 → 收益更高、波动更低。
</div>

</div>
<div class="col-r" style="width:48%; padding-left:10px;">

**Figure 4 · 美股权重时序（示意，1975–2004）**

<div style="background:var(--grey-light); border-radius:8px; padding:14px; height:195px; position:relative; overflow:hidden;">
<svg viewBox="0 0 320 160" style="width:100%; height:100%;" xmlns="http://www.w3.org/2000/svg">
  <!-- axes -->
  <line x1="30" y1="10" x2="30" y2="140" stroke="#555" stroke-width="1.5"/>
  <line x1="30" y1="140" x2="310" y2="140" stroke="#555" stroke-width="1.5"/>
  <text x="15" y="75" fill="#555" font-size="9" transform="rotate(-90,15,75)" text-anchor="middle">US Weight (%)</text>
  <text x="170" y="155" fill="#555" font-size="9" text-anchor="middle">1975 → 2004</text>
  <!-- MV line (jagged, extreme) -->
  <polyline points="30,50 60,20 90,110 120,15 150,120 180,25 210,115 240,18 270,105 300,22" fill="none" stroke="#8b1a1a" stroke-width="2" stroke-dasharray="5,3"/>
  <!-- GA single line -->
  <polyline points="30,65 60,50 90,80 120,45 150,85 180,55 210,78 240,48 270,82 300,58" fill="none" stroke="#2c4a7c" stroke-width="1.8" stroke-dasharray="8,3"/>
  <!-- GA multi line (smoothest) -->
  <polyline points="30,72 60,65 90,75 120,62 150,73 180,67 210,72 240,64 270,71 300,68" fill="none" stroke="#1a2a4a" stroke-width="2.2"/>
  <!-- Ellipse highlight on MV spikes -->
  <ellipse cx="165" cy="70" rx="90" ry="62" fill="rgba(139,26,26,0.08)" stroke="#8b1a1a" stroke-width="1.5" stroke-dasharray="4,3"/>
  <!-- Legend -->
  <line x1="35" y1="170" x2="60" y2="170" stroke="#8b1a1a" stroke-width="2" stroke-dasharray="5,3"/>
  <text x="63" y="174" fill="#555" font-size="8">MV (极端震荡)</text>
  <line x1="125" y1="170" x2="150" y2="170" stroke="#2c4a7c" stroke-width="1.8" stroke-dasharray="8,3"/>
  <text x="153" y="174" fill="#555" font-size="8">GA 单状态</text>
  <line x1="210" y1="170" x2="235" y2="170" stroke="#1a2a4a" stroke-width="2.2"/>
  <text x="238" y="174" fill="#555" font-size="8">GA 多状态</text>
</svg>
</div>

<div class="info" style="margin-top:10px; font-size:0.85em;">
📊 <strong>预防效应 (Precautionary Effect)</strong><br>
纳入未来不确定性后，权重极值显著减少、时序更平滑——这正是论文最核心的理论发现。
</div>

</div>
</div>

---

<!-- _class: divider -->

<div class="part-num">Ⅱ</div>

# Part II · 批判与前沿拓展

## 局限性分析 · DRO 范式 · 算法解耦 · 跨时代对比

---

## Slide 6 · 批判与反思：2006 年框架在今天有何局限？

<div style="background:var(--red); color:white; text-align:center; padding:10px 0; border-radius:6px; font-size:1.05em; font-weight:700; margin-bottom:16px; letter-spacing:0.04em;">
Why is this framework flawed today?
</div>

<div style="display:flex; gap:18px;">
<div class="lim-card">
<span class="lim-title">① 连续空间搜索低效</span>
GA 的盲目交叉在 $\sum_i w_i = 1$ 的<strong>连续单纯形</strong>中极易陷入局部最优。<br><br>
在此类凸约束空间内，现代<strong>内点法</strong>或二次规划求解器（Gurobi/CPLEX）可在毫秒级给出精确全局最优，远优于 GA 的黑盒搜索。<br><br>
<em>→ GA 的优势在组合离散优化，非连续权重分配。</em>
</div>
<div class="lim-card">
<span class="lim-title">② 维数灾难 (Curse of Dimensionality)</span>
倒推法极耗算力。情景树节点数

$$N = S^T$$

以 8 资产、5 状态、10 期为例：$5^{10} \approx 10^7$ 个节点——计算量呈<strong>指数爆炸</strong>，难以向更多资产/更长周期扩展。<br><br>
<em>→ 方法的可扩展性受到严格限制。</em>
</div>
<div class="lim-card">
<span class="lim-title" style="color:#7a0000;">③ 预测悖论（引出下页）</span>
论文初衷是解决<strong>收益率 $\mu$ 估计不准</strong>的问题。<br><br>
但情景树的计算极度依赖<strong>状态概率 $\pi^s$ 的精准输入</strong>。<br><br>
用一组"<span style="color:var(--red);">必然含误差的概率</span>"去计算期望效用，依然无法消除 Knightian 不确定性，从根源上仍是一个<strong>点估计期望</strong>框架。<br><br>
<em>→ 这正是 DRO 要解决的核心矛盾。</em>
</div>
</div>

---

## Slide 7 · 前沿拓展：分布鲁棒优化 (DRO) 的范式重构

<div class="cols">
<div class="col-l" style="width:36%; background:var(--grey-light); padding:16px 18px; border-radius:8px; border-top:4px solid #999;">

<div style="font-weight:700; color:#666; margin-bottom:10px;">❌ 旧范式：随机规划 (SP)</div>

$$\max_w \sum_s \hat{\pi}_s \cdot U(w, s)$$

<div style="font-size:0.86em; margin-top:10px; color:#555;">
<strong>核心假设：</strong> 历史概率 $\hat{\pi}$ <em>绝对正确</em><br><br>
<strong>致命缺陷：</strong> 一旦未来真实分布偏离 $\hat{\pi}$，策略将面临灾难性回撤。<br><br>
→ 用<span style="color:var(--red); font-weight:bold;">错误的确定性</span>换取虚假的最优解。
</div>

</div>
<div class="col-r" style="width:64%; padding-left:8px;">

<div style="font-weight:700; color:var(--navy); margin-bottom:8px; font-size:1.05em;">✅ 新范式：分布鲁棒优化 (DRO) · Min-Max 底线思维</div>

<div class="dro-box">

$$\max_w \Bigg[ \underbrace{\min_{\pi \in \mathcal{P}}}_{\text{恶魔选最坏分布}} \sum_s \pi_s \cdot U(w, s) \Bigg]$$

<div class="dro-note">
构建以 $\hat{\pi}$ 为中心、半径 $\varepsilon$ 的<strong>模糊集</strong> $\mathcal{P}$（Ambiguity Set）<br>
→ 在 $\mathcal{P}$ 内所有可能分布中找<strong>最坏情景</strong>，再对其最优化。<br>
<strong style="color:var(--accent-gold);">放弃精准预测，划定博弈边界。寻找在最恶劣概率分布下，表现最好的抗压组合。</strong>
</div>
</div>

<div style="margin-top:12px; display:flex; gap:16px;">
<div style="flex:1; background:var(--blue-light); border-radius:8px; padding:12px; font-size:0.83em;">
🎯 <strong>靶心图理解：</strong><br>
靶心 = $\hat{\pi}$（历史估计）<br>
大圆圈 = 模糊集 $\mathcal{P}$（允许偏差范围）<br>
DRO 在整个圆内找最优
</div>
<div style="flex:1; background:#f0fff4; border-radius:8px; padding:12px; font-size:0.83em;">
📐 <strong>数学保证：</strong><br>
DRO 的"预防效应"不是实验现象，而是<strong>有严格数学证明</strong>的鲁棒性保障，对任意 $\pi \in \mathcal{P}$ 均成立。
</div>
</div>

</div>
</div>

---

## Slide 8 · 算法解耦：双层嵌套架构取代 GA 黑盒搜索

<div style="font-size:0.88em; color:var(--grey-mid); text-align:center; margin-bottom:14px; font-style:italic;">
DRO 不仅在逻辑上更严密，在工程实现上也极其优美——能够完美替代 GA 的笨重求解。
</div>

<div style="display:flex; gap:24px; align-items:center;">

<div class="sys-box sys-outer" style="flex:1;">
<span class="sys-title" style="color:var(--navy);">🔵 Outer Loop · 投资组合搜索</span>
<strong>算法：</strong> 粒子群 (PSO) 或梯度下降<br><br>
① 生成权重候选 $w^{(k)}$<br>
② 向内层查询：最坏效用是多少？<br>
③ 接收底线效用值作为 Fitness<br>
④ 根据 Fitness 更新 $w$，进行下一轮<br><br>
<em style="font-size:0.85em; color:#555;">→ 无需黑盒 GA 盲目搜索；梯度信息可直接利用。</em>
</div>

<div style="font-size:2em; color:var(--navy-light); flex-shrink:0;">⇄</div>

<div class="sys-box sys-inner" style="flex:1;">
<span class="sys-title" style="color:var(--red);">🔴 Inner Loop · 市场恶魔压测【核心降维点】</span>
<strong>输入：</strong> 固定权重 $w^{(k)}$<br><br>
此时 $U(w^{(k)}, s)$ 为<strong>常数</strong>！<br>
寻找最坏 $\pi$ 退化为：

$$\min_{\pi \in \mathcal{P}} \sum_s \pi_s \cdot c_s \quad \Longrightarrow \quad \textbf{线性规划 (LP)}$$

→ 调用 Gurobi / CPLEX，<strong>毫秒级</strong>精确求解<br><br>
<em style="font-size:0.85em;">→ 彻底规避 GA 的"黑盒迭代评估"。</em>
</div>

</div>

<div style="background:var(--navy); color:white; border-radius:8px; padding:12px 20px; text-align:center; margin-top:14px; font-size:0.9em;">
🏆 <strong>双赢结论：</strong> 规避 GA 黑盒计算 &nbsp;→&nbsp; <strong>计算速度</strong>（LP 毫秒级 vs GA 数分钟）&nbsp;+&nbsp; <strong>解的精确度</strong>（凸优化全局最优 vs GA 局部收敛）同步提升。
</div>

---

## Slide 9 · 总结：跨时代框架对比

<table class="sum-table" style="margin-top:4px;">
<thead>
<tr>
<th style="text-align:left; width:22%;">评价维度</th>
<th style="width:39%;">Yang (2006) · 传统框架</th>
<th style="width:39%;">现代 DRO 拓展架构</th>
</tr>
</thead>
<tbody>
<tr>
<td><strong>不确定性假设</strong></td>
<td>概率 $\hat{\pi}$ 视为<em>已知精确量</em>（点估计期望）</td>
<td>概率 $\pi$ 仅知属于模糊集 $\mathcal{P}$（承认误差范围）</td>
</tr>
<tr>
<td><strong>优化目标</strong></td>
<td>$\max_w \sum_s \hat{\pi}_s U(w,s)$<br>单一点估计最大化</td>
<td>$\max_w \min_{\pi\in\mathcal{P}} \sum_s \pi_s U(w,s)$<br>最坏情景下的最大化</td>
</tr>
<tr>
<td><strong>求解方式</strong></td>
<td>遗传算法黑盒搜索<br>（收敛慢，易局部最优）</td>
<td>外层启发式 + 内层 LP<br>（凸优化，毫秒级精确求解）</td>
</tr>
<tr>
<td><strong>扩展性</strong></td>
<td>受限于情景树指数爆炸 $N=S^T$</td>
<td>LP 规模随资产数线性增长，可扩展</td>
</tr>
<tr>
<td><strong>"预防效应"来源</strong></td>
<td>实验观察到的现象</td>
<td>数学定理给出的<strong>严格保证</strong></td>
</tr>
</tbody>
</table>

<div style="background:var(--navy); color:white; border-radius:8px; padding:14px 24px; text-align:center; margin-top:16px; font-size:1.0em; line-height:1.7;">
Yang (2006) 敏锐地识别了 MV 模型的估计风险痛点，并以 GA + 情景树实现了动态多期优化的先驱探索。<br>
站在今天，用 <strong style="color:var(--accent-gold);">分布鲁棒优化 (DRO)</strong> 取代点估计期望，用 <strong style="color:var(--accent-gold);">内外层 LP 嵌套</strong>取代 GA 黑盒搜索，<br>
从数学底层<strong>包容风险</strong>，而非试图精准<strong>预测风险</strong>。
</div>

---

<!-- _class: final -->

# Q & A

感谢聆听！

<p>Yang, X. (2006). Improving Portfolio Efficiency: A Genetic Algorithm Approach.</p>
<p><em>Computational Economics</em>, 28, 1–14.</p>

<p style="margin-top:20px; font-size:0.85em; color:#8ab0e0;">
汇报人：[姓名] &nbsp;·&nbsp; 课程：系统建模 &nbsp;·&nbsp; 2026
</p>
