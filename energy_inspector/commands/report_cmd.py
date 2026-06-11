import click
import os
from datetime import datetime
from ..core.database import init_db, execute_query
from ..core.analyzer import get_filtered_data, calculate_ranking, analyze_peak, compare_with_history, generate_suggestions
from ..core.data_validator import validate_meter_readings, check_missing_periods
from ..utils.formatters import print_table, format_kwh, format_yuan, print_severity, print_priority


@click.group(name='report')
def report_cmd():
    """报告命令组 - 生成巡检摘要、异常明细、整改清单和通知文本"""
    init_db()


@report_cmd.command(name='generate')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--building', help='楼栋名称')
@click.option('--output', '-o', type=click.Path(), help='输出报告文件路径')
@click.option('--format', 'fmt', type=click.Choice(['txt', 'md']), default='txt', help='报告格式')
@click.option('--threshold', default=0, type=float, help='能耗异常变化阈值（%），仅显示变化幅度超过此值的异常和重点项')
def report_generate(start_date, end_date, building, output, fmt, threshold):
    """生成完整巡检报告"""
    df = get_filtered_data(start_date, end_date, building=building)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    report = build_report(df, start_date, end_date, building, threshold)
    
    report_text = format_report(report, fmt)
    
    if threshold > 0:
        filter_info = report.get('filter_info', {})
        click.echo(f"\n阈值筛选说明（变化幅度 > {threshold}%）:")
        click.echo(f"  - 异常记录: 原 {filter_info.get('original_anomalies', 0)} 条，筛选后 {filter_info.get('filtered_anomalies', 0)} 条，移除 {filter_info.get('removed_anomalies', 0)} 条")
        click.echo(f"  - 节能建议: 原 {filter_info.get('original_suggestions', 0)} 条，筛选后 {filter_info.get('filtered_suggestions', 0)} 条，移除 {filter_info.get('removed_suggestions', 0)} 条")
        click.echo(f"  - 能耗排名: 原 {filter_info.get('original_rankings', 0)} 条，筛选后 {filter_info.get('filtered_rankings', 0)} 条，移除 {filter_info.get('removed_rankings', 0)} 条")
    
    if output:
        with open(output, 'w', encoding='utf-8') as f:
            f.write(report_text)
        click.echo(f"报告已保存到: {output}")
    else:
        click.echo(report_text)
    
    return report


@report_cmd.command(name='summary')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--building', help='楼栋名称')
def report_summary(start_date, end_date, building):
    """生成巡检摘要"""
    df = get_filtered_data(start_date, end_date, building=building)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    report = build_report(df, start_date, end_date, building, 0)
    
    click.echo(f"\n{'='*70}")
    click.echo("能耗巡检摘要")
    click.echo(f"{'='*70}")
    
    s = report['summary']
    
    headers = ["指标", "数值"]
    rows = [
        ["统计周期", f"{s['start_date']} 至 {s['end_date']}"],
        ["统计范围", s['scope']],
        ["总用电量", format_kwh(s['total_consumption'])],
        ["总电费", format_yuan(s['total_cost'])],
        ["涉及楼栋数", s['building_count']],
        ["涉及房间数", s['room_count']],
        ["记录条数", s['record_count']],
        ["异常总数", s['anomaly_count']],
        ["高优先级异常", s['high_severity_count']],
        ["节能建议数", s['suggestion_count']],
        ["预计可节约电费", format_yuan(s['potential_saving_yuan'])]
    ]
    print_table(headers, rows, min_width=25)
    
    if s['anomaly_count'] > 0:
        click.echo("\n⚠ 存在异常，建议查看详细报告")
    if s['potential_saving_yuan'] > 1000:
        click.echo(f"\n💰 有 {format_yuan(s['potential_saving_yuan'])} 的节能空间，建议查看节能建议")


@report_cmd.command(name='anomalies')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--building', help='楼栋名称')
@click.option('--severity', type=click.Choice(['高', '中', '低', 'all']), default='all', help='严重程度')
@click.option('--output', '-o', type=click.Path(), help='输出文件路径')
def report_anomalies(start_date, end_date, building, severity, output):
    """生成异常明细"""
    df = get_filtered_data(start_date, end_date, building=building)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    anomalies, _ = validate_meter_readings(df)
    anomalies += check_missing_periods(df)
    
    if severity != 'all':
        anomalies = [a for a in anomalies if a.severity == severity]
    
    if not anomalies:
        click.echo("🎉 没有发现异常！")
        return
    
    content = generate_anomaly_detail(anomalies)
    
    if output:
        with open(output, 'w', encoding='utf-8') as f:
            f.write(content)
        click.echo(f"异常明细已保存到: {output}")
    else:
        click.echo(content)


