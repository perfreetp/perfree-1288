import click
from .core.database import init_db
from .commands.import_cmd import import_cmd
from .commands.check_cmd import check_cmd
from .commands.rank_cmd import rank_cmd
from .commands.peak_cmd import peak_cmd
from .commands.compare_cmd import compare_cmd
from .commands.suggest_cmd import suggest_cmd
from .commands.report_cmd import report_cmd


@click.group()
@click.version_option(version='1.0.0', prog_name='energy-inspector')
def cli():
    """
    楼宇能耗巡检助手
    
    供学校或园区能源管理员在电脑上批量检查多栋楼的用电数据。
    
    命令列表:
      import   导入电表读数、房间清单和电价文件
      check    校验缺失、重复、突增和反向读数
      rank     按楼栋、楼层、用途统计能耗排名
      peak     分析峰谷负荷、最大需量和可错峰时段
      compare  对比上周、去年同期和同类房间
      suggest  输出空调、照明、实验设备的节能建议
      report   生成巡检摘要、异常明细、整改清单和通知文本
    
    所有命令都支持 --help 查看详细帮助。
    """
    init_db()


cli.add_command(import_cmd)
cli.add_command(check_cmd)
cli.add_command(rank_cmd)
cli.add_command(peak_cmd)
cli.add_command(compare_cmd)
cli.add_command(suggest_cmd)
cli.add_command(report_cmd)


def main():
    cli()


if __name__ == '__main__':
    main()
