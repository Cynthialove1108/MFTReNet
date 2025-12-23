"""
BREP 文本导出器使用示例
======================

演示如何使用 brep_text_exporter.py 将 BREP 模型的所有信息导出为文字描述
"""

from brep_text_exporter import BRepTextExporter
from pathlib import Path


def example_text_export():
    """示例1: 导出为纯文本格式"""
    print("=" * 80)
    print("示例1: 导出为纯文本格式")
    print("=" * 80)

    # 替换为你的 STEP 文件路径
    step_file = "path/to/your/model.step"

    # 创建导出器（默认为文本格式）
    exporter = BRepTextExporter(step_file, output_format="text")

    # 导出为文本
    text_content = exporter.export_to_text()

    # 打印部分内容
    print("\n导出的文本内容（前50行）:")
    print("-" * 80)
    lines = text_content.split('\n')
    for line in lines[:50]:
        print(line)
    print("...")

    # 保存到文件
    output_file = "brep_description.txt"
    exporter.save(output_file)
    print(f"\n完整描述已保存到: {output_file}")


def example_json_export():
    """示例2: 导出为 JSON 格式"""
    print("\n" + "=" * 80)
    print("示例2: 导出为 JSON 格式")
    print("=" * 80)

    # 替换为你的 STEP 文件路径
    step_file = "path/to/your/model.step"

    # 创建导出器（JSON格式）
    exporter = BRepTextExporter(step_file, output_format="json")

    # 导出为 JSON
    json_data = exporter.export_to_json()

    # 打印部分内容
    print("\n导出的 JSON 数据结构:")
    print("-" * 80)
    print(f"文件信息: {json_data.get('file_info', {})}")
    print(f"实体信息: {json_data.get('solid_info', {})}")
    print(f"拓扑统计: {json_data.get('topology', {})}")

    # 保存到文件
    output_file = "brep_description.json"
    exporter.save(output_file)
    print(f"\n完整描述已保存到: {output_file}")


def example_from_dataset():
    """示例3: 从数据集中导出一个实际的模型"""
    print("\n" + "=" * 80)
    print("示例3: 从数据集导出实际模型")
    print("=" * 80)

    # 查找数据集中的第一个 STEP 文件
    import glob

    step_files = glob.glob("data/**/*.step", recursive=True) + \
                 glob.glob("data/**/*.stp", recursive=True)

    if not step_files:
        print("未找到 STEP 文件，请检查 data 目录")
        return

    step_file = step_files[0]
    print(f"找到 STEP 文件: {step_file}")

    # 导出为文本
    exporter = BRepTextExporter(step_file, output_format="text")
    text_content = exporter.export_to_text()

    # 打印完整内容
    print("\n" + "=" * 80)
    print("完整 BREP 描述:")
    print("=" * 80)
    print(text_content)

    # 同时保存为 JSON
    json_exporter = BRepTextExporter(step_file, output_format="json")
    json_exporter.save(f"{Path(step_file).stem}_description.json")


def example_batch_export():
    """示例4: 批量导出多个模型"""
    print("\n" + "=" * 80)
    print("示例4: 批量导出多个模型")
    print("=" * 80)

    import glob
    from tqdm import tqdm

    # 查找所有 STEP 文件
    step_files = glob.glob("data/**/*.step", recursive=True) + \
                 glob.glob("data/**/*.stp", recursive=True)

    if not step_files:
        print("未找到 STEP 文件")
        return

    print(f"找到 {len(step_files)} 个 STEP 文件")

    # 创建输出目录
    output_dir = Path("brep_descriptions")
    output_dir.mkdir(exist_ok=True)

    # 批量处理
    for step_file in tqdm(step_files[:10], desc="导出进度"):  # 只处理前10个
        try:
            step_path = Path(step_file)

            # 导出为文本
            text_exporter = BRepTextExporter(step_file, output_format="text")
            text_output = output_dir / f"{step_path.stem}_text.txt"
            text_exporter.save(text_output)

            # 导出为 JSON
            json_exporter = BRepTextExporter(step_file, output_format="json")
            json_output = output_dir / f"{step_path.stem}_data.json"
            json_exporter.save(json_output)

        except Exception as e:
            print(f"处理 {step_file} 时出错: {e}")

    print(f"\n批量导出完成，结果保存在: {output_dir}")


