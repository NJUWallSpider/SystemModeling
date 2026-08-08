



能，而且我觉得现在最该做的不是再往里面塞一个 HMM、Transformer 或者更花哨的 DRO。你这份作业已经“东西很多”了，真正限制档次的是：**理论主线还没有完全立起来，实验对照里有几个混杂因素，而且有几处数学/金融定义上的硬伤。**

原论文确实有点“2006 年计算经济学风格”：把 GA 当成主要贡献，但对为什么这个问题需要 GA、状态到底怎么生成、动态性到底如何实现，说得并不算严密。原文明确把 expected log utility 当 fitness，用 roulette-wheel selection、crossover、mutation 求解；30 代、40 个 candidate 的设定主要来自几个简单的收敛图，最终结果又取 25 次 GA 运行平均。fileciteturn2file0L12-L70 fileciteturn2file0L227-L236 更要命的是，多状态部分只说每期有不同 scenario、概率用随机过程生成，投资者知道概率但不知道状态，并没有给出一个现代意义上足够可复现的状态生成/转移估计流程。fileciteturn2file0L89-L118

这反而是你的机会。别只是“我用 DRO 比它效果好”，而是可以把整篇作业升级成：

> **重新审视 Yang (2006)：先证明 GA 在其核心优化问题上其实没有必要，再把其模糊的状态概率建模升级为具有统计意义的 distributionally robust formulation。**

这个故事一下就从“大作业改算法”变成了有点小论文味道的工作。

### 第一件最值得做的事：正式证明“GA 根本没必要”

你现在已经有 MS-Convex，但只是把它作为一个实验 baseline，说“凸优化比 GA 快”。fileciteturn2file1L323-L341 这太可惜了。它应该上升成全文第一个理论命题。

对于你目前重构的 nominal multi-state model，

\[
F(w)=\sum_{s=1}^S\hat\pi_s
\log(1+r_s^\top w),
\qquad
w\in\Delta
\]

其中

\[
\Delta=\{w\ge 0:\mathbf 1^\top w=1\}.
\]

直接计算 Hessian：

\[
\nabla^2 F(w)
=
-\sum_{s=1}^S
\frac{\hat\pi_s\,r_s r_s^\top}
{(1+r_s^\top w)^2}
\preceq 0.
\]

所以 \(F(w)\) 是 concave 的。在保证 \(1+r_s^\top w>0\) 的可行域上，

\[
\max_{w\in\Delta}F(w)
\]

本身就是标准 convex optimization problem。

这意味着你可以写一个很干净的 Proposition：

> **Proposition 1.** 对固定状态收益 \(r_s\) 和状态概率 \(\hat\pi_s\)，Yang 型多状态对数效用投资组合问题是一个凸优化问题。任何满足 KKT 条件的解都是全局最优解；因此，对该模型使用遗传算法并非求解非凸性的需要。

这比“CVXPY 比 GA 快 27 倍”有力得多。原论文实际上就是用 GA 最大化 expected log utility。fileciteturn2file0L14-L50

甚至还能进一步给严格凹条件：如果这些 \(r_s\) 在 simplex 的切空间

\[
T=\{d:\mathbf 1^\top d=0\}
\]

上能够张成整个 \(T\)，且相应状态概率为正，则

\[
d^\top\nabla^2F(w)d<0,\qquad d\neq0,\ d\in T,
\]

于是最优解唯一。

这一下，你的 MS-Convex 就不再是“我随便加了一个 CVXPY baseline”，而是：

> **对 Yang 模型优化结构本身的理论纠正。**

这个味道完全不一样。

---

### 第二件事：你现在的实验里有几个必须先修的 fairness 问题

这里比再加新算法重要得多。

你目前 MS-GA 和 MS-Convex **并没有严格控制变量**。报告明确说凸优化模型用了 \(\gamma=0.01\) 的 L2 正则，而后面又解释 MS-GA 优于 MS-Convex，是因为 GA 没有 L2 正则。fileciteturn2file1L335-L341 fileciteturn2file1L401-L405

那你现在其实无法得出：

> “GA vs Convex solver 谁更好”。

因为比较的是：

\[
\text{GA + objective A}
\quad\text{vs}\quad
\text{Convex + objective A + regularization}.
\]

人类实验设计最常见的传统艺能，两个变量一起改，然后认真分析究竟是谁起作用。

建议把方法重新拆成一个 **ablation chain**：

| 模型 | 状态 | Objective | 正则 | Solver | 回答的问题 |
|---|---|---|---|---|---|
| Yang-GA | K-Means | nominal log utility | 无 | GA | 原始方法 |
| Yang-Exact | 相同 | **完全相同** | 无 | Convex | GA 是否有必要 |
| Reg-Exact | 相同 | nominal | 有 | Convex | 正则化有什么作用 |
| DRO-Exact | 相同 | robust | **同样的正则** | Convex | DRO 本身贡献多少 |

于是：

\[
\text{Yang-GA vs Yang-Exact}
\]

只测试 solver；

\[
\text{Yang-Exact vs Reg-Exact}
\]

只测试 regularization；

\[
\text{Reg-Exact vs DRO-Exact}
\]

