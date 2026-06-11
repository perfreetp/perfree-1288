import click
import pandas as pd
import os
from datetime import datetime
from ..core.database import init_db, execute_many, execute_query, read_to_dataframe
from ..core.models import ImportResult
from ..core.data_validator import validate_meter_readings
from ..utils.formatters import print_table


@click.group(name='import')
def import_cmd():
    """导入数据命令组 - 导入电表读数、房间清单和电价文件"""
    init_db()


def read_file(file_path: str) -> pd.DataFrame:
    ext = os.path.splitext(file_path)[1].lower()
    if ext == '.csv':
        return pd.read_csv(file_path, dtype=str)
    elif ext in ['.xlsx', '.xls']:
        return pd.read_excel(file_path, dtype=str)
    else:
        raise click.BadParameter(f"不支持的文件格式: {ext}")


def normalize_columns(df: pd.DataFrame, column_mapping: dict) -> pd.DataFrame:
    df = df.copy()
    for target_col, possible_names in column_mapping.items():
        for name in possible_names:
            if name in df.columns:
                df = df.rename(columns={name: target_col})
                break
    return df


@import_cmd.command("rooms")
@click.argument('file_path', type=click.Path(exists=True))
@click.option('--sheet', help='Excel工作表名称')
def import_rooms(file_path, sheet):
    """导入房间清单"""
    init_db()
    
    try:
        df = read_file(file_path)
    except Exception as e:
        click.echo(f"读取文件失败: {e}", err=True)
        return
    
    column_mapping = {
        'room_number': ['room_number', '房间号', '房间编号', '房号'],
        'building_name': ['building_name', '楼栋', '楼栋名称', '建筑名称', 'building'],
        'floor': ['floor', '楼层', '层'],
        'area': ['area', '面积', '建筑面积'],
        'usage': ['usage', '用途', '使用用途', '房间用途'],
        'capacity': ['capacity', '容量', '人数', '容纳人数']
    }
    
    df = normalize_columns(df, column_mapping)
    
    required_cols = ['room_number', 'building_name', 'floor', 'usage']
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        click.echo(f"缺少必要列: {', '.join(missing)}", err=True)
        return
    
    total = len(df)
    inserted = 0
    updated = 0
    errors = 0
    error_details = []
    
    params_list = []
    for idx, row in df.iterrows():
        try:
            room_number = str(row['room_number']).strip()
            building_name = str(row['building_name']).strip()
            floor = int(float(str(row['floor']).strip()))
            usage = str(row['usage']).strip()
            area = float(str(row.get('area', '0')).strip() or '0')
            capacity = int(float(str(row.get('capacity', '0')).strip() or '0'))
            
            if not room_number or not building_name or not usage:
                errors += 1
                error_details.append(f"第{idx+2}行: 必要字段为空")
                continue
            
            existing = execute_query(
                "SELECT id FROM rooms WHERE room_number = ? AND building_name = ?",
                (room_number, building_name)
            )
            
            if existing:
                execute_query(
                    """UPDATE rooms SET floor = ?, area = ?, usage = ?, capacity = ?
                       WHERE room_number = ? AND building_name = ?""",
                    (floor, area, usage, capacity, room_number, building_name),
                    fetch=False
                )
                updated += 1
            else:
                params_list.append((room_number, building_name, floor, area, usage, capacity))
                inserted += 1
            
        except Exception as e:
            errors += 1
            error_details.append(f"第{idx+2}行: {str(e)}")
    
    if params_list:
        execute_many(
            "INSERT INTO rooms (room_number, building_name, floor, area, usage, capacity) VALUES (?, ?, ?, ?, ?, ?)",
            params_list
        )
    
    result = ImportResult("rooms", total, inserted, updated, errors, error_details)
    print_import_result(result)
    
    if error_details and len(error_details) <= 10:
        click.echo("\n错误详情:")
        for err in error_details:
            click.echo(f"  - {err}")
    elif error_details:
        click.echo(f"\n错误详情（仅显示前10条，共{len(error_details)}条）:")
        for err in error_details[:10]:
            click.echo(f"  - {err}")


