import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Tuple
from .models import Anomaly


def validate_meter_readings(df: pd.DataFrame, spike_threshold: float = 2.0) -> Tuple[List[Anomaly], pd.DataFrame]:
    anomalies = []
    
    if df.empty:
        return anomalies, df
    
    df = df.sort_values(['building_name', 'room_number', 'meter_id', 'reading_date', 'reading_time']).copy()
    
    df['previous_value'] = df.groupby(['building_name', 'room_number', 'meter_id'])['reading_value'].shift(1)
    df['previous_date'] = df.groupby(['building_name', 'room_number', 'meter_id'])['reading_date'].shift(1)
    
    df['consumption'] = df.apply(
        lambda row: row['reading_value'] - row['previous_value'] 
        if pd.notna(row['previous_value']) and row['reading_value'] >= row['previous_value']
        else row['reading_value'], axis=1
    )
    
    for idx, row in df.iterrows():
        meter_id = row['meter_id']
        room = row['room_number']
        building = row['building_name']
        date = row['reading_date']
        time = row['reading_time']
        
        if pd.isna(row['reading_value']):
            anomalies.append(Anomaly(
                meter_id=meter_id, room_number=room, building_name=building,
                reading_date=date, reading_time=time,
                anomaly_type="缺失读数", description="电表读数为空",
                severity="高"
            ))
            continue
        
        if pd.notna(row['previous_value']):
            if row['reading_value'] < row['previous_value']:
                anomalies.append(Anomaly(
                    meter_id=meter_id, room_number=room, building_name=building,
                    reading_date=date, reading_time=time,
                    anomaly_type="反向读数",
                    description=f"读数{row['reading_value']:.2f}小于上次读数{row['previous_value']:.2f}",
                    severity="高", reading_value=row['reading_value'],
                    expected_value=row['previous_value']
                ))
        
        if pd.notna(row['previous_value']) and row['reading_value'] >= row['previous_value']:
            group = df[(df['building_name'] == building) & 
                      (df['room_number'] == room) & 
                      (df['meter_id'] == meter_id)]
            if len(group) > 3:
                normal_consumptions = group['consumption'][group['consumption'] > 0].dropna()
                if len(normal_consumptions) > 3:
                    mean_cons = normal_consumptions.mean()
                    std_cons = normal_consumptions.std()
                    if std_cons > 0 and row['consumption'] > mean_cons + spike_threshold * std_cons:
                        anomalies.append(Anomaly(
                            meter_id=meter_id, room_number=room, building_name=building,
                            reading_date=date, reading_time=time,
                            anomaly_type="突增异常",
                            description=f"消费量{row['consumption']:.2f}kWh超过正常范围（均值{mean_cons:.2f}kWh）",
                            severity="中", reading_value=row['consumption'],
                            expected_value=mean_cons
                        ))
    
    duplicates = df[df.duplicated(subset=['meter_id', 'reading_date', 'reading_time'], keep=False)]
    for _, row in duplicates.iterrows():
        anomalies.append(Anomaly(
            meter_id=row['meter_id'], room_number=row['room_number'],
            building_name=row['building_name'],
            reading_date=row['reading_date'], reading_time=row['reading_time'],
            anomaly_type="重复记录",
            description=f"存在多条相同表号{row['meter_id']}在{row['reading_date']} {row['reading_time']}的记录",
            severity="中", reading_value=row['reading_value']
        ))
    
    df = df.drop_duplicates(subset=['meter_id', 'reading_date', 'reading_time'], keep='first')
    
    return anomalies, df


def check_missing_periods(df: pd.DataFrame, expected_interval_hours: int = 24) -> List[Anomaly]:
    anomalies = []
    if df.empty:
        return anomalies
    
    df = df.sort_values(['building_name', 'room_number', 'meter_id', 'reading_date', 'reading_time'])
    
    for (building, room, meter_id), group in df.groupby(['building_name', 'room_number', 'meter_id']):
        group = group.sort_values(['reading_date', 'reading_time'])
        for i in range(1, len(group)):
            curr_dt = datetime.strptime(
                f"{group.iloc[i]['reading_date']} {group.iloc[i]['reading_time']}", 
                "%Y-%m-%d %H:%M"
            )
            prev_dt = datetime.strptime(
                f"{group.iloc[i-1]['reading_date']} {group.iloc[i-1]['reading_time']}", 
                "%Y-%m-%d %H:%M"
            )
            diff_hours = (curr_dt - prev_dt).total_seconds() / 3600
            
            if diff_hours > expected_interval_hours * 1.5 and diff_hours < expected_interval_hours * 30:
                anomalies.append(Anomaly(
                    meter_id=meter_id, room_number=room, building_name=building,
                    reading_date=group.iloc[i]['reading_date'],
                    reading_time=group.iloc[i]['reading_time'],
                    anomaly_type="缺失记录",
                    description=f"与上次记录间隔{diff_hours:.1f}小时，超过预期{expected_interval_hours}小时",
                    severity="低"
                ))
    
    return anomalies