只测试 distributional robustness。

这会让实验严谨程度直接上一档。

还有一个更大的问题需要你马上检查：**MV 是否和其他方法使用完全一致的 feasible set。**

你的 DRO 明确要求

\[
w_i\ge0,\qquad \mathbf1^\top w=1,
\]

但当前 MV 的 turnover 达到 **3.885**，甚至某个月达到 **15.25**。fileciteturn2file1L363-L369 fileciteturn2file1L499-L507

如果采用标准 long-only fully-invested portfolio，定义 turnover 为

\[
\frac12\|w_t-\tilde w_{t-1}\|_1,
\]

它应该位于 \([0,1]\)。15.25 这种数字几乎是在举牌子告诉老师：“这里有 leverage/shorting 或 turnover 定义不一致。”

如果 MV 是 unconstrained analytic Markowitz，而 DRO/GA 是 long-only simplex，那 MV 被打成 -99% drawdown 并不能证明 DRO 高明，只能证明你给拳击手和散打选手制定了两套规则。

最干净的办法是：

- 主实验：**所有模型 long-only + fully invested**
- 附加实验：保留 original unconstrained MV，作为“原始文献设定”

这样既忠于原文，又公平。

---

### 第三件事：你的 DRO 理论还可以再严谨很多，而且并不需要变复杂

当前这部分其实已经挺好，但几句话需要修改。你的 ambiguity set 是

\[
\mathcal P=
\left\{
\pi:
\mathbf1^\top\pi=1,\,
l_s\le\pi_s\le u_s
\right\},
\]

然后对内层 LP 做强对偶。fileciteturn2file1L296-L317

这里不要泛泛写“根据 Slater 条件”。内层就是 LP，最简洁的论述应该是：

> 若
> \[
> \sum_s l_s\le1\le\sum_su_s,
> \]
> 则 \(\mathcal P\neq\varnothing\)。同时 \(\mathcal P\) 是有界多面体，因此内层 LP 可行且最优值有限，由线性规划强对偶定理，primal 与 dual 最优值相等。

比“Slater + 强对偶”准确得多。

然后再给第二个 Proposition：

\[
G(w)=
\min_{\pi\in\mathcal P}
\sum_s\pi_s\log(1+r_s^\top w).
\]

对于任意固定 \(\pi\)，右边关于 \(w\) 是 concave；而一族 concave function 的逐点下确界仍然 concave，因此 \(G(w)\) concave。

于是：

> **Proposition 2.** Yang nominal model 和本文 DRO extension 均属于全局可解的凸优化问题，后者可以通过 LP strong duality 精确转化为单层锥优化。

这两条命题已经足够撑起一个很漂亮的理论 section。

还有一个非常漂亮的小结果可以加：

给定 \(w\)，令

\[
q_s=\log(1+r_s^\top w).
\]

内层 adversary 的本质就是：

> **把允许移动的概率质量尽量从高 \(q_s\) 状态搬到低 \(q_s\) 状态。**

对于 box ambiguity set，甚至可以排序 \(q_s\)，从 \(p=l\) 开始，把剩余的

\[
1-\sum_s l_s
\]

依次填给效用最低的状态，直到达到各自 \(u_s\)。

你可以专门画一张图：

**Empirical probability vs Worst-case probability**

选 2008、2020 和普通时期各一个 rolling window，展示 DRO 到底把概率质量搬去了哪里。

这个图比十张累计净值图都更能解释：

> **为什么 DRO 有效。**

---

### 第四件事：现在的 \(\epsilon=0.05\) 有一个比较严重的数据窥探问题

你现在先设 \(\epsilon=0.05\)，然后拿整个样本外区间扫

\[
\epsilon\in[0,0.2]
\]

又发现 0.04–0.06 最好，于是说“验证了 \(\epsilon=0.05\) 的合理性”。fileciteturn2file1L470-L487

这在金融回测里很容易被老师抓住：

> 你用了 test performance 来证明 hyperparameter 选得好。

最好的升级办法甚至不用换 ambiguity set。

你现在每个 rolling window 中有 \(m=60\) 个样本，K-Means 后得到状态计数

\[
n_1,\dots,n_S.
\]

直接给每个状态概率构造一个统计置信区间

\[
[l_s,u_s],
\]

比如 Wilson / Clopper-Pearson interval，再做 simultaneous correction，然后定义

\[
\mathcal P_t
=
\{\pi:\mathbf1^\top\pi=1,l_{s,t}\le\pi_s\le u_{s,t}\}.
\]

于是原来的：

> “我觉得 \(\epsilon=0.05\) 不错”

变成：

> “ambiguity set 是由有限样本状态概率估计误差的 95% confidence region 自动产生的。”

而且**你的强对偶 formulation 完全不用改**。

这是我认为整个作业最划算的升级之一。

---

然后是金融实验上的几个硬修正。

你现在写 L2 正则带来了低 turnover。fileciteturn2file1L433-L436 严格地说不对。类似

\[
-\gamma\left\|w-\frac1N\mathbf1\right\|_2^2
\]

主要惩罚的是**横截面上的集中度**，并不直接惩罚 \(w_t\) 和 \(w_{t-1}\) 的变化。

