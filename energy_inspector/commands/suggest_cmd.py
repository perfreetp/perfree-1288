import click
from ..core.database import init_db
from ..core.analyzer import get_filtered_data, generate_suggestions
from ..utils.formatters import print_table, print_priority, format_kwh, format_yuan


@click.group(name='suggest')
def suggest_cmd():
    """建议命令组 - 输出空调、照明、实验设备的节能建议"""
    init_db()


@suggest_cmd.command(name='generate')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--building', help='楼栋名称')
@click.option('--room', help='房间号')
@click.option('--category', type=click.Choice(['空调', '照明', '实验设备', 'all']), default='all', help='设备类别')
@click.option('--priority', type=click.Choice(['高', '中', '低', 'all']), default='all', help='优先级')
@click.option('--min-saving', default=0, type=float, help='最小节电量（kWh）')
def suggest_generate(start_date, end_date, building, room, category, priority, min_saving):
    """生成节能建议"""
    df = get_filtered_data(start_date, end_date, building=building, room=room)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    suggestions = generate_suggestions(df)
    
    if not suggestions:
        click.echo("🎉 很好！当前数据未发现明显的节能空间")
        return
    
    if category != 'all':
        suggestions = [s for s in suggestions if s.category == category]
    if priority != 'all':
        suggestions = [s for s in suggestions if s.priority == priority]
    if min_saving > 0:
        suggestions = [s for s in suggestions if s.potential_saving_kwh >= min_saving]
    
    if not suggestions:
        click.echo("没有符合筛选条件的建议")
        return
    
    display_suggestions(suggestions)


@suggest_cmd.command(name='summary')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--building', help='楼栋名称')
def suggest_summary(start_date, end_date, building):
    """查看节能建议汇总"""
    df = get_filtered_data(start_date, end_date, building=building)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    suggestions = generate_suggestions(df)
    
    if not suggestions:
        click.echo("🎉 很好！当前数据未发现明显的节能空间")
        return
    
    click.echo(f"\n{'='*70}")
    click.echo("节能建议汇总")
    click.echo(f"{'='*70}")
    
    by_category = {}
    by_priority = {}
    total_saving_kwh = 0
    total_saving_yuan = 0
    
    for s in suggestions:
        by_category[s.category] = by_category.get(s.category, {'count': 0, 'saving': 0, 'yuan': 0})
        by_category[s.category]['count'] += 1
        by_category[s.category]['saving'] += s.potential_saving_kwh
        by_category[s.category]['yuan'] += s.potential_saving_yuan
        
        by_priority[s.priority] = by_priority.get(s.priority, {'count': 0, 'saving': 0, 'yuan': 0})
        by_priority[s.priority]['count'] += 1
        by_priority[s.priority]['saving'] += s.potential_saving_kwh
        by_priority[s.priority]['yuan'] += s.potential_saving_yuan
        
        total_saving_kwh += s.potential_saving_kwh
        total_saving_yuan += s.potential_saving_yuan
    
    click.echo("\n按类别汇总:")
    headers = ["类别", "建议数", "预计节电(kWh)", "预计节省(元)"]
    rows = []
    for cat, data in sorted(by_category.items()):
        rows.append([cat, data['count'], format_kwh(data['saving']), format_yuan(data['yuan'])])
    print_table(headers, rows, min_width=18)
    
    click.echo("\n按优先级汇总:")
    headers = ["优先级", "建议数", "预计节电(kWh)", "预计节省(元)"]
    rows = []
    for prio in ['高', '中', '低']:
        if prio in by_priority:
            data = by_priority[prio]
            rows.append([prio, data['count'], format_kwh(data['saving']), format_yuan(data['yuan'])])
    print_table(headers, rows, min_width=18)
    
    click.echo(f"\n{'='*70}")
    click.echo(f"总建议数: {len(suggestions)} 条")
    click.echo(f"预计总节电量: {format_kwh(total_saving_kwh)}")
    click.echo(f"预计总节省费用: {format_yuan(total_saving_yuan)}")
    click.echo(f"{'='*70}")
    
    if total_saving_yuan > 10000:
        click.echo("\n💰 节能潜力巨大！建议优先实施高优先级建议")
    elif total_saving_yuan > 1000:
        click.echo("\n💡 有一定节能空间，建议逐步实施")
    else:
        click.echo("\n👍 节能空间有限，继续保持良好的用能习惯")


