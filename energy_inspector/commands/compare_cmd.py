import click
from ..core.database import init_db
from ..core.analyzer import get_filtered_data, compare_with_history
from ..utils.formatters import print_table, print_trend, format_kwh


@click.group(name='compare')
def compare_cmd():
    """对比命令组 - 对比上周、去年同期和同类房间"""
    init_db()


@compare_cmd.command(name='building')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--building', help='指定楼栋名称，不指定则显示全部')
@click.option('--threshold', default=0, type=float, help='变化率阈值（%），超过才显示')
def compare_building(start_date, end_date, building, threshold):
    """按楼栋对比"""
    df = get_filtered_data(start_date, end_date, building=building)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    results = compare_with_history(df, group_by='building')
    display_compare_results(results, '楼栋', threshold)


@compare_cmd.command(name='floor')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--building', help='楼栋名称')
@click.option('--threshold', default=0, type=float, help='变化率阈值（%），超过才显示')
def compare_floor(start_date, end_date, building, threshold):
    """按楼层对比"""
    df = get_filtered_data(start_date, end_date, building=building)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    results = compare_with_history(df, group_by='floor')
    display_compare_results(results, '楼层', threshold)


@compare_cmd.command(name='usage')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--threshold', default=0, type=float, help='变化率阈值（%），超过才显示')
def compare_usage(start_date, end_date, threshold):
    """按用途对比"""
    df = get_filtered_data(start_date, end_date)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    results = compare_with_history(df, group_by='usage')
    display_compare_results(results, '用途', threshold)


@compare_cmd.command(name='room')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--building', help='楼栋名称')
@click.option('--usage', help='房间用途')
@click.option('--threshold', default=5, type=float, help='变化率阈值（%），超过才显示')
@click.option('--top', default=20, type=int, help='显示变化最大的前N个')
def compare_room(start_date, end_date, building, usage, threshold, top):
    """按房间对比"""
    df = get_filtered_data(start_date, end_date, building=building, usage=usage)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    results = compare_with_history(df, group_by='room')
    
    if threshold > 0:
        results = [r for r in results if abs(r.vs_last_week_pct) >= threshold or abs(r.vs_last_year_pct) >= threshold]
    
    results.sort(key=lambda x: max(abs(x.vs_last_week_pct), abs(x.vs_last_year_pct)), reverse=True)
    display_compare_results(results[:top], '房间', 0)


@compare_cmd.command(name='all')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--threshold', default=10, type=float, help='变化率阈值（%）')
def compare_all(start_date, end_date, threshold):
    """显示所有维度的对比"""
    df = get_filtered_data(start_date, end_date)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    click.echo(f"\n{'='*80}")
    click.echo("能耗同比环比综合对比分析")
    click.echo(f"{'='*80}")
    
    for group_by, name in [('building', '楼栋'), ('floor', '楼层'), ('usage', '用途'), ('room', '房间')]:
        results = compare_with_history(df, group_by=group_by)
        
        if threshold > 0:
            results = [r for r in results if abs(r.vs_last_week_pct) >= threshold or abs(r.vs_last_year_pct) >= threshold]
        
        if results:
            top_results = sorted(results, key=lambda x: max(abs(x.vs_last_week_pct), abs(x.vs_last_year_pct)), reverse=True)[:5]
            click.echo(f"\n【{name} - 变化最大的前{len(top_results)}个】")
            display_compare_results(top_results, name, 0, show_title=False)


def display_compare_results(results, group_name, threshold, show_title=True):
    if not results:
        click.echo("没有符合条件的数据")
        return
    
    if show_title:
        click.echo(f"\n{'='*80}")
        click.echo(f"{group_name}能耗对比分析")
        click.echo(f"{'='*80}")
    
    headers = [
        f"{group_name}名称", 
        "本期能耗", 
        "环比上周", 
        "同比去年", 
        "同类均值", 
        "与同类比"
    ]
    
    rows = []
    for r in results:
        rows.append([
            r.name,
            format_kwh(r.current_consumption),
            print_trend(r.vs_last_week_pct),
            print_trend(r.vs_last_year_pct),
            format_kwh(r.same_type_avg),
            print_trend(r.vs_same_type_pct)
        ])
    
    print_table(headers, rows, min_width=15)
    
    click.echo("\n图例说明:")
    click.echo("  " + print_trend(10.0) + " 表示能耗增加（不利）")
    click.echo("  " + print_trend(-10.0) + " 表示能耗减少（有利）")
    
    if threshold > 0:
        click.echo(f"\n当前筛选阈值: 变化率 ≥ ±{threshold}%")