如果你真的关心交易成本，更漂亮的模型是直接加入

\[
-\kappa\|w-\tilde w_{t-1}\|_1,
\]

其中 \(\tilde w_{t-1}\) 是上一期资产收益发生之后、再平衡之前的 portfolio weight。

完整模型变成：

\[
\max_{w\in\Delta}
\min_{\pi\in\mathcal P_t}
\sum_s\pi_s\log(1+r_s^\top w)
-\kappa\|w-\tilde w_{t-1}\|_1
-\frac{\gamma}{2}
\left\|w-\frac1N\mathbf1\right\|_2^2.
\]

它**仍然是 convex optimization**。

这就非常漂亮了：

- DRO 控制 estimation risk；
- L2 控制 concentration；
- L1 turnover penalty 控制 transaction cost；
- exact solver 保证全局求解。

四个东西各司其职，不再让一个 L2 正则承担宇宙万物的解释责任。

另外，你现在出现了 **MV 最终 wealth = -0.015**，同时又说累计净值采用对数坐标。fileciteturn2file1L489-L507 这个必须修。负 wealth 本身不能画在 log scale，而且 self-financing portfolio 一旦财富跌到非正，后续的“百分比收益复利”也失去通常意义。这几乎肯定和前面的杠杆/turnover 问题属于同一根病灶。

---

最后，我会再加一个真正符合金融论文习惯的东西：**统计显著性，而不是只比 Sharpe 小数点。**

你现在用了“显著高于”“显著受损”这样的词，但没有统计检验。fileciteturn2file1L263-L266

最简单、最稳妥的是对 369 个同步 out-of-sample monthly returns 做 **paired block bootstrap**：

每次保持各方法同一个时间块一起重采样，计算

\[
\Delta SR
=
SR_{\mathrm{DRO}}
-
SR_{\mathrm{baseline}}.
\]

重复比如 5,000 次，报告：

\[
\widehat{\Delta SR},
\qquad
95\%\text{ bootstrap CI}.
\]

然后你才能写：

> DRO-Dual improves the Sharpe ratio by 0.027, with a 95% confidence interval of ...

如果区间过 0，就老实写“higher in our sample”，不要写 statistically significant。金融数据最喜欢教人谦虚，通常方式比较粗暴。

---

这样整理之后，我建议整篇论文的核心研究问题干脆变成四个：

**RQ1：Yang (2006) 中遗传算法是否真的必要？**
理论和实验答案：固定情景下 log-utility problem 本身是 convex；GA 是不必要的 heuristic。

**RQ2：多状态建模本身是否有价值？**
Single-state exact vs multi-state exact，固定 solver 和 regularization。

**RQ3：状态概率的 estimation risk 是否值得显式建模？**
Nominal multi-state vs DRO multi-state，其他完全相同。

**RQ4：优势能否在交易成本、参数扰动和统计不确定性下保持？**
transaction-cost-aware optimization + block bootstrap + ambiguity calibration。

这样逻辑就是：

\[
\boxed{
\text{Reproduce}
\rightarrow
\text{Diagnose}
\rightarrow
\text{Exact reformulation}
\rightarrow
\text{DRO extension}
\rightarrow
\text{Statistical validation}
}
\]

而不是现在略有一点：

\[
\text{复现}
\rightarrow
\text{KMeans}
\rightarrow
\text{DRO}
\rightarrow
\text{五个模型狠狠干一架}
\rightarrow
11/11 PASS.
\]

顺便说一句，**“11/11 全通过”这一节建议直接删掉**。fileciteturn2file1L509-L527 这很像代码单元测试，不像科研实验，而且容易给人一种“先规定我要赢什么，然后庆祝自己全赢了”的感觉。换成 ablation + confidence intervals，学术气质会好很多。

如果时间有限，我会按这个优先级做：

1. **统一所有模型约束、objective 和 turnover 定义，修掉负 wealth**
2. **加入“Yang 模型凹性 + GA unnecessary”的 Proposition**
3. **做 solver / regularization / DRO 三层 ablation**
4. **把固定 \(\epsilon=0.05\) 改成统计校准的 ambiguity interval**
5. **做 paired block bootstrap**
6. 有余力再把 K-Means 升级成 **state transition model**

最后那个也很有意思。原文号称 state-dependent dynamic model，但状态概率实际上描述得相当含糊。fileciteturn2file0L99-L118 你可以用 K-Means 定义 regime，再由历史 state sequence 估计 Markov transition matrix

\[
P_{ij}
=
\Pr(z_{t+1}=j\mid z_t=i),
\]

然后只对当前状态对应的 transition row 做 DRO。这才真正有点：

\[
\text{current regime}
\rightarrow
\text{uncertain next-state distribution}
\rightarrow
\text{robust allocation}
\]

的味道。不过这个属于锦上添花。**前五项做好，我认为已经足够把目前这份“内容丰富的课程报告”升级成一篇结构相当正规的 computational finance mini-paper。** 尤其是“GA unnecessary because the underlying problem is convex”这一刀，砍在原论文真正的软肋上，比再加三个新模型漂亮得多。