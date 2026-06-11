import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Tuple
from .models import RankItem, PeakAnalysis, CompareResult, Suggestion
from .database import read_to_dataframe


def get_filtered_data(start_date: str = None, end_date: str = None, 
                      building: str = None, room: str = None,
                      usage: str = None, floor: int = None) -> pd.DataFrame:
    query = """
        SELECT mr.*, r.usage, r.area, r.floor
        FROM meter_readings mr
        LEFT JOIN rooms r ON mr.room_number = r.room_number AND mr.building_name = r.building_name
        WHERE 1=1
    """
    params = []
    
    if start_date:
        query += " AND mr.reading_date >= ?"
        params.append(start_date)
    if end_date:
        query += " AND mr.reading_date <= ?"
        params.append(end_date)
    if building:
        query += " AND mr.building_name = ?"
        params.append(building)
    if room:
        query += " AND mr.room_number = ?"
        params.append(room)
    if usage:
        query += " AND r.usage = ?"
        params.append(usage)
    if floor:
        query += " AND r.floor = ?"
        params.append(floor)
    
    df = read_to_dataframe(query, params)
    return df


def calculate_ranking(df: pd.DataFrame, group_by: str = "building", 
                      threshold: float = 0) -> List[RankItem]:
    if df.empty:
        return []
    
    price_df = read_to_dataframe("SELECT * FROM electricity_prices")
    
    def get_price(time_str):
        hour = int(time_str.split(':')[0])
        if not price_df.empty:
            for _, p in price_df.iterrows():
                start_h = int(p['start_time'].split(':')[0])
                end_h = int(p['end_time'].split(':')[0])
                if start_h <= hour < end_h:
                    return p['price_per_kwh']
        return 0.8
    
    df['price'] = df['reading_time'].apply(get_price)
    df['cost'] = df['consumption'] * df['price']
    
    group_cols = {
        'building': 'building_name',
        'floor': ['building_name', 'floor'],
        'usage': 'usage',
        'room': ['building_name', 'room_number']
    }
    
    col = group_cols.get(group_by, 'building_name')
    
    if isinstance(col, list):
        grouped = df.groupby(col).agg({
            'consumption': 'sum',
            'cost': 'sum',
            'area': 'mean'
        }).reset_index()
        grouped['name'] = grouped[col[0]].astype(str) + '-' + grouped[col[1]].astype(str)
    else:
        grouped = df.groupby(col).agg({
            'consumption': 'sum',
            'cost': 'sum',
            'area': 'mean'
        }).reset_index()
        grouped['name'] = grouped[col]
    
    if threshold > 0:
        grouped = grouped[grouped['consumption'] >= threshold]
    
    grouped = grouped.sort_values('consumption', ascending=False).reset_index(drop=True)
    
    results = []
    for idx, row in grouped.iterrows():
        area_norm = row['consumption'] / row['area'] if pd.notna(row['area']) and row['area'] > 0 else None
        results.append(RankItem(
            rank=idx + 1,
            name=row['name'],
            group_by=group_by,
            total_consumption=round(row['consumption'], 2),
            total_cost=round(row['cost'], 2),
            area_normalized=round(area_norm, 2) if area_norm else None
        ))
    
    return results


def analyze_peak(df: pd.DataFrame) -> List[PeakAnalysis]:
    if df.empty:
        return []
    
    results = []
    
    df['datetime'] = pd.to_datetime(df['reading_date'] + ' ' + df['reading_time'])
    df['hour'] = df['datetime'].dt.hour
    
    for date in sorted(df['reading_date'].unique()):
        day_df = df[df['reading_date'] == date]
        
        hour_avg = day_df.groupby('hour')['consumption'].mean()
        available_hours = sorted(hour_avg.index.tolist())
        
        if not available_hours:
            continue
        
        peak_hour = hour_avg.idxmax()
        valley_hour = hour_avg.idxmin()
        peak_load = hour_avg.max()
        valley_load = hour_avg.min()
        avg_load = hour_avg.mean()
        
        std = hour_avg.std() if len(hour_avg) > 1 else 0
        
        peak_periods = []
        valley_periods = []
        for h in available_hours:
            if std > 0 and hour_avg[h] > avg_load + std * 0.5:
                peak_periods.append(f"{h:02d}:00-{h+1:02d}:00")
            if std > 0 and hour_avg[h] < avg_load - std * 0.3:
                valley_periods.append(f"{h:02d}:00-{h+1:02d}:00")
        
        shiftable = []
        if std > 0:
            for h in available_hours:
                if hour_avg[h] > avg_load + std * 0.3:
                    possible_valleys = [v for v in available_hours if hour_avg[v] < avg_load - std * 0.2 and abs(v - h) > 4]
                    if possible_valleys:
                        best_valley = min(possible_valleys, key=lambda v: abs(v - h))
                        shiftable.append({
                            'peak_period': f"{h:02d}:00-{h+1:02d}:00",
                            'suggested_valley': f"{best_valley:02d}:00-{best_valley+1:02d}:00",
                            'load_reduction_potential': round(hour_avg[h] - avg_load, 2)
                        })
        
        max_demand = day_df.groupby('datetime')['consumption'].sum().max()
        
        results.append(PeakAnalysis(
            date=date,
            peak_load=round(peak_load, 2),
            peak_time=f"{peak_hour:02d}:00",
            valley_load=round(valley_load, 2),
            valley_time=f"{valley_hour:02d}:00",
            average_load=round(avg_load, 2),
            peak_valley_diff=round(peak_load - valley_load, 2),
            max_demand=round(max_demand, 2),
            peak_periods=peak_periods,
            valley_periods=valley_periods,
            shiftable_periods=shiftable
        ))
    
    return results


