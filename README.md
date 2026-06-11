# 楼宇能耗巡检助手

供学校或园区能源管理员在电脑上批量检查多栋楼用电数据的命令行工具。

## 功能特性

工具提供 **7 组命令**：

| 命令 | 功能说明 |
|------|----------|
| `import` | 导入电表读数、房间清单和电价文件 |
| `check` | 校验缺失、重复、突增和反向读数 |
| `rank` | 按楼栋、楼层、用途统计能耗排名 |
| `peak` | 分析峰谷负荷、最大需量和可错峰时段 |
| `compare` | 对比上周、去年同期和同类房间 |
| `suggest` | 输出空调、照明、实验设备的节能建议 |
| `report` | 生成巡检摘要、异常明细、整改清单和通知文本 |

所有命令均支持按 **日期、楼栋、阈值** 参数筛选。

## 安装

```bash
pip install -r requirements.txt
```

## 快速开始

### 1. 导入数据

```bash
# 导入房间清单
python main.py import rooms data/rooms.csv

# 导入电价文件
python main.py import prices data/prices.csv

# 导入电表读数
python main.py import meters data/meter_readings.csv
```

### 2. 数据校验

```bash
# 运行数据校验
python main.py check run --start-date 2025-06-01 --end-date 2025-06-30

# 保存异常并筛选高优先级
python main.py check run --severity 高 --save

# 查看异常列表
python main.py check list --severity 高

# 查看异常统计摘要
python main.py check summary
```

### 3. 能耗排名

```bash
# 按楼栋排名
python main.py rank building --start-date 2025-06-01 --end-date 2025-06-30

# 按楼层排名
python main.py rank floor --building 教学楼A

# 按用途排名
python main.py rank usage

# 按房间排名（按单位面积）
python main.py rank room --by-area --top 10

# 所有维度排名
python main.py rank all --top 5
```

### 4. 峰谷分析

```bash
# 分析峰谷负荷
python main.py peak analyze --start-date 2025-06-01 --end-date 2025-06-07

# 分析最大需量
python main.py peak demand --threshold 100

# 分析可错峰时段
python main.py peak shiftable --min-saving 20
```

### 5. 同比环比对比

```bash
# 按楼栋对比
python main.py compare building --threshold 10

# 按房间对比（变化最大的前20个）
python main.py compare room --top 20 --threshold 5

# 所有维度对比
python main.py compare all
```

### 6. 节能建议

```bash
# 生成所有节能建议
python main.py suggest generate

# 按类别查看建议
python main.py suggest category --category 空调

# 高优先级建议
python main.py suggest generate --priority 高 --min-saving 100

# 查看建议汇总
python main.py suggest summary
```

### 7. 生成报告

```bash
# 生成完整报告（TXT格式）
python main.py report generate --output report.txt

# 生成Markdown格式报告
python main.py report generate --format md --output report.md

# 生成巡检摘要
python main.py report summary

# 生成异常明细
python main.py report anomalies --output anomalies.txt

# 生成整改清单
python main.py report rectification --priority 高 --output rectification.txt

# 生成通知文本
python main.py report notification --recipient 各部门负责人 --output notification.txt
```

## 数据文件格式

### 1. 房间清单 (rooms.csv)

| 列名 | 说明 | 必填 |
|------|------|------|
| 房间号 | 房间编号 | 是 |
| 楼栋 | 楼栋名称 | 是 |
| 楼层 | 楼层号 | 是 |
| 面积 | 建筑面积(㎡) | 否 |
| 用途 | 房间用途（教室/实验室/办公室等） | 是 |
| 容量 | 可容纳人数 | 否 |

### 2. 电价文件 (prices.csv)

| 列名 | 说明 | 必填 |
|------|------|------|
| 时段 | 峰谷时段（尖峰/高峰/平段/谷段） | 是 |
| 开始时间 | 开始时间(HH:MM) | 是 |
| 结束时间 | 结束时间(HH:MM) | 是 |
| 电价 | 电价(元/kWh) | 是 |
| 季节 | 适用季节 | 否 |

### 3. 电表读数 (meter_readings.csv)

| 列名 | 说明 | 必填 |
|------|------|------|
| 电表编号 | 电表唯一标识 | 是 |
| 房间号 | 房间编号 | 是 |
| 楼栋 | 楼栋名称 | 是 |
| 抄表日期 | 日期(YYYY-MM-DD) | 是 |
| 抄表时间 | 时间(HH:MM) | 是 |
| 读数 | 电表读数(kWh) | 是 |
| 设备类型 | 设备类别 | 否 |

## 常用筛选参数

所有分析命令支持以下筛选参数：

| 参数 | 说明 |
|------|------|
| `--start-date` | 开始日期 (YYYY-MM-DD) |
| `--end-date` | 结束日期 (YYYY-MM-DD) |
| `--building` | 楼栋名称 |
| `--room` | 房间号 |
| `--usage` | 房间用途 |
| `--threshold` | 阈值（根据上下文含义不同） |

## 异常类型说明

| 异常类型 | 严重程度 | 说明 |
|----------|----------|------|
| 缺失读数 | 高 | 电表读数为空 |
| 反向读数 | 高 | 当前读数小于上次读数 |
| 重复记录 | 中 | 同一电表同一时间有多条记录 |
| 突增异常 | 中 | 消费量远超历史均值 |
| 缺失记录 | 低 | 抄表间隔超过预期 |

## 项目结构

```
energy_inspector/
├── cli.py              # 命令行入口
├── core/
│   ├── database.py     # 数据库操作
│   ├── models.py       # 数据模型
│   ├── analyzer.py     # 数据分析
│   └── data_validator.py  # 数据校验
├── commands/
│   ├── import_cmd.py   # 导入命令
│   ├── check_cmd.py    # 校验命令
│   ├── rank_cmd.py     # 排名命令
│   ├── peak_cmd.py     # 峰谷分析命令
│   ├── compare_cmd.py  # 对比命令
│   ├── suggest_cmd.py  # 建议命令
│   └── report_cmd.py   # 报告命令
└── utils/
    └── formatters.py   # 输出格式化
```

## 数据库

数据存储在 SQLite 数据库中，位置：

- Windows: `C:\Users\<用户名>\.energy_inspector\energy.db`
- Linux/Mac: `~/.energy_inspector/energy.db`

## 示例数据

`data/` 目录包含示例数据文件：

- `rooms.csv` - 示例房间清单（7栋楼21个房间）
- `prices.csv` - 示例电价（夏季、冬季、全年三版）
- `meter_readings.csv` - 示例电表读数（30天数据）
- `generate_sample_meters.py` - 电表读数生成脚本

## 许可证

MIT License