@report_cmd.command(name='rectification')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--building', help='楼栋名称')
@click.option('--priority', type=click.Choice(['高', '中', '低', 'all']), default='all', help='优先级')
@click.option('--output', '-o', type=click.Path(), help='输出文件路径')
def report_rectification(start_date, end_date, building, priority, output):
    """生成整改清单"""
    df = get_filtered_data(start_date, end_date, building=building)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    suggestions = generate_suggestions(df)
    
    if priority != 'all':
        suggestions = [s for s in suggestions if s.priority == priority]
    
    if not suggestions:
        click.echo("🎉 没有需要整改的项目！")
        return
    
    content = generate_rectification_list(suggestions)
    
    if output:
        with open(output, 'w', encoding='utf-8') as f:
            f.write(content)
        click.echo(f"整改清单已保存到: {output}")
    else:
        click.echo(content)


@report_cmd.command(name='notification')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--building', help='楼栋名称')
@click.option('--recipient', default='相关负责人', help='通知接收人')
@click.option('--output', '-o', type=click.Path(), help='输出文件路径')
def report_notification(start_date, end_date, building, recipient, output):
    """生成通知文本"""
    df = get_filtered_data(start_date, end_date, building=building)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    report = build_report(df, start_date, end_date, building, 0)
    content = generate_notification(report, recipient)
    
    if output:
        with open(output, 'w', encoding='utf-8') as f:
            f.write(content)
        click.echo(f"通知文本已保存到: {output}")
    else:
        click.echo(content)


def calculate_change_percent(value, baseline):
    if baseline == 0:
        return 100.0 if value > 0 else 0.0
    return abs((value - baseline) / baseline) * 100


def build_report(df, start_date, end_date, building, threshold):
    anomalies, _ = validate_meter_readings(df)
    anomalies += check_missing_periods(df)
    suggestions = generate_suggestions(df)
    all_rankings = calculate_ranking(df, 'building')
    
    original_anomalies = len(anomalies)
    original_suggestions = len(suggestions)
    original_rankings = len(all_rankings)
    
    if threshold > 0:
        filtered_anomalies = []
        for a in anomalies:
            change_percent = 0
            if a.anomaly_type == "突增异常" and a.expected_value and a.reading_value:
                change_percent = calculate_change_percent(a.reading_value, a.expected_value)
            elif a.anomaly_type == "反向读数" and a.expected_value and a.reading_value:
                change_percent = calculate_change_percent(a.expected_value, a.reading_value)
            elif a.severity == "高":
                change_percent = threshold + 1
            else:
                change_percent = 0
            
            a._change_percent = change_percent
            if change_percent >= threshold:
                filtered_anomalies.append(a)
        anomalies = filtered_anomalies
        
        filtered_suggestions = []
        for s in suggestions:
            change_percent = 0
            if s.baseline_consumption and s.potential_saving_kwh:
                change_percent = calculate_change_percent(s.baseline_consumption - s.potential_saving_kwh, s.baseline_consumption)
            elif s.priority == "高":
                change_percent = threshold + 1
            elif s.potential_saving_kwh > 0:
                change_percent = 50.0
            else:
                change_percent = 0
            
            s._change_percent = change_percent
            if change_percent >= threshold:
                filtered_suggestions.append(s)
        suggestions = filtered_suggestions
        
        filtered_rankings = []
        avg_consumption = sum(r.total_consumption for r in all_rankings) / len(all_rankings) if all_rankings else 0
        for r in all_rankings:
            change_percent = calculate_change_percent(r.total_consumption, avg_consumption)
            r._change_percent = change_percent
            if change_percent >= threshold:
                filtered_rankings.append(r)
        all_rankings = filtered_rankings
    
    price_df = execute_query("SELECT * FROM electricity_prices")
    avg_price = 0.8
    if price_df:
        avg_price = sum(p['price_per_kwh'] for p in price_df) / len(price_df)
    
    total_consumption = df['consumption'].sum()
    total_cost = total_consumption * avg_price
    
    building_count = df['building_name'].nunique()
    room_count = df['room_number'].nunique()
    
    high_severity = sum(1 for a in anomalies if a.severity == '高')
    total_saving_yuan = sum(s.potential_saving_yuan for s in suggestions)
    
    summary = {
        'start_date': start_date or df['reading_date'].min(),
        'end_date': end_date or df['reading_date'].max(),
        'scope': building or '全部楼栋',
        'total_consumption': total_consumption,
        'total_cost': total_cost,
        'building_count': building_count,
        'room_count': room_count,
        'record_count': len(df),
        'anomaly_count': len(anomalies),
        'high_severity_count': high_severity,
        'suggestion_count': len(suggestions),
        'potential_saving_yuan': total_saving_yuan,
        'generated_at': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        'threshold_applied': threshold > 0,
        'threshold_percent': threshold
    }
    
    filter_info = {
        'threshold_percent': threshold,
        'original_anomalies': original_anomalies,
        'filtered_anomalies': len(anomalies),
        'removed_anomalies': original_anomalies - len(anomalies),
        'original_suggestions': original_suggestions,
        'filtered_suggestions': len(suggestions),
        'removed_suggestions': original_suggestions - len(suggestions),
        'original_rankings': original_rankings,
        'filtered_rankings': len(all_rankings),
        'removed_rankings': original_rankings - len(all_rankings)
    }
    
    return {
        'summary': summary,
        'anomalies': anomalies,
        'suggestions': suggestions,
        'rankings': all_rankings[:10],
        'peak_analyses': analyze_peak(df)[:7],
        'filter_info': filter_info
    }


