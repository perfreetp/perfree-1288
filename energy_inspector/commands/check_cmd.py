import click
from datetime import datetime
from ..core.database import init_db, execute_many, execute_query, read_to_dataframe
from ..core.models import CheckResult
from ..core.data_validator import validate_meter_readings, check_missing_periods
from ..core.analyzer import get_filtered_data
from ..utils.formatters import print_table, print_severity


@click.group(name='check')
def check_cmd():
    """校验命令组 - 校验缺失、重复、突增和反向读数"""
    init_db()


@check_cmd.command(name='run')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
@click.option('--building', help='楼栋名称')
@click.option('--room', help='房间号')
@click.option('--spike-threshold', default=2.0, type=float, help='突增阈值倍数 (默认: 2.0)')
@click.option('--interval-hours', default=24, type=int, help='预期抄表间隔小时数 (默认: 24)')
@click.option('--save', is_flag=True, help='保存异常到数据库')
@click.option('--severity', type=click.Choice(['高', '中', '低', 'all']), default='all', help='按严重程度筛选')
def check_run(start_date, end_date, building, room, spike_threshold, interval_hours, save, severity):
    """运行数据校验"""
    
    df = get_filtered_data(start_date, end_date, building, room)
    
    if df.empty:
        click.echo("没有找到数据，请先导入数据")
        return
    
    total_records = len(df)
    
    click.echo(f"\n开始校验 {total_records} 条记录...")
    
    anomalies, cleaned_df = validate_meter_readings(df, spike_threshold)
    missing_period_anomalies = check_missing_periods(df, interval_hours)
    all_anomalies = anomalies + missing_period_anomalies
    
    if severity != 'all':
        all_anomalies = [a for a in all_anomalies if a.severity == severity]
    
    missing = len([a for a in all_anomalies if a.anomaly_type in ['缺失读数', '缺失记录']])
    duplicates = len([a for a in all_anomalies if a.anomaly_type == '重复记录'])
    spikes = len([a for a in all_anomalies if a.anomaly_type == '突增异常'])
    reverses = len([a for a in all_anomalies if a.anomaly_type == '反向读数'])
    
    result = CheckResult(
        total_records=total_records,
        missing_records=missing,
        duplicate_records=duplicates,
        spike_records=spikes,
        reverse_records=reverses,
        anomalies=all_anomalies
    )
    
    if save:
        execute_query("DELETE FROM anomalies WHERE 1=1", fetch=False)
        params = []
        for a in all_anomalies:
            params.append((
                a.meter_id, a.room_number, a.building_name,
                a.reading_date, a.reading_time, a.anomaly_type,
                a.description, a.severity, datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                a.reading_value, a.expected_value
            ))
        execute_many(
            """INSERT INTO anomalies (meter_id, room_number, building_name, reading_date, 
               reading_time, anomaly_type, description, severity, detected_at, reading_value, expected_value)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            params
        )
    
    print_check_result(result)
    
    if all_anomalies:
        click.echo(f"\n异常详情（共{len(all_anomalies)}条）:")
        headers = ["#", "类型", "严重程度", "楼栋", "房间", "日期", "时间", "描述"]
        rows = []
        for i, a in enumerate(all_anomalies[:20], 1):
            rows.append([
                i, a.anomaly_type, a.severity, a.building_name, a.room_number,
                a.reading_date, a.reading_time, a.description
            ])
        print_table(headers, rows, min_width=12)
        
        if len(all_anomalies) > 20:
            click.echo(f"\n... 还有 {len(all_anomalies) - 20} 条异常未显示")


@check_cmd.command(name='list')
@click.option('--anomaly-type', type=click.Choice(['缺失读数', '缺失记录', '重复记录', '突增异常', '反向读数', 'all']), default='all', help='异常类型')
@click.option('--severity', type=click.Choice(['高', '中', '低', 'all']), default='all', help='严重程度')
@click.option('--building', help='楼栋名称')
@click.option('--limit', default=50, type=int, help='显示数量限制')
def check_list(anomaly_type, severity, building, limit):
    """查看已保存的异常记录"""
    
    query = "SELECT * FROM anomalies WHERE 1=1"
    params = []
    
    if anomaly_type != 'all':
        query += " AND anomaly_type = ?"
        params.append(anomaly_type)
    if severity != 'all':
        query += " AND severity = ?"
        params.append(severity)
    if building:
        query += " AND building_name = ?"
        params.append(building)
    
    query += " ORDER BY severity DESC, detected_at DESC LIMIT ?"
    params.append(limit)
    
    rows = execute_query(query, params)
    
    if not rows:
        click.echo("没有找到异常记录")
        return
    
    click.echo(f"\n找到 {len(rows)} 条异常记录:")
    headers = ["#", "类型", "严重程度", "楼栋", "房间", "日期", "描述"]
    table_rows = []
    for i, r in enumerate(rows, 1):
        table_rows.append([
            i, r['anomaly_type'], r['severity'], r['building_name'],
            r['room_number'], r['reading_date'], r['description']
        ])
    print_table(headers, table_rows, min_width=12)
    
    click.echo("\n严重程度说明:")
    print_severity("  红色=高优先级（需要立即处理）", "高")
    print_severity("  黄色=中优先级（需要关注）", "中")
    print_severity("  绿色=低优先级（建议处理）", "低")


@check_cmd.command(name='summary')
@click.option('--start-date', help='开始日期 YYYY-MM-DD')
@click.option('--end-date', help='结束日期 YYYY-MM-DD')
def check_summary(start_date, end_date):
    """查看异常统计摘要"""
    
    query = "SELECT anomaly_type, severity, COUNT(*) as cnt FROM anomalies WHERE 1=1"
    params = []
    
    if start_date:
        query += " AND reading_date >= ?"
        params.append(start_date)
    if end_date:
        query += " AND reading_date <= ?"
        params.append(end_date)
    
    query += " GROUP BY anomaly_type, severity ORDER BY anomaly_type, severity"
    
    rows = execute_query(query, params)
    
    if not rows:
        click.echo("没有找到异常记录")
        return
    
    click.echo("\n异常统计摘要:")
    headers = ["异常类型", "严重程度", "数量"]
    table_rows = [[r['anomaly_type'], r['severity'], r['cnt']] for r in rows]
    print_table(headers, table_rows, min_width=15)
    
    total = sum(r['cnt'] for r in rows)
    high = sum(r['cnt'] for r in rows if r['severity'] == '高')
    medium = sum(r['cnt'] for r in rows if r['severity'] == '中')
    low = sum(r['cnt'] for r in rows if r['severity'] == '低')
    
    click.echo(f"\n总计: {total} 条异常")
    print_severity(f"  高优先级: {high} 条", "高")
    print_severity(f"  中优先级: {medium} 条", "中")
    print_severity(f"  低优先级: {low} 条", "低")


def print_check_result(result: CheckResult):
    click.echo(f"\n{'='*60}")
    click.echo("数据校验结果")
    click.echo(f"{'='*60}")
    
    headers = ["校验项", "数量", "状态"]
    rows = []
    
    def status_text(count, max_allowed=0):
        if count == 0:
            return "✓ 通过"
        elif count <= max_allowed:
            return "⚠ 警告"
        else:
            return "✗ 失败"
    
    rows.append(["总记录数", result.total_records, "-"])
    rows.append(["缺失记录", result.missing_records, status_text(result.missing_records, 5)])
    rows.append(["重复记录", result.duplicate_records, status_text(result.duplicate_records, 0)])
    rows.append(["突增异常", result.spike_records, status_text(result.spike_records, 3)])
    rows.append(["反向读数", result.reverse_records, status_text(result.reverse_records, 0)])
    rows.append(["异常总数", result.missing_records + result.duplicate_records + result.spike_records + result.reverse_records, "-"])
    
    print_table(headers, rows, min_width=18)