@import_cmd.command("meters")
@click.argument('file_path', type=click.Path(exists=True))
@click.option('--sheet', help='Excel工作表名称')
def import_meters(file_path, sheet):
    """导入电表读数"""
    init_db()
    
    try:
        df = read_file(file_path)
    except Exception as e:
        click.echo(f"读取文件失败: {e}", err=True)
        return
    
    column_mapping = {
        'meter_id': ['meter_id', '电表编号', '表号', '电表ID', 'meter'],
        'room_number': ['room_number', '房间号', '房间编号', '房号'],
        'building_name': ['building_name', '楼栋', '楼栋名称', '建筑名称', 'building'],
        'reading_date': ['reading_date', '抄表日期', '日期', 'date'],
        'reading_time': ['reading_time', '抄表时间', '时间', 'time'],
        'reading_value': ['reading_value', '读数', '电表读数', '数值', 'value'],
        'equipment_type': ['equipment_type', '设备类型', '设备', '类型']
    }
    
    df = normalize_columns(df, column_mapping)
    
    required_cols = ['meter_id', 'room_number', 'building_name', 'reading_date', 'reading_time', 'reading_value']
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        click.echo(f"缺少必要列: {', '.join(missing)}", err=True)
        return
    
    total = len(df)
    inserted = 0
    updated = 0
    errors = 0
    error_details = []
    
    import_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    clean_df = []
    for idx, row in df.iterrows():
        try:
            meter_id = str(row['meter_id']).strip()
            room_number = str(row['room_number']).strip()
            building_name = str(row['building_name']).strip()
            reading_date = str(row['reading_date']).strip()
            reading_time = str(row['reading_time']).strip()
            reading_value = float(str(row['reading_value']).strip())
            equipment_type = str(row.get('equipment_type', '综合')).strip() or '综合'
            
            if not meter_id or not reading_date or not reading_time:
                errors += 1
                error_details.append(f"第{idx+2}行: 必要字段为空")
                continue
            
            try:
                datetime.strptime(reading_date, "%Y-%m-%d")
            except ValueError:
                try:
                    dt = pd.to_datetime(reading_date)
                    reading_date = dt.strftime("%Y-%m-%d")
                except:
                    errors += 1
                    error_details.append(f"第{idx+2}行: 日期格式错误，应为YYYY-MM-DD")
                    continue
            
            try:
                datetime.strptime(reading_time, "%H:%M")
            except ValueError:
                try:
                    dt = pd.to_datetime(reading_time)
                    reading_time = dt.strftime("%H:%M")
                except:
                    errors += 1
                    error_details.append(f"第{idx+2}行: 时间格式错误，应为HH:MM")
                    continue
            
            clean_df.append({
                'meter_id': meter_id,
                'room_number': room_number,
                'building_name': building_name,
                'reading_date': reading_date,
                'reading_time': reading_time,
                'reading_value': reading_value,
                'equipment_type': equipment_type
            })
            
        except Exception as e:
            errors += 1
            error_details.append(f"第{idx+2}行: {str(e)}")
    
    if not clean_df:
        click.echo("没有可导入的有效数据")
        return
    
    clean_df = pd.DataFrame(clean_df)
    
    meter_ids = clean_df['meter_id'].unique().tolist()
    if meter_ids:
        placeholders = ','.join('?' * len(meter_ids))
        last_readings = execute_query(f"""
            SELECT m1.* FROM meter_readings m1
            INNER JOIN (
                SELECT meter_id, MAX(reading_date || ' ' || reading_time) as max_dt
                FROM meter_readings
                WHERE meter_id IN ({placeholders})
                GROUP BY meter_id
            ) m2 ON m1.meter_id = m2.meter_id AND (m1.reading_date || ' ' || m1.reading_time) = m2.max_dt
        """, meter_ids)
        
        if last_readings:
            historical_data = []
            for lr in last_readings:
                historical_data.append({
                    'meter_id': lr[1],
                    'room_number': lr[2],
                    'building_name': lr[3],
                    'reading_date': lr[4],
                    'reading_time': lr[5],
                    'reading_value': lr[6],
                    'equipment_type': lr[9],
                    '_is_historical': True
                })
            
            if historical_data:
                historical_df = pd.DataFrame(historical_data)
                clean_df['_is_historical'] = False
                combined_df = pd.concat([historical_df, clean_df], ignore_index=True)
                anomalies, clean_df = validate_meter_readings(combined_df)
                clean_df = clean_df[clean_df['_is_historical'] == False].copy()
                clean_df = clean_df.drop(columns=['_is_historical'])
            else:
                anomalies, clean_df = validate_meter_readings(clean_df)
        else:
            anomalies, clean_df = validate_meter_readings(clean_df)
    else:
        anomalies, clean_df = validate_meter_readings(clean_df)
    
    params_list = []
    for _, row in clean_df.iterrows():
        existing = execute_query(
            "SELECT id FROM meter_readings WHERE meter_id = ? AND reading_date = ? AND reading_time = ?",
            (row['meter_id'], row['reading_date'], row['reading_time'])
        )
        
        if existing:
            execute_query(
                """UPDATE meter_readings SET reading_value = ?, consumption = ?, 
                   equipment_type = ?, room_number = ?, building_name = ?, import_date = ?
                   WHERE meter_id = ? AND reading_date = ? AND reading_time = ?""",
                (row['reading_value'], row.get('consumption'), row['equipment_type'],
                 row['room_number'], row['building_name'], import_date,
                 row['meter_id'], row['reading_date'], row['reading_time']),
                fetch=False
            )
            updated += 1
        else:
            params_list.append((
                row['meter_id'], row['room_number'], row['building_name'],
                row['reading_date'], row['reading_time'], row['reading_value'],
                row.get('consumption'), import_date, row['equipment_type']
            ))
            inserted += 1
    
    if params_list:
        execute_many(
            """INSERT INTO meter_readings (meter_id, room_number, building_name, 
               reading_date, reading_time, reading_value, consumption, import_date, equipment_type)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            params_list
        )
    
    if anomalies:
        params = []
        for a in anomalies:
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
        click.echo(f"\n检测到 {len(anomalies)} 条异常记录，已保存到异常表")
    
    result = ImportResult("meters", total, inserted, updated, errors, error_details)
    print_import_result(result)
    
    if error_details and len(error_details) <= 10:
        click.echo("\n错误详情:")
        for err in error_details:
            click.echo(f"  - {err}")
    elif error_details:
        click.echo(f"\n错误详情（仅显示前10条，共{len(error_details)}条）:")
        for err in error_details[:10]:
            click.echo(f"  - {err}")


@import_cmd.command("prices")
@click.argument('file_path', type=click.Path(exists=True))
@click.option('--sheet', help='Excel工作表名称')
def import_prices(file_path, sheet):
    """导入电价文件"""
    init_db()
    
    try:
        df = read_file(file_path)
    except Exception as e:
        click.echo(f"读取文件失败: {e}", err=True)
        return
    
    column_mapping = {
        'period': ['period', '时段', '峰谷时段', '时段类型'],
        'start_time': ['start_time', '开始时间', '起始时间', 'start'],
        'end_time': ['end_time', '结束时间', '截止时间', 'end'],
        'price_per_kwh': ['price_per_kwh', '电价', '单价', '价格', 'price'],
        'season': ['season', '季节', '适用季节']
    }
    
    df = normalize_columns(df, column_mapping)
    
    required_cols = ['period', 'start_time', 'end_time', 'price_per_kwh']
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        click.echo(f"缺少必要列: {', '.join(missing)}", err=True)
        return
    
    total = len(df)
    inserted = 0
    updated = 0
    errors = 0
    error_details = []
    
    params_list = []
    for idx, row in df.iterrows():
        try:
            period = str(row['period']).strip()
            start_time = str(row['start_time']).strip()
            end_time = str(row['end_time']).strip()
            price_per_kwh = float(str(row['price_per_kwh']).strip())
            season = str(row.get('season', '全年')).strip() or '全年'
            
            if not period or not start_time or not end_time:
                errors += 1
                error_details.append(f"第{idx+2}行: 必要字段为空")
                continue
            
            try:
                datetime.strptime(start_time, "%H:%M")
            except ValueError:
                try:
                    dt = pd.to_datetime(start_time)
                    start_time = dt.strftime("%H:%M")
                except:
                    errors += 1
                    error_details.append(f"第{idx+2}行: 开始时间格式错误，应为HH:MM")
                    continue
            
            try:
                if end_time == '24:00':
                    end_time = '23:59'
                datetime.strptime(end_time, "%H:%M")
            except ValueError:
                try:
                    dt = pd.to_datetime(end_time)
                    end_time = dt.strftime("%H:%M")
                except:
                    errors += 1
                    error_details.append(f"第{idx+2}行: 结束时间格式错误，应为HH:MM")
                    continue
            
            existing = execute_query(
                "SELECT id FROM electricity_prices WHERE period = ? AND start_time = ? AND end_time = ? AND season = ?",
                (period, start_time, end_time, season)
            )
            
            if existing:
                execute_query(
                    "UPDATE electricity_prices SET price_per_kwh = ? WHERE period = ? AND start_time = ? AND end_time = ? AND season = ?",
                    (price_per_kwh, period, start_time, end_time, season),
                    fetch=False
                )
                updated += 1
            else:
                params_list.append((period, start_time, end_time, price_per_kwh, season))
                inserted += 1
            
        except Exception as e:
            errors += 1
            error_details.append(f"第{idx+2}行: {str(e)}")
    
    if params_list:
        execute_many(
            "INSERT INTO electricity_prices (period, start_time, end_time, price_per_kwh, season) VALUES (?, ?, ?, ?, ?)",
            params_list
        )
    
    result = ImportResult("prices", total, inserted, updated, errors, error_details)
    print_import_result(result)
    
    if error_details and len(error_details) <= 10:
        click.echo("\n错误详情:")
        for err in error_details:
            click.echo(f"  - {err}")
    elif error_details:
        click.echo(f"\n错误详情（仅显示前10条，共{len(error_details)}条）:")
        for err in error_details[:10]:
            click.echo(f"  - {err}")


def print_import_result(result: ImportResult):
    type_names = {
        'rooms': '房间清单',
        'meters': '电表读数',
        'prices': '电价文件'
    }
    
    click.echo(f"\n{'='*50}")
    click.echo(f"导入完成 - {type_names.get(result.type, result.type)}")
    click.echo(f"{'='*50}")
    
    headers = ["统计项", "数量"]
    rows = [
        ["总记录数", result.total],
        ["新增记录", result.inserted],
        ["更新记录", result.updated],
        ["错误记录", result.errors]
    ]
    print_table(headers, rows, min_width=15)
