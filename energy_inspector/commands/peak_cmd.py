import click
from ..core.database import init_db
from ..core.analyzer import get_filtered_data, analyze_peak
from ..utils.formatters import print_table, print_bar


@click.group(name='peak')
def peak_cmd():
    """峰谷分析命令组 - 分析峰谷负荷、最大需量和可错峰时段"""
    init_db()


@peak_cmd.command(name='analyze')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--building', help='楼栋名称')
@click.option('--room', help='房间号')
@click.option('--usage', help='房间用途')
def peak_analyze(start_date, end_date, building, room, usage):
    """分析峰谷负荷"""
    df = get_filtered_data(start_date, end_date, building=building, room=room, usage=usage)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    analyses = analyze_peak(df)
    
    if not analyses:
        click.echo("没有足够的数据进行峰谷分析")
        return
    
    click.echo(f"\n{'='*70}")
    click.echo("峰谷负荷分析")
    click.echo(f"{'='*70}")
    
    for analysis in analyses:
        display_peak_analysis(analysis)
    
    if len(analyses) > 1:
        display_peak_summary(analyses)


@peak_cmd.command(name='demand')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--building', help='楼栋名称')
@click.option('--threshold', default=0, type=float, help='最大需量阈值（kW），超过则标记')
def peak_demand(start_date, end_date, building, threshold):
    """分析最大需量"""
    df = get_filtered_data(start_date, end_date, building=building)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    analyses = analyze_peak(df)
    
    if not analyses:
        click.echo("没有足够的数据进行需量分析")
        return
    
    click.echo(f"\n{'='*70}")
    click.echo("最大需量分析")
    click.echo(f"{'='*70}")
    
    headers = ["日期", "最大需量(kW)", "峰时段", "谷时段", "峰谷差(kW)", "状态"]
    rows = []
    max_demand = max(a.max_demand for a in analyses)
    
    for a in analyses:
        status = "正常"
        if threshold > 0 and a.max_demand > threshold:
            status = f"⚠ 超过阈值{threshold}kW"
        bar = print_bar(a.max_demand, max_demand, 10)
        rows.append([
            a.date, f"{a.max_demand:.2f} {bar}",
            a.peak_time, a.valley_time,
            f"{a.peak_valley_diff:.2f}", status
        ])
    
    print_table(headers, rows, min_width=15)
    
    avg_demand = sum(a.max_demand for a in analyses) / len(analyses)
    click.echo(f"\n平均最大需量: {avg_demand:.2f} kW")
    click.echo(f"最高最大需量: {max_demand:.2f} kW")
    
    if threshold > 0:
        over_count = sum(1 for a in analyses if a.max_demand > threshold)
        click.echo(f"超过阈值天数: {over_count}/{len(analyses)} 天")


@peak_cmd.command(name='shiftable')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--building', help='楼栋名称')
@click.option('--min-saving', default=10, type=float, help='最小潜在节电量（kWh）')
def peak_shiftable(start_date, end_date, building, min_saving):
    """分析可错峰时段"""
    df = get_filtered_data(start_date, end_date, building=building)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    analyses = analyze_peak(df)
    
    if not analyses:
        click.echo("没有足够的数据进行错峰分析")
        return
    
    click.echo(f"\n{'='*70}")
    click.echo("可错峰时段分析")
    click.echo(f"{'='*70}")
    
    all_shiftable = []
    for a in analyses:
        for s in a.shiftable_periods:
            if s['load_reduction_potential'] >= min_saving:
                all_shiftable.append({
                    'date': a.date,
                    **s
                })
    
    if not all_shiftable:
        click.echo("没有找到符合条件的可错峰时段")
        return
    
    headers = ["日期", "高峰时段", "建议转移至", "潜在负荷降低(kW)"]
    rows = []
    max_saving = max(s['load_reduction_potential'] for s in all_shiftable)
    
    for s in sorted(all_shiftable, key=lambda x: x['load_reduction_potential'], reverse=True):
        bar = print_bar(s['load_reduction_potential'], max_saving, 15)
        rows.append([
            s['date'], s['peak_period'], s['suggested_valley'],
            f"{s['load_reduction_potential']:.2f} {bar}"
        ])
    
    print_table(headers, rows, min_width=18)
    
    total_saving = sum(s['load_reduction_potential'] for s in all_shiftable)
    click.echo(f"\n总潜在负荷降低: {total_saving:.2f} kW")
    click.echo(f"可优化时段数: {len(all_shiftable)} 个")
    
    click.echo("\n💡 错峰建议:")
    click.echo("  1. 将非紧急的大功率设备（如充电、热水、部分实验设备）转移到谷段运行")
    click.echo("  2. 空调可在谷段提前预冷/预热，减少高峰时段负荷")
    click.echo("  3. 建立错峰激励机制，鼓励用户在谷段使用高能耗设备")


