# 编码器、光学观测和续拍带格式

每圈有 `steps` 个离散编码刻度。参考移位使用 `(tick-offset) % steps`，摄影编排角到编码刻度使用 `(angle+offset) % steps`。每条光学读数含 `observation`、`band`、`tick`、`signal`、`weight`。强度和权重都是整数，零权重指阴影或该通道读数未被采纳。观测摘要按通道和刻度分开记录。

`GET /healthz` 查看工作台状态，`GET /routes` 列出入口。其他入口以 POST JSON 执行，等价于 `call` 所用的工作台操作。

| 操作 | 主要参数 | 结果 |
|---|---|---|
| `/dial/install` | `key`, `steps`, `bands` | 保存全圈参考 |
| `/scan/deposit` | `name`, `dial`, `rows` | 保存扫描和输入摘要 |
| `/scan/deposit-windows` | `name`, `dial`, `windows` | 归约重叠/不等长窗口后保存同一套规范扫描 |
| `/scan/reduce` | `dial`, `windows` | 无状态复核窗口归约、覆盖和重复观察，不落库 |
| `/phase/loss` | `name` | 候选误差向量、每带支持和并列候选 |
| `/phase/review` | `name`, `scan`, `offset`, `operator` | 将相位和证据供摄影端采纳 |
| `/rig/register` | `name`, `dial`, `restrictions`, `stabilize`, `blackout`, `reverse` | 登记布景限制和轴反向时的回差稳定拍数 |
| `/reel/start` | `name`, `rig`, `tick`, `frame`, `direction`, `light` | 从上一帧和设备姿态开始 |
| `/tape/compile` | `name`, `reel`, `phase`, `angle`, `frame` | 按现有转轴方向规则生成下一帧的带子 |
| `/tape/download` | `name` | 获取 CSV、完整摘要、相位带警告 |
| `/tape/execute` | `name`, `digest` | 运行模拟工位并写实际曝光记录 |
| `/reel/ledger` | `name`, `after` | 读取指定帧后的曝光账 |

窗口是扫描分片，每个窗口含 `window` 与 `rows`。归约按参考盘固定周期和带身份工作：同一观察身份的完全重复只保留一份并记入 `repeated_observations`，同身份内容冲突直接拒绝；零权重保留观察身份但不进入任何带的有效覆盖。归约是行内容的纯函数，因此窗口重切分、乱序或随相邻窗口重送，规范观察集、有效覆盖、候选损失和并列关系完全一致。只有周期条纹、缺少独立定位带证据时，`/phase/loss` 返回多个并列候选且 `chosen` 为空，`/phase/review` 拒绝把并列成员核准成绝对相位。

CSV 列为 `command,tick,value`。`move` 使轴沿 `value` 指定的正负方向前进一格，`hold` 等待 `value` 个控制拍，`light` 令光源关闭或开启，`expose` 用 `value` 标识帧号。固定姿态动作必须匹配当前刻度。当前监看过台问题记入 `incidents` 供操作员读回。模拟器拒绝重复帧、未稳定即曝光、光源关闭时曝光和非相邻脉冲。

编译出的带子本身必须兑现装置约束，而不是只给警告：进入受保护刻度前先下发 `light,0`，离开保护区后、`expose` 之前恢复 `light,1`；方向反转时在目标刻度补齐 `stabilize` 个 `hold` 回差拍，未稳定不得曝光。允许的现场处置有两种——`blackout`（保持最短行程，穿越保护区期间中断监看）与 `reverse`（监看全程保持，走较长反向路径并支付回差拍）；编译按最短可行行程选择，两种处置都被布景禁止时拒绝编译。`/tape/execute` 在发现任何 `incidents` 或曝光时监看未恢复时拒绝入账；带子按摘要幂等，服务重启或重试只返回已存执行结果，同一帧只曝光一次。