@suggest_cmd.command(name='category')
@click.option('--category', type=click.Choice(['空调', '照明', '实验设备']), required=True, help='设备类别')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--building', help='楼栋名称')
def suggest_category(category, start_date, end_date, building):
    """按类别查看详细建议"""
    df = get_filtered_data(start_date, end_date, building=building)
    
    if df.empty:
        click.echo("没有找到数据")
        return
    
    suggestions = generate_suggestions(df)
    suggestions = [s for s in suggestions if s.category == category]
    
    if not suggestions:
        click.echo(f"没有找到{category}相关的节能建议")
        return
    
    click.echo(f"\n{'='*70}")
    click.echo(f"{category}节能建议")
    click.echo(f"{'='*70}")
    
    category_tips = {
        '空调': [
            "💡 空调通用节能建议:",
            "  1. 夏季温度设置不低于26°C，冬季不高于20°C",
            "  2. 定期清洗空调过滤网，提高换热效率",
            "  3. 关闭门窗，减少冷/热量流失",
            "  4. 无人时提前30分钟关闭空调",
            "  5. 加装窗帘或百叶窗，减少太阳辐射热"
        ],
        '照明': [
            "💡 照明通用节能建议:",
            "  1. 更换为LED灯具，节能70%以上",
            "  2. 安装人体感应或声光控开关",
            "  3. 充分利用自然光，白天尽量不开灯",
            "  4. 建立人走灯灭的制度",
            "  5. 定期清洁灯具，提高照明效率"
        ],
        '实验设备': [
            "💡 实验设备通用节能建议:",
            "  1. 设备不用时及时关机，避免待机能耗",
            "  2. 大型设备错峰运行，避开用电高峰",
            "  3. 定期维护保养，保持设备最佳运行状态",
            "  4. 合理安排实验时间，集中使用设备",
            "  5. 安装智能插座，远程控制设备电源"
        ]
    }
    
    for tip in category_tips.get(category, []):
        click.echo(tip)
    
    display_suggestions(suggestions)


def display_suggestions(suggestions):
    suggestions.sort(key=lambda x: (0 if x.priority == '高' else 1 if x.priority == '中' else 2, 
                                    -x.potential_saving_yuan))
    
    headers = ["#", "类别", "优先级", "楼栋", "房间", "建议内容", "预计节电", "预计节省", "难度"]
    rows = []
    
    for i, s in enumerate(suggestions[:30], 1):
        rows.append([
            i, s.category, s.priority, s.building_name, s.room_number,
            s.suggestion, format_kwh(s.potential_saving_kwh),
            format_yuan(s.potential_saving_yuan), s.implementation_difficulty
        ])
    
    print_table(headers, rows, min_width=12)
    
    if len(suggestions) > 30:
        click.echo(f"\n... 还有 {len(suggestions) - 30} 条建议未显示")
    
    total_kwh = sum(s.potential_saving_kwh for s in suggestions)
    total_yuan = sum(s.potential_saving_yuan for s in suggestions)
    
    click.echo(f"\n{'='*70}")
    click.echo(f"共 {len(suggestions)} 条建议")
    click.echo(f"预计总节电量: {format_kwh(total_kwh)}")
    click.echo(f"预计总节省费用: {format_yuan(total_yuan)}")
    click.echo(f"{'='*70}")
    
    click.echo("\n优先级说明:")
    print_priority("  高 - 节能效益高，实施难度低，建议立即实施", "高")
    print_priority("  中 - 有一定节能效益，可逐步实施", "中")
    print_priority("  低 - 节能效益一般，可作为长期优化目标", "低")
