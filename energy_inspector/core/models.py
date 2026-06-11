from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List, Dict
import pandas as pd


@dataclass
class Building:
    name: str
    address: str = ""
    total_floors: int = 0
    built_year: int = 0


@dataclass
class Room:
    room_number: str
    building_name: str
    floor: int
    usage: str
    area: float = 0.0
    capacity: int = 0


@dataclass
class ElectricityPrice:
    period: str
    start_time: str
    end_time: str
    price_per_kwh: float
    season: str = "全年"


@dataclass
class MeterReading:
    meter_id: str
    room_number: str
    building_name: str
    reading_date: str
    reading_time: str
    reading_value: float
    consumption: Optional[float] = None
    equipment_type: str = "综合"


@dataclass
class Anomaly:
    meter_id: str
    room_number: str
    building_name: str
    reading_date: str
    reading_time: str
    anomaly_type: str
    description: str
    severity: str
    reading_value: Optional[float] = None
    expected_value: Optional[float] = None


@dataclass
class ImportResult:
    type: str
    total: int
    inserted: int
    updated: int
    errors: int
    error_details: List[str]


@dataclass
class CheckResult:
    total_records: int
    missing_records: int
    duplicate_records: int
    spike_records: int
    reverse_records: int
    anomalies: List[Anomaly]


@dataclass
class RankItem:
    rank: int
    name: str
    group_by: str
    total_consumption: float
    total_cost: float
    area_normalized: Optional[float]
    unit: str = "kWh"


@dataclass
class PeakAnalysis:
    date: str
    peak_load: float
    peak_time: str
    valley_load: float
    valley_time: str
    average_load: float
    peak_valley_diff: float
    max_demand: float
    peak_periods: List[str]
    valley_periods: List[str]
    shiftable_periods: List[Dict]


@dataclass
class CompareResult:
    name: str
    group_by: str
    current_consumption: float
    last_week_consumption: float
    last_year_consumption: float
    same_type_avg: float
    vs_last_week_pct: float
    vs_last_year_pct: float
    vs_same_type_pct: float


@dataclass
class Suggestion:
    category: str
    room_number: str
    building_name: str
    suggestion: str
    potential_saving_kwh: float
    potential_saving_yuan: float
    priority: str
    implementation_difficulty: str
    baseline_consumption: Optional[float] = None


@dataclass
class Report:
    summary: Dict
    anomalies: List[Anomaly]
    rectification_list: List[Suggestion]
    notification_text: str
    generated_at: str