def format_report(report, fmt='txt'):
    s = report['summary']
    filter_info = report.get('filter_info', {})
    
    if fmt == 'md':
        return format_report_md(report)
    
    lines = []
    lines.append("=" * 70)
    lines.append("楼宇能耗巡检报告")
    lines.append("=" * 70)
    lines.append(f"报告生成时间: {s['generated_at']}")
    lines.append(f"统计周期: {s['start_date']} 至 {s['end_date']}")
    lines.append(f"统计范围: {s['scope']}")
    
    if s.get('threshold_applied', False):
        lines.append(f"筛选阈值: 能耗变化幅度 > {s['threshold_percent']}%")
        if filter_info:
            lines.append("筛选明细:")
            lines.append(f"  - 异常记录: 原 {filter_info['original_anomalies']} 条，筛选后 {filter_info['filtered_anomalies']} 条，移除 {filter_info['removed_anomalies']} 条")
            lines.append(f"  - 节能建议: 原 {filter_info['original_suggestions']} 条，筛选后 {filter_info['filtered_suggestions']} 条，移除 {filter_info['removed_suggestions']} 条")
            lines.append(f"  - 能耗排名: 原 {filter_info['original_rankings']} 条，筛选后 {filter_info['filtered_rankings']} 条，移除 {filter_info['removed_rankings']} 条")
    
    lines.append("")
    
    lines.append("一、巡检摘要")
    lines.append("-" * 50)
    lines.append(f"总用电量: {format_kwh(s['total_consumption'])}")
    lines.append(f"总电费: {format_yuan(s['total_cost'])}")
    lines.append(f"涉及楼栋: {s['building_count']} 栋")
    lines.append(f"涉及房间: {s['room_count']} 间")
    lines.append(f"记录条数: {s['record_count']} 条")
    lines.append(f"异常总数: {s['anomaly_count']} 条（高优先级 {s['high_severity_count']} 条）")
    lines.append(f"节能建议: {s['suggestion_count']} 条")
    lines.append(f"预计可节约电费: {format_yuan(s['potential_saving_yuan'])}")
    lines.append("")
    
    if report['anomalies']:
        lines.append("二、异常明细")
        lines.append("-" * 50)
        lines.append(generate_anomaly_detail(report['anomalies'][:20]))
        if len(report['anomalies']) > 20:
            lines.append(f"... 还有 {len(report['anomalies']) - 20} 条异常未显示")
        lines.append("")
    
    if report['suggestions']:
        lines.append("三、整改清单")
        lines.append("-" * 50)
        lines.append(generate_rectification_list(report['suggestions'][:15]))
        if len(report['suggestions']) > 15:
            lines.append(f"... 还有 {len(report['suggestions']) - 15} 条建议未显示")
        lines.append("")
    
    lines.append("四、通知")
    lines.append("-" * 50)
    lines.append(generate_notification(report, "各楼宇负责人"))
    
    return "\n".join(lines)


