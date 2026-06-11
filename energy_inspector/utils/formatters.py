from typing import List, Any
from colorama import Fore, Style, init

init()


def print_table(headers: List[str], rows: List[List[Any]], 
                min_width: int = 15, show_index: bool = False) -> None:
    if not rows:
        print("无数据")
        return
    
    all_rows = [headers] + rows
    col_widths = [max(len(str(cell)) for cell in col) for col in zip(*all_rows)]
    col_widths = [max(w, min_width) for w in col_widths]
    
    if show_index:
        col_widths = [5] + col_widths
        headers = ["#"] + headers
    
    separator = "+" + "+".join("-" * (w + 2) for w in col_widths) + "+"
    
    def format_row(cells):
        return "|" + "|".join(f" {str(cell):<{w}} " for cell, w in zip(cells, col_widths)) + "|"
    
    print(separator)
    print(format_row(headers))
    print(separator)
    for i, row in enumerate(rows, 1):
        if show_index:
            row = [i] + row
        formatted_cells = []
        for cell, w in zip(row, col_widths):
            if isinstance(cell, (int, float)):
                formatted_cells.append(f" {cell:>{w-1}} ")
            else:
                formatted_cells.append(f" {str(cell):<{w}} ")
        print("|" + "|".join(formatted_cells) + "|")
    print(separator)


def print_severity(text: str, severity: str) -> None:
    colors = {
        "高": Fore.RED,
        "中": Fore.YELLOW,
        "低": Fore.GREEN
    }
    color = colors.get(severity, Fore.WHITE)
    print(f"{color}{text}{Style.RESET_ALL}")


def print_priority(text: str, priority: str) -> None:
    colors = {
        "高": Fore.RED,
        "中": Fore.YELLOW,
        "低": Fore.GREEN
    }
    color = colors.get(priority, Fore.WHITE)
    print(f"{color}{text}{Style.RESET_ALL}")


def print_trend(value: float, is_good_when_negative: bool = True) -> str:
    if value > 0:
        if is_good_when_negative:
            return f"{Fore.RED}▲ {value:+.1f}%{Style.RESET_ALL}"
        else:
            return f"{Fore.GREEN}▲ {value:+.1f}%{Style.RESET_ALL}"
    elif value < 0:
        if is_good_when_negative:
            return f"{Fore.GREEN}▼ {value:+.1f}%{Style.RESET_ALL}"
        else:
            return f"{Fore.RED}▼ {value:+.1f}%{Style.RESET_ALL}"
    else:
        return f"  {value:.1f}%"


def print_bar(value: float, max_value: float, width: int = 20) -> str:
    if max_value == 0:
        return "░" * width
    filled = int(value / max_value * width)
    return "█" * filled + "░" * (width - filled)


def format_kwh(value: float) -> str:
    if value >= 10000000:
        return f"{value/10000:.2f} 万kWh"
    elif value >= 10000:
        return f"{value/10000:.2f} 万kWh"
    elif value >= 1000:
        return f"{value:,.0f} kWh"
    else:
        return f"{value:.2f} kWh"


def format_yuan(value: float) -> str:
    if value >= 10000:
        return f"{value/10000:.2f} 万元"
    elif value >= 1000:
        return f"{value:,.0f} 元"
    else:
        return f"{value:.2f} 元"


def get_season(date_str: str) -> str:
    from datetime import datetime
    month = datetime.strptime(date_str, "%Y-%m-%d").month
    if month in [12, 1, 2]:
        return "冬季"
    elif month in [3, 4, 5]:
        return "春季"
    elif month in [6, 7, 8]:
        return "夏季"
    else:
        return "秋季"