def example_analyze_brep_structure():
    """示例5: 分析 BREP 结构并生成统计报告"""
    print("\n" + "=" * 80)
    print("示例5: BREP 结构分析")
    print("=" * 80)

    import glob
    import json

    step_files = glob.glob("data/**/*.step", recursive=True)

    if not step_files:
        print("未找到 STEP 文件")
        return

    statistics = {
        'total_models': 0,
        'avg_vertices': 0,
        'avg_edges': 0,
        'avg_faces': 0,
        'surface_types': {},
        'curve_types': {}
    }

    for step_file in step_files[:20]:  # 分析前20个
        try:
            exporter = BRepTextExporter(step_file, output_format="json")
            data = exporter.export_to_json()

            statistics['total_models'] += 1

            # 拓扑统计
            topology = data.get('topology', {})
            statistics['avg_vertices'] += topology.get('num_vertices', 0)
            statistics['avg_edges'] += topology.get('num_edges', 0)
            statistics['avg_faces'] += topology.get('num_faces', 0)

            # 曲面类型统计
            for face in data.get('faces', []):
                surf_type = face.get('surface_type', 'unknown')
                statistics['surface_types'][surf_type] = \
                    statistics['surface_types'].get(surf_type, 0) + 1

            # 曲线类型统计
            for edge in data.get('edges', []):
                if edge.get('has_curve'):
                    curve_type = edge.get('curve_type', 'unknown')
                    statistics['curve_types'][curve_type] = \
                        statistics['curve_types'].get(curve_type, 0) + 1

        except Exception as e:
            print(f"分析 {step_file} 时出错: {e}")

    # 计算平均值
    if statistics['total_models'] > 0:
        statistics['avg_vertices'] /= statistics['total_models']
        statistics['avg_edges'] /= statistics['total_models']
        statistics['avg_faces'] /= statistics['total_models']

    # 打印统计报告
    print("\nBREP 结构统计报告:")
    print("-" * 80)
    print(f"分析模型数量: {statistics['total_models']}")
    print(f"平均顶点数: {statistics['avg_vertices']:.2f}")
    print(f"平均边数: {statistics['avg_edges']:.2f}")
    print(f"平均面数: {statistics['avg_faces']:.2f}")

    print("\n曲面类型分布:")
    for surf_type, count in sorted(statistics['surface_types'].items(),
                                   key=lambda x: x[1], reverse=True):
        print(f"  {surf_type}: {count}")

    print("\n曲线类型分布:")
    for curve_type, count in sorted(statistics['curve_types'].items(),
                                    key=lambda x: x[1], reverse=True):
        print(f"  {curve_type}: {count}")

    # 保存统计报告
    with open('brep_statistics.json', 'w', encoding='utf-8') as f:
        json.dump(statistics, f, ensure_ascii=False, indent=2)

    print("\n统计报告已保存到: brep_statistics.json")


if __name__ == "__main__":
    print("BREP 文本导出器使用示例")
    print("=" * 80)

    # 运行示例（取消注释你想运行的示例）

    # example_text_export()           # 示例1: 文本格式导出
    # example_json_export()            # 示例2: JSON格式导出
    # example_from_dataset()           # 示例3: 从数据集导出
    # example_batch_export()           # 示例4: 批量导出
    # example_analyze_brep_structure() # 示例5: 结构分析

    print("\n请取消注释上面的示例代码来运行相应的示例")
    print("或者使用命令行:")
    print("  python brep_text_exporter.py <step_file> -f text")
    print("  python brep_text_exporter.py <step_file> -f json -o output.json")
