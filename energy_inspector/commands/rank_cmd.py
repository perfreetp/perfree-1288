import click
from ..core.database import init_db
from ..core.analyzer import get_filtered_data, calculate_ranking
from ..utils.formatters import print_table, format_kwh, format_yuan, print_bar


@click.group(name='rank')
def rank_cmd():
    """排名命令组 - 按楼栋、楼层、用途统计能耗排名"""
    init_db()


@rank_cmd.command(name='building')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--threshold', default=0, type=float, help='最低能耗阈值（kWh）')
@click.option('--top', default=10, type=int, help='显示前N名')
@click.option('--by-area', is_flag=True, help='按单位面积能耗排名')
def rank_building(start_date, end_date, threshold, top, by_area):
    """按楼栋能耗排名"""
    df = get_filtered_data(start_date, end_date)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    rankings = calculate_ranking(df, group_by='building', threshold=threshold)
    
    if not rankings:
        click.echo("没有符合条件的数据")
        return
    
    if by_area:
        rankings = [r for r in rankings if r.area_normalized is not None]
        rankings.sort(key=lambda x: x.area_normalized or 0, reverse=True)
    
    display_rankings(rankings[:top], '楼栋', by_area)


@rank_cmd.command(name='floor')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--building', help='楼栋名称')
@click.option('--threshold', default=0, type=float, help='最低能耗阈值（kWh）')
@click.option('--top', default=15, type=int, help='显示前N名')
def rank_floor(start_date, end_date, building, threshold, top):
    """按楼层能耗排名"""
    df = get_filtered_data(start_date, end_date, building=building)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    rankings = calculate_ranking(df, group_by='floor', threshold=threshold)
    display_rankings(rankings[:top], '楼层')


@rank_cmd.command(name='usage')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--threshold', default=0, type=float, help='最低能耗阈值（kWh）')
def rank_usage(start_date, end_date, threshold):
    """按用途能耗排名"""
    df = get_filtered_data(start_date, end_date)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    rankings = calculate_ranking(df, group_by='usage', threshold=threshold)
    display_rankings(rankings, '用途')


@rank_cmd.command(name='room')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--building', help='楼栋名称')
@click.option('--usage', help='房间用途')
@click.option('--threshold', default=0, type=float, help='最低能耗阈值（kWh）')
@click.option('--top', default=20, type=int, help='显示前N名')
@click.option('--by-area', is_flag=True, help='按单位面积能耗排名')
def rank_room(start_date, end_date, building, usage, threshold, top, by_area):
    """按房间能耗排名"""
    df = get_filtered_data(start_date, end_date, building=building, usage=usage)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    rankings = calculate_ranking(df, group_by='room', threshold=threshold)
    
    if not rankings:
        click.echo("没有符合条件的数据")
        return
    
    if by_area:
        rankings = [r for r in rankings if r.area_normalized is not None]
        rankings.sort(key=lambda x: x.area_normalized or 0, reverse=True)
    
    display_rankings(rankings[:top], '房间', by_area)


@rank_cmd.command(name='all')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--top', default=10, type=int, help='每类显示前N名')
def rank_all(start_date, end_date, top):
    """显示所有维度的排名"""
    df = get_filtered_data(start_date, end_date)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    click.echo("\n" + "="*70)
    click.echo("能耗综合排名分析")
    click.echo("="*70)
    
    for group_by, name in [('building', '楼栋'), ('floor', '楼层'), ('usage', '用途'), ('room', '房间')]:
        rankings = calculate_ranking(df, group_by=group_by)
        if rankings:
            click.echo(f"\n【{name}排名 Top {min(top, len(rankings))}】")
            display_rankings(rankings[:top], name, show_title=False)


def display_rankings(rankings, group_name, by_area=False, show_title=True):
    if not rankings:
        click.echo("没有数据")
        return
    
    if show_title:
        click.echo(f"\n{'='*70}")
        if by_area:
            click.echo(f"{group_name}单位面积能耗排名")
        else:
            click.echo(f"{group_name}能耗排名")
        click.echo(f"{'='*70}")
    
    max_consumption = max(r.total_consumption for r in rankings) if not by_area else \
                      max(r.area_normalized or 0 for r in rankings)
    
    if by_area:
        headers = ["排名", f"{group_name}名称", "单位面积能耗(kWh/m²)", "总能耗", "总费用", "趋势"]
        rows = []
        for idx, r in enumerate(rankings, 1):
            bar = print_bar(r.area_normalized or 0, max_consumption, 15)
            rows.append([
                idx, r.name, f"{r.area_normalized:.2f} {bar}",
                format_kwh(r.total_consumption), format_yuan(r.total_cost), ""
            ])
    else:
        headers = ["排名", f"{group_name}名称", "总能耗(kWh)", "总费用", "占比"]
        total = sum(r.total_consumption for r in rankings)
        rows = []
        for idx, r in enumerate(rankings, 1):
            bar = print_bar(r.total_consumption, max_consumption, 15)
            pct = f"{r.total_consumption/total*100:.1f}%" if total > 0 else "0%"
            rows.append([
                idx, r.name, f"{r.total_consumption:.2f} {bar}",
                format_yuan(r.total_cost), pct
            ])
    
    print_table(headers, rows, min_width=15)
    
    if not by_area:
        total_cons = sum(r.total_consumption for r in rankings)
        total_cost = sum(r.total_cost for r in rankings)
        click.echo(f"\n合计: {format_kwh(total_cons)}, 费用: {format_yuan(total_cost)}")