def compare_with_history(df: pd.DataFrame, group_by: str = "building") -> List[CompareResult]:
    if df.empty:
        return []
    
    all_data = read_to_dataframe("""
        SELECT mr.*, r.usage, r.area, r.floor
        FROM meter_readings mr
        LEFT JOIN rooms r ON mr.room_number = r.room_number AND mr.building_name = r.building_name
    """)
    
    if all_data.empty:
        return []
    
    all_data['datetime'] = pd.to_datetime(all_data['reading_date'] + ' ' + all_data['reading_time'])
    
    max_date = pd.to_datetime(df['reading_date'].max())
    start_date = pd.to_datetime(df['reading_date'].min())
    
    last_week_start = start_date - timedelta(days=7)
    last_week_end = max_date - timedelta(days=7)
    
    last_year_start = start_date - timedelta(days=365)
    last_year_end = max_date - timedelta(days=365)
    
    group_cols = {
        'building': 'building_name',
        'floor': ['building_name', 'floor'],
        'usage': 'usage',
        'room': ['building_name', 'room_number']
    }
    
    col = group_cols.get(group_by, 'building_name')
    
    def group_sum(data):
        if data.empty:
            return {}
        if isinstance(col, list):
            g = data.groupby(col)['consumption'].sum().reset_index()
            g['key'] = g[col[0]].astype(str) + '-' + g[col[1]].astype(str)
            return dict(zip(g['key'], g['consumption']))
        else:
            g = data.groupby(col)['consumption'].sum()
            return g.to_dict()
    
    current = group_sum(df)
    
    last_week_data = all_data[
        (all_data['datetime'] >= last_week_start) & 
        (all_data['datetime'] <= last_week_end)
    ]
    last_week = group_sum(last_week_data)
    
    last_year_data = all_data[
        (all_data['datetime'] >= last_year_start) & 
        (all_data['datetime'] <= last_year_end)
    ]
    last_year = group_sum(last_year_data)
    
    results = []
    
    if isinstance(col, list):
        grouped = df.groupby(col).agg({'consumption': 'sum', 'usage': 'first'}).reset_index()
        grouped['name'] = grouped[col[0]].astype(str) + '-' + grouped[col[1]].astype(str)
    else:
        grouped = df.groupby(col).agg({'consumption': 'sum', 'usage': 'first'}).reset_index()
        grouped['name'] = grouped[col]
    
    usage_avg = {}
    if group_by != 'usage':
        for usage in df['usage'].dropna().unique():
            usage_data = df[df['usage'] == usage]
            if not usage_data.empty:
                if isinstance(col, list):
                    usage_avg[usage] = usage_data.groupby(col)['consumption'].sum().mean()
                else:
                    usage_avg[usage] = usage_data.groupby(col)['consumption'].sum().mean()
    
    for _, row in grouped.iterrows():
        name = row['name']
        curr = current.get(name, 0)
        lw = last_week.get(name, 0)
        ly = last_year.get(name, 0)
        usage = row.get('usage', '')
        
        same_type_avg = usage_avg.get(usage, curr)
        
        results.append(CompareResult(
            name=name,
            group_by=group_by,
            current_consumption=round(curr, 2),
            last_week_consumption=round(lw, 2),
            last_year_consumption=round(ly, 2),
            same_type_avg=round(same_type_avg, 2),
            vs_last_week_pct=round(((curr - lw) / lw * 100) if lw > 0 else 0, 1),
            vs_last_year_pct=round(((curr - ly) / ly * 100) if ly > 0 else 0, 1),
            vs_same_type_pct=round(((curr - same_type_avg) / same_type_avg * 100) if same_type_avg > 0 else 0, 1)
        ))
    
    return results