def display_peak_analysis(analysis):
    click.echo(f"\n📅 日期: {analysis.date}")
    click.echo("-" * 50)
    
    headers = ["指标", "数值", "时间"]
    rows = [
        ["峰值负荷", f"{analysis.peak_load:.2f} kW", analysis.peak_time],
        ["谷值负荷", f"{analysis.valley_load:.2f} kW", analysis.valley_time],
        ["平均负荷", f"{analysis.average_load:.2f} kW", "-"],
        ["峰谷差", f"{analysis.peak_valley_diff:.2f} kW", "-"],
        ["最大需量", f"{analysis.max_demand:.2f} kW", "-"]
    ]
    print_table(headers, rows, min_width=18)
    
    if analysis.peak_periods:
        click.echo(f"\n  高峰时段: {', '.join(analysis.peak_periods[:5])}")
    if analysis.valley_periods:
        click.echo(f"  低谷时段: {', '.join(analysis.valley_periods[:5])}")
    
    if analysis.shiftable_periods:
        click.echo(f"\n  💡 可错峰时段建议:")
        for s in analysis.shiftable_periods[:3]:
            click.echo(f"    - {s['peak_period']} → {s['suggested_valley']} (可降{s['load_reduction_potential']:.1f}kW)")


def display_peak_summary(analyses):
    click.echo(f"\n{'='*70}")
    click.echo("多日峰谷分析汇总")
    click.echo(f"{'='*70}")
    
    avg_peak = sum(a.peak_load for a in analyses) / len(analyses)
    avg_valley = sum(a.valley_load for a in analyses) / len(analyses)
    avg_diff = sum(a.peak_valley_diff for a in analyses) / len(analyses)
    avg_demand = sum(a.max_demand for a in analyses) / len(analyses)
    
    headers = ["指标", "平均值", "最大值", "最小值"]
    rows = [
        ["峰值负荷(kW)", f"{avg_peak:.2f}", f"{max(a.peak_load for a in analyses):.2f}", f"{min(a.peak_load for a in analyses):.2f}"],
        ["谷值负荷(kW)", f"{avg_valley:.2f}", f"{max(a.valley_load for a in analyses):.2f}", f"{min(a.valley_load for a in analyses):.2f}"],
        ["峰谷差(kW)", f"{avg_diff:.2f}", f"{max(a.peak_valley_diff for a in analyses):.2f}", f"{min(a.peak_valley_diff for a in analyses):.2f}"],
        ["最大需量(kW)", f"{avg_demand:.2f}", f"{max(a.max_demand for a in analyses):.2f}", f"{min(a.max_demand for a in analyses):.2f}"]
    ]
    print_table(headers, rows, min_width=18)
    
    peak_valley_ratio = avg_peak / avg_valley if avg_valley > 0 else 0
    click.echo(f"\n  峰谷比: {peak_valley_ratio:.2f}:1")
    if peak_valley_ratio > 2:
        click.echo("  ⚠ 峰谷差较大，建议采取移峰填谷措施")
    elif peak_valley_ratio > 1.5:
        click.echo("  ℹ 峰谷差适中，可考虑进一步优化")
    else:
        click.echo("  ✓ 负荷曲线较平稳")
