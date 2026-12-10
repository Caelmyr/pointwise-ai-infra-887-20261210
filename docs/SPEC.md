# 编码器、光学观测和续拍带格式

每圈有 `steps` 个离散编码刻度。参考移位使用 `(tick-offset) % steps`，摄影编排角到编码刻度使用 `(angle+offset) % steps`。每条光学读数含 `observation`、`band`、`tick`、`signal`、`weight`。强度和权重都是整数，零权重指阴影或该通道读数未被采纳。观测摘要按通道和刻度分开记录。

`GET /healthz` 查看工作台状态，`GET /routes` 列出入口。其他入口以 POST JSON 执行，等价于 `call` 所用的工作台操作。

| 操作 | 主要参数 | 结果 |
|---|---|---|
| `/dial/install` | `key`, `steps`, `bands` | 保存全圈参考 |
| `/scan/deposit` | `name`, `dial`, `rows` | 保存扫描和输入摘要 |
| `/phase/loss` | `name` | 候选误差向量、每带支持和并列候选 |
| `/phase/review` | `name`, `scan`, `offset`, `operator` | 将相位和证据供摄影端采纳 |
| `/rig/register` | `name`, `dial`, `restrictions`, `stabilize`, `blackout`, `reverse` | 登记布景限制和轴反向时的回差稳定拍数 |
| `/reel/start` | `name`, `rig`, `tick`, `frame`, `direction`, `light` | 从上一帧和设备姿态开始 |
| `/tape/compile` | `name`, `reel`, `phase`, `angle`, `frame` | 按现有转轴方向规则生成下一帧的带子 |
| `/tape/download` | `name` | 获取 CSV、完整摘要、相位带警告 |
| `/tape/execute` | `name`, `digest` | 运行模拟工位并写实际曝光记录 |
| `/reel/ledger` | `name`, `after` | 读取指定帧后的曝光账 |

CSV 列为 `command,tick,value`。`move` 使轴沿 `value` 指定的正负方向前进一格，`hold` 等待 `value` 个控制拍，`light` 令光源关闭或开启，`expose` 用 `value` 标识帧号。固定姿态动作必须匹配当前刻度。当前监看过台问题记入 `incidents` 供操作员读回。模拟器拒绝重复帧、未稳定即曝光、光源关闭时曝光和非相邻脉冲。
