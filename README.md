# 定格摄影续拍工作台

## 本机运行

使用 Python 3.11 与标准库。在项目根目录执行。

```sh
PYTHONPATH=src python3 -m unittest discover -s tests
PYTHONPATH=src python3 -m turntable --journal :memory: demo
PYTHONPATH=src python3 -m turntable --journal :memory: resume
PYTHONPATH=src python3 -m turntable bench --count 1024
PYTHONPATH=src python3 -m turntable fuzz --count 127 --trials 15
```

`demo` 解析扫描、核准偏移、输出控制带、运行模拟工位并读回第 20 帧曝光账。`resume` 走完整续拍链：把重叠/不等长扫描窗口归约成可复核证据，对比两轮定位带（编码位置 3 与 5），重切分复核并列与相位，再编译并执行第 21 帧带子，读回监看黑屏、反转回差两种处置、重启重试和曝光账。使用 `--journal take.json` 将设备参考、扫描、拍摄计划和已曝光帧保存到本地。

## 操作入口

`call /routes` 查看操作。`serve` 通过 HTTP 提供同样的接口。已登记 `spinner` 参考后，`load-scan spinner reference-pass sample_data/reference-scan.csv` 可导入标准输入格式。控制带协议和恢复顺序见 `docs/SPEC.md`。

## 可选容器部署

`docker compose up -d --build` 启动工作台，访问宿主 `127.0.0.1:18690`。`reel-journal` 卷保存本地台账和文件锁。停止用 `docker compose down`。