def generate_suggestions(df: pd.DataFrame) -> List[Suggestion]:
    suggestions = []
    
    if df.empty:
        return suggestions
    
    price_df = read_to_dataframe("SELECT * FROM electricity_prices")
    
    avg_price = 0.8
    if not price_df.empty:
        avg_price = price_df['price_per_kwh'].mean()
    
    df['datetime'] = pd.to_datetime(df['reading_date'] + ' ' + df['reading_time'])
    df['hour'] = df['datetime'].dt.hour
    df['is_peak'] = df['hour'].apply(lambda x: 8 <= x < 22)
    
    building_room_total = df.groupby(['building_name', 'room_number'])['consumption'].sum().to_dict()
    
    for (building, room), room_df in df.groupby(['building_name', 'room_number']):
        baseline = building_room_total.get((building, room), 0)
        if baseline == 0:
            continue
        
        usage = room_df['usage'].iloc[0] if 'usage' in room_df.columns else '未知'
        area = room_df['area'].iloc[0] if 'area' in room_df.columns and pd.notna(room_df['area'].iloc[0]) else 0
        
        if area > 0:
            per_area = baseline / area
            if per_area > 15:
                saving = (per_area - 10) * area * 0.3
                suggestions.append(Suggestion(
                    category="空调",
                    room_number=room,
                    building_name=building,
                    suggestion=f"单位面积能耗{per_area:.1f}kWh/m²偏高，建议检查空调温度设置（建议26°C）和门窗密封",
                    potential_saving_kwh=round(saving, 2),
                    potential_saving_yuan=round(saving * avg_price, 2),
                    priority="高",
                    implementation_difficulty="低",
                    baseline_consumption=round(baseline, 2)
                ))
        
        night_usage = room_df[(room_df['hour'] >= 22) | (room_df['hour'] < 6)]['consumption'].sum()
        day_usage = room_df[(room_df['hour'] >= 8) & (room_df['hour'] < 22)]['consumption'].sum()
        
        if day_usage > 0 and night_usage / day_usage > 0.3:
            suggestions.append(Suggestion(
                category="照明",
                room_number=room,
                building_name=building,
                suggestion=f"夜间能耗占比{night_usage/day_usage*100:.0f}%过高，建议检查是否有无人时灯未关，可安装智能开关",
                potential_saving_kwh=round(night_usage * 0.5, 2),
                potential_saving_yuan=round(night_usage * 0.5 * avg_price, 2),
                priority="中",
                implementation_difficulty="低",
                baseline_consumption=round(baseline, 2)
            ))
        
        peak_usage = room_df[room_df['is_peak']]['consumption'].sum()
        total_usage = room_df['consumption'].sum()
        if total_usage > 0 and peak_usage / total_usage > 0.75:
            suggestions.append(Suggestion(
                category="实验设备",
                room_number=room,
                building_name=building,
                suggestion=f"尖峰时段能耗占比{peak_usage/total_usage*100:.0f}%过高，建议将部分非紧急实验设备调整到谷段或平段运行",
                potential_saving_kwh=round(peak_usage * 0.1, 2),
                potential_saving_yuan=round(peak_usage * 0.1 * avg_price, 2),
                priority="中",
                implementation_difficulty="中",
                baseline_consumption=round(baseline, 2)
            ))
        
        if usage in ['实验室', '实验']:
            equipment_hourly = room_df.groupby('hour')['consumption'].mean()
            if len(equipment_hourly) > 0:
                off_hours = [h for h in range(20, 24)] + [h for h in range(0, 7)]
                off_hour_avg = equipment_hourly[equipment_hourly.index.isin(off_hours)].mean()
                work_hour_avg = equipment_hourly[equipment_hourly.index.isin(range(8, 20))].mean()
                if work_hour_avg > 0 and off_hour_avg / work_hour_avg > 0.4:
                    suggestions.append(Suggestion(
                        category="实验设备",
                        room_number=room,
                        building_name=building,
                        suggestion=f"实验室非工作时间设备待机能耗较高，建议建立设备关机检查制度，或安装智能插座",
                        potential_saving_kwh=round(off_hour_avg * 10 * 30, 2),
                        potential_saving_yuan=round(off_hour_avg * 10 * 30 * avg_price, 2),
                        priority="高",
                        implementation_difficulty="低",
                        baseline_consumption=round(baseline, 2)
                    ))
    
    return suggestions