def format_report_md(report):
    s = report['summary']
    filter_info = report.get('filter_info', {})
    
    lines = []
    lines.append("# 楼宇能耗巡检报告")
    lines.append("")
    lines.append(f"> 报告生成时间: {s['generated_at']}")
    lines.append(f"> 统计周期: {s['start_date']} 至 {s['end_date']}")
    lines.append(f"> 统计范围: {s['scope']}")
    
    if s.get('threshold_applied', False):
        lines.append(f"> 筛选阈值: 能耗变化幅度 > {s['threshold_percent']}%")
        if filter_info:
            lines.append(">")
            lines.append("> **筛选明细:**")
            lines.append(f"> - 异常记录: 原 {filter_info['original_anomalies']} 条，筛选后 {filter_info['filtered_anomalies']} 条，移除 {filter_info['removed_anomalies']} 条")
            lines.append(f"> - 节能建议: 原 {filter_info['original_suggestions']} 条，筛选后 {filter_info['filtered_suggestions']} 条，移除 {filter_info['removed_suggestions']} 条")
            lines.append(f"> - 能耗排名: 原 {filter_info['original_rankings']} 条，筛选后 {filter_info['filtered_rankings']} 条，移除 {filter_info['removed_rankings']} 条")
    
    lines.append("")
    
    lines.append("## 一、巡检摘要")
    lines.append("")
    lines.append("| 指标 | 数值 |")
    lines.append("|------|------|")
    lines.append(f"| 总用电量 | {format_kwh(s['total_consumption'])} |")
    lines.append(f"| 总电费 | {format_yuan(s['total_cost'])} |")
    lines.append(f"| 涉及楼栋 | {s['building_count']} 栋 |")
    lines.append(f"| 涉及房间 | {s['room_count']} 间 |")
    lines.append(f"| 异常总数 | {s['anomaly_count']} 条 |")
    lines.append(f"| 节能建议 | {s['suggestion_count']} 条 |")
    lines.append(f"| 预计节约 | {format_yuan(s['potential_saving_yuan'])} |")
    lines.append("")
    
    if report['anomalies']:
        lines.append("## 二、异常明细")
        lines.append("")
        lines.append("| 类型 | 严重程度 | 楼栋 | 房间 | 日期 | 描述 |")
        lines.append("|------|----------|------|------|------|------|")
        for a in report['anomalies'][:20]:
            lines.append(f"| {a.anomaly_type} | {a.severity} | {a.building_name} | {a.room_number} | {a.reading_date} | {a.description} |")
        lines.append("")
    
    if report['suggestions']:
        lines.append("## 三、整改清单")
        lines.append("")
        lines.append("| 类别 | 优先级 | 楼栋 | 房间 | 建议 | 预计节省 |")
        lines.append("|------|--------|------|------|------|----------|")
        for s in report['suggestions'][:15]:
            lines.append(f"| {s.category} | {s.priority} | {s.building_name} | {s.room_number} | {s.suggestion} | {format_yuan(s.potential_saving_yuan)} |")
        lines.append("")
    
    lines.append("## 四、通知")
    lines.append("")
    lines.append("```")
    lines.append(generate_notification(report, "各楼宇负责人"))
    lines.append("```")
    
    return "\n".join(lines)


def generate_anomaly_detail(anomalies):
    lines = []
    
    by_severity = {'高': [], '中': [], '低': []}
    for a in anomalies:
        by_severity[a.severity].append(a)
    
    for sev in ['高', '中', '低']:
        if by_severity[sev]:
            lines.append(f"\n【{sev}优先级异常 - {len(by_severity[sev])} 条】")
            headers = ["#", "类型", "楼栋", "房间", "日期", "时间", "描述"]
            rows = []
            for i, a in enumerate(by_severity[sev], 1):
                rows.append([i, a.anomaly_type, a.building_name, a.room_number, 
                            a.reading_date, a.reading_time, a.description])
            
            col_widths = [5, 12, 12, 10, 12, 8, 40]
            sep = "+" + "+".join("-" * w for w in col_widths) + "+"
            lines.append(sep)
            lines.append("|" + "|".join(f"{h:<{w-2}} " for h, w in zip(headers, col_widths)) + "|")
            lines.append(sep)
            for row in rows:
                lines.append("|" + "|".join(f"{str(c):<{w-2}} " for c, w in zip(row, col_widths)) + "|")
            lines.append(sep)
    
    return "\n".join(lines)


