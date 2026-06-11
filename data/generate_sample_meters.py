import csv
import random
from datetime import datetime, timedelta

def generate_meter_data():
    rooms = [
        ('教学楼A', '101', '教室'),
        ('教学楼A', '102', '教室'),
        ('教学楼A', '103', '办公室'),
        ('教学楼A', '201', '实验室'),
        ('教学楼A', '202', '实验室'),
        ('教学楼A', '301', '会议室'),
        ('教学楼B', '101', '教室'),
        ('教学楼B', '102', '办公室'),
        ('教学楼B', '201', '实验室'),
        ('教学楼B', '202', '教室'),
        ('图书馆', '101', '阅览室'),
        ('图书馆', '201', '书库'),
        ('行政楼', '101', '办公室'),
        ('行政楼', '201', '会议室'),
        ('行政楼', '301', '办公室'),
        ('宿舍楼A', '101', '宿舍'),
        ('宿舍楼A', '201', '宿舍'),
        ('宿舍楼A', '301', '宿舍'),
        ('食堂', '101', '餐厅'),
        ('食堂', '201', '厨房'),
    ]
    
    base_consumption = {
        '教室': 30,
        '实验室': 80,
        '办公室': 15,
        '会议室': 10,
        '阅览室': 40,
        '书库': 10,
        '宿舍': 5,
        '餐厅': 50,
        '厨房': 100,
    }
    
    start_date = datetime(2025, 6, 1)
    end_date = datetime(2025, 6, 30)
    
    with open('data/meter_readings.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['电表编号', '房间号', '楼栋', '抄表日期', '抄表时间', '读数', '设备类型'])
        
        meter_readings = {}
        
        for building, room, usage in rooms:
            meter_id = f"{building}-{room}-M01"
            meter_readings[meter_id] = random.randint(1000, 5000)
        
        current_date = start_date
        while current_date <= end_date:
            date_str = current_date.strftime('%Y-%m-%d')
            
            is_weekend = current_date.weekday() >= 5
            
            for building, room, usage in rooms:
                meter_id = f"{building}-{room}-M01"
                base = base_consumption.get(usage, 20)
                
                for hour in [8, 12, 18, 22]:
                    time_str = f"{hour:02d}:00"
                    
                    factor = 1.0
                    if is_weekend and usage in ['教室', '实验室', '办公室']:
                        factor = 0.3
                    elif hour >= 22 or hour < 6:
                        factor = 0.2
                    elif 10 <= hour <= 14 or 18 <= hour <= 21:
                        factor = 1.3
                    
                    consumption = base * factor * (0.8 + random.random() * 0.4)
                    meter_readings[meter_id] += consumption
                    
                    if random.random() < 0.02:
                        consumption = base * 3
                        meter_readings[meter_id] += consumption
                    
                    if random.random() < 0.01 and hour == 8:
                        continue
                    
                    writer.writerow([
                        meter_id,
                        room,
                        building,
                        date_str,
                        time_str,
                        round(meter_readings[meter_id], 2),
                        '综合'
                    ])
            
            current_date += timedelta(days=1)
    
    print("示例电表读数数据已生成: data/meter_readings.csv")

if __name__ == '__main__':
    generate_meter_data()
