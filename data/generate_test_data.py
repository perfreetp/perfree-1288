import pandas as pd
import random
from datetime import datetime, timedelta

random.seed(42)

buildings = {
    '教学楼A': ['101', '102', '201', '202'],
    '实验楼B': ['101', '102', '201', '202'],
    '办公楼C': ['101', '102', '201', '202'],
    '宿舍楼D': ['101', '102', '201', '202'],
    '食堂E': ['101', '102'],
    '体育馆F': ['101', '102'],
    '图书馆G': ['101', '102']
}

usages = {
    '教学楼A': '教室',
    '实验楼B': '实验室',
    '办公楼C': '办公室',
    '宿舍楼D': '宿舍',
    '食堂E': '食堂',
    '体育馆F': '体育',
    '图书馆G': '图书馆'
}

equipment_types = {
    '教学楼A': '照明+空调',
    '实验楼B': '实验设备',
    '办公楼C': '办公设备',
    '宿舍楼D': '照明+空调',
    '食堂E': '厨房设备',
    '体育馆F': '照明+空调',
    '图书馆G': '照明+空调'
}

base_values = {
    '教学楼A': 10000,
    '实验楼B': 15000,
    '办公楼C': 8000,
    '宿舍楼D': 12000,
    '食堂E': 6000,
    '体育馆F': 5000,
    '图书馆G': 7000
}

meter_counter = 1

def generate_day_data(date_str, reading_times, meter_data):
    global meter_counter
    records = []
    
    for building, rooms in buildings.items():
        base = base_values[building]
        usage = usages[building]
        equipment = equipment_types[building]
        
        for room in rooms:
            key = f"{building}_{room}"
            if key not in meter_data:
                meter_data[key] = {
                    'meter_id': f'M{meter_counter:04d}',
                    'current_value': base + random.uniform(-500, 500),
                    'usage': usage,
                    'equipment': equipment
                }
                meter_counter += 1
            
            meter_info = meter_data[key]
            
            for time_str in reading_times:
                hour = int(time_str.split(':')[0])
                if 8 <= hour < 18:
                    increment = random.uniform(80, 150)
                elif 18 <= hour < 22:
                    increment = random.uniform(40, 80)
                else:
                    increment = random.uniform(10, 30)
                
                meter_info['current_value'] += increment
                
                records.append({
                    'meter_id': meter_info['meter_id'],
                    'room_number': room,
                    'building_name': building,
                    'reading_date': date_str,
                    'reading_time': time_str,
                    'reading_value': round(meter_info['current_value'], 2),
                    'equipment_type': meter_info['equipment']
                })
    
    return records

def generate_rooms():
    room_records = []
    areas = {'101': 80, '102': 75, '201': 85, '202': 90}
    floors = {'101': 1, '102': 1, '201': 2, '202': 2}
    
    for building, rooms in buildings.items():
        for room in rooms:
            room_records.append({
                'room_number': room,
                'building_name': building,
                'floor': floors[room],
                'area': areas[room],
                'usage': usages[building],
                'capacity': 30
            })
    
    return pd.DataFrame(room_records)

reading_times_day1 = ['06:00', '12:00', '18:00', '22:00']
reading_times_day2 = ['06:00', '12:00', '18:00', '22:00']

meter_data = {}

print("生成房间清单...")
rooms_df = generate_rooms()
rooms_df.to_csv('data/rooms_test.csv', index=False, encoding='utf-8-sig')
print(f"生成 {len(rooms_df)} 个房间")

print("\n生成6月1日电表读数...")
day1_data = generate_day_data('2026-06-01', reading_times_day1, meter_data)
day1_df = pd.DataFrame(day1_data)
day1_df.to_csv('data/meter_readings_20260601.csv', index=False, encoding='utf-8-sig')
print(f"生成 {len(day1_df)} 条记录")

print("\n生成6月2日电表读数...")
day2_data = generate_day_data('2026-06-02', reading_times_day2, meter_data)
day2_df = pd.DataFrame(day2_data)
day2_df.to_csv('data/meter_readings_20260602.csv', index=False, encoding='utf-8-sig')
print(f"生成 {len(day2_df)} 条记录")

print("\n生成电价文件...")
prices = [
    {'season': '全年', 'start_time': '08:00', 'end_time': '12:00', 'period': '高峰', 'price_per_kwh': 1.20},
    {'season': '全年', 'start_time': '12:00', 'end_time': '18:00', 'period': '平段', 'price_per_kwh': 0.80},
    {'season': '全年', 'start_time': '18:00', 'end_time': '22:00', 'period': '高峰', 'price_per_kwh': 1.20},
    {'season': '全年', 'start_time': '22:00', 'end_time': '23:59', 'period': '谷段', 'price_per_kwh': 0.40},
    {'season': '全年', 'start_time': '00:00', 'end_time': '08:00', 'period': '谷段', 'price_per_kwh': 0.40},
]
prices_df = pd.DataFrame(prices)
prices_df.to_csv('data/prices_test.csv', index=False, encoding='utf-8-sig')
print(f"生成 {len(prices_df)} 条电价记录")

print("\n测试数据生成完成！")
print("\n数据说明:")
print("- 每天4个抄表时间点: 06:00, 12:00, 18:00, 22:00")
print("- 6月1日电表初始读数从约5000-15000kWh开始")
print("- 6月2日读数在6月1日基础上继续累加")
print("- 白天(8-18点)每时段耗电80-150kWh，晚间(18-22点)40-80kWh，夜间(22-6点)10-30kWh")