def generate_rectification_list(suggestions):
    suggestions.sort(key=lambda x: (0 if x.priority == '高' else 1 if x.priority == '中' else 2,
                                    -x.potential_saving_yuan))
    
    lines = []
    
    by_priority = {'高': [], '中': [], '低': []}
    for s in suggestions:
        by_priority[s.priority].append(s)
    
    for prio in ['高', '中', '低']:
        if by_priority[prio]:
            lines.append(f"\n【{prio}优先级 - {len(by_priority[prio])} 条】")
            headers = ["#", "类别", "楼栋", "房间", "整改建议", "预计节电", "预计节省", "难度"]
            rows = []
            for i, s in enumerate(by_priority[prio], 1):
                rows.append([i, s.category, s.building_name, s.room_number,
                            s.suggestion, format_kwh(s.potential_saving_kwh),
                            format_yuan(s.potential_saving_yuan), s.implementation_difficulty])
            
            col_widths = [5, 10, 12, 10, 50, 15, 15, 8]
            sep = "+" + "+".join("-" * w for w in col_widths) + "+"
            lines.append(sep)
            lines.append("|" + "|".join(f"{h:<{w-2}} " for h, w in zip(headers, col_widths)) + "|")
            lines.append(sep)
            for row in rows:
                lines.append("|" + "|".join(f"{str(c):<{w-2}} " for c, w in zip(row, col_widths)) + "|")
            lines.append(sep)
    
    total_kwh = sum(s.potential_saving_kwh for s in suggestions)
    total_yuan = sum(s.potential_saving_yuan for s in suggestions)
    lines.append(f"\n合计: 预计节电 {format_kwh(total_kwh)}，预计节省 {format_yuan(total_yuan)}")
    
    return "\n".join(lines)


def generate_notification(report, recipient):
    s = report['summary']
    
    lines = []
    lines.append("=" * 60)
    lines.append("能耗巡检通知")
    lines.append("=" * 60)
    lines.append(f"致: {recipient}")
    lines.append(f"日期: {s['generated_at']}")
    lines.append("")
    
    lines.append(f"现将 {s['start_date']} 至 {s['end_date']} 期间")
    lines.append(f"{s['scope']} 的能耗巡检情况通知如下:")
    lines.append("")
    
    lines.append(f"📊 总体情况:")
    lines.append(f"  • 总用电量: {format_kwh(s['total_consumption'])}")
    lines.append(f"  • 总电费: {format_yuan(s['total_cost'])}")
    lines.append("")
    
    if s['anomaly_count'] > 0:
        lines.append(f"⚠️ 发现异常 {s['anomaly_count']} 条:")
        lines.append(f"  • 高优先级: {s['high_severity_count']} 条（需要立即处理）")
        lines.append(f"  • 请查看异常明细并及时处理")
        lines.append("")
    
    if s['suggestion_count'] > 0:
        lines.append(f"💡 节能建议 {s['suggestion_count']} 条:")
        lines.append(f"  • 预计可节约电费: {format_yuan(s['potential_saving_yuan'])}")
        lines.append(f"  • 请查看整改清单并组织实施")
        lines.append("")
    
    if s['anomaly_count'] > 0 or s['suggestion_count'] > 0:
        lines.append("📋 下一步工作:")
        if s['high_severity_count'] > 0:
            lines.append(f"  1. 3个工作日内处理完所有高优先级异常")
        lines.append(f"  2. 1周内制定节能整改方案")
        lines.append(f"  3. 每月跟踪整改进度和节能效果")
    else:
        lines.append("🎉 本次巡检未发现异常，节能情况良好！")
        lines.append("请继续保持良好的用能管理。")
    
    lines.append("")
    lines.append("此通知由楼宇能耗巡检助手自动生成。")
    lines.append("=" * 60)
    
    return "\n".join(lines)
