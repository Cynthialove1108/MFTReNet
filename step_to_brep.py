"""
STEP文件到BREP模型转换模块

这个模块提供了从STEP文件读取和生成BREP（Boundary Representation）模型的功能。
使用了OpenCascade (OCC) 库进行3D CAD数据处理。

主要功能：
1. 从STEP文件加载3D模型为BREP表示
2. 从STEP文件加载模型并保留面的属性信息（如名称、ID等）
3. 将BREP模型保存回STEP文件格式

提取自MFTReNet项目的以下文件：
- utils/occwl/compound.py
- data_creation/Utils/shape.py
- utils/occwl/io.py
"""

from OCC.Core.TopoDS import TopoDS_Compound
from OCC.Extend.DataExchange import read_step_file, list_of_shapes_to_compound
from OCC.Core.STEPControl import STEPControl_Reader, STEPControl_Writer, STEPControl_AsIs
from OCC.Core.Interface import Interface_Static_SetCVal
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import (
    TopAbs_FACE,
    TopAbs_EDGE,
    TopAbs_SHELL,
    TopAbs_SOLID,
    TopAbs_COMPOUND,
    TopAbs_COMPSOLID
)
from OCC.Core.StepRepr import StepRepr_RepresentationItem
from OCC.Core.TopLoc import TopLoc_Location
from OCC.Core.STEPConstruct import stepconstruct_FindEntity
from OCC.Core.TCollection import TCollection_HAsciiString
from OCC.Extend.TopologyUtils import TopologyExplorer


class STEPToBREP:
    """
    STEP文件到BREP模型的转换器

    这个类封装了从STEP文件读取3D CAD模型并生成BREP表示的核心功能。
    BREP (Boundary Representation) 是一种通过边界表示3D实体的方法。
    """

    @staticmethod
    def load_step_file(filename, verbosity=False):
        """
        从STEP文件加载3D模型为单个复合体（Compound）

        这是最基础的STEP文件加载方法，返回包含所有几何体的复合形状。

        工作原理：
        1. 使用OCC的read_step_file读取STEP文件
        2. 将所有形状合并为一个TopoDS_Compound对象
        3. TopoDS_Compound可以包含多个实体、面、边等拓扑元素

        参数:
            filename (str or pathlib.Path): STEP文件路径
            verbosity (bool): 是否打印详细的加载信息

        返回:
            TopoDS_Compound: OpenCascade的复合形状对象，包含完整的BREP模型

        示例:
            >>> shape = STEPToBREP.load_step_file("model.step")
            >>> # shape现在包含了model.step中的所有几何信息
        """
        # read_step_file是OCC提供的便捷函数，处理STEP文件的底层解析
        shp = read_step_file(str(filename), as_compound=True, verbosity=verbosity)

        # 确保返回的是复合体类型
        if not isinstance(shp, TopoDS_Compound):
            shp, success = list_of_shapes_to_compound([shp])
            assert success, "无法将形状转换为复合体"

        return shp

    @staticmethod
    def load_step_with_face_attributes(step_filename):
        """
        从STEP文件加载模型，并提取面的属性信息

        这个方法不仅读取几何信息，还会提取每个面、边、实体等的元数据。
        在STEP文件中，可以为各个拓扑元素（面、边等）指定名称等属性。

        工作原理：
        1. 创建STEPControl_Reader来读取STEP文件
        2. 使用TransferReader获取STEP文件的传输读取器
        3. 读取文件并传输根对象到OCC内部表示
        4. 遍历所有拓扑类型（面、边、壳、实体等）
        5. 对每个拓扑元素，从STEP实体中提取属性（如名称）
        6. 建立OCC形状到属性的映射关系

        参数:
            step_filename (str): STEP文件路径

        返回:
            tuple: (TopoDS_Compound, dict)
                - TopoDS_Compound: 包含所有几何体的复合形状
                - dict: 形状到属性的映射，格式为 {shape: {"name": "..."}}

        示例:
            >>> shape, attributes = STEPToBREP.load_step_with_face_attributes("model.step")
            >>> # attributes中包含了每个面的名称等信息
            >>> # 可以用于跟踪特定的面或特征
        """
        # 创建STEP控制读取器
        reader = STEPControl_Reader()

        # 获取工作会话的传输读取器，用于访问STEP实体
        tr = reader.WS().TransferReader()

        # 读取STEP文件
        reader.ReadFile(str(step_filename))

        # 传输根对象（将STEP数据转换为OCC内部表示）
        reader.TransferRoots()

        # 获取单个形状（如果有多个根对象，会合并）
        shape = reader.OneShape()

        # 存储形状到属性的映射
        shape_to_attributes = {}

        def extract_attributes_for_type(shape_type):
            """
            为特定拓扑类型提取属性

            参数:
                shape_type: OCC拓扑类型常量（如TopAbs_FACE, TopAbs_EDGE等）
            """
            # 创建拓扑探索器，遍历指定类型的所有元素
            exp = TopExp_Explorer(shape, shape_type)

            while exp.More():
                s = exp.Current()  # 获取当前拓扑元素
                exp.Next()

                # 从STEP实体中获取对应的表示项
                item = tr.EntityFromShapeResult(s, 1)
                if item is None:
                    continue

                # 转换为STEP表示项（RepresentationItem）
                item = StepRepr_RepresentationItem.DownCast(item)
                if item is None:
                    continue

                # 提取名称属性
                name = item.Name().ToCString()

                # 存储到映射中
                shape_to_attributes[s] = {
                    "name": name
                }

        # 为所有拓扑类型提取属性
        extract_attributes_for_type(TopAbs_FACE)      # 面
        extract_attributes_for_type(TopAbs_EDGE)      # 边
        extract_attributes_for_type(TopAbs_SHELL)     # 壳
        extract_attributes_for_type(TopAbs_SOLID)     # 实体
        extract_attributes_for_type(TopAbs_COMPOUND)  # 复合体
        extract_attributes_for_type(TopAbs_COMPSOLID) # 复合实体

        # 将形状转换为复合体
        shp, success = list_of_shapes_to_compound([shape])
        assert success, "无法转换为单个复合体"

        return shp, shape_to_attributes

    @staticmethod
    def load_step_with_face_ids(filename):
        """
        从STEP文件读取形状，并将面的名称解析为ID

        这个方法专门用于处理面被标记了数字ID的STEP文件。
        在数据集生成中常用，每个面的名称对应其类别或特征ID。

        工作原理：
        1. 使用STEPControl_Reader读取文件
        2. 遍历所有面
        3. 从STEP实体中读取面的名称
        4. 将名称解析为整数ID
        5. 建立面到ID的映射

        参数:
            filename (str): STEP文件路径

        返回:
            tuple: (shape, id_map)
                - shape: TopoDS_Shape对象
                - id_map: 字典，映射 {TopoDS_Face: int}

        示例:
            >>> shape, id_map = STEPToBREP.load_step_with_face_ids("labeled_model.step")
            >>> # id_map中每个面都有对应的整数ID
            >>> # 常用于机器学习中的面分类任务
        """
        # 创建STEP读取器
        reader = STEPControl_Reader()
        reader.ReadFile(filename)
        reader.TransferRoots()
        shape = reader.OneShape()

        # 获取传输读取器
        treader = reader.WS().TransferReader()

        # 获取所有面
        id_map = {}
        topo = TopologyExplorer(shape)
        fset = list(topo.faces())

        # 读取面的名称并转换为ID
        for face in fset:
            item = treader.EntityFromShapeResult(face, 1)
            if item is None:
                continue

            item = StepRepr_RepresentationItem.DownCast(item)
            if item is None:
                continue

            name = item.Name().ToCString()
            if name:
                # 将名称解析为整数ID
                nameid = int(name)
                id_map[face] = nameid

        return shape, id_map

    @staticmethod
    def save_step_file(shape, filename, schema="AP203"):
        """
        将BREP模型保存为STEP文件

        这是将内存中的BREP表示写回STEP文件格式的方法。

        工作原理：
        1. 创建STEPControl_Writer
        2. 设置STEP协议模式（AP203或AP214）
        3. 传输形状到STEP表示
        4. 写入文件

        参数:
            shape: OCC形状对象（TopoDS_Shape或其子类）
            filename (str or pathlib.Path): 输出STEP文件路径
            schema (str): STEP协议模式，"AP203"或"AP214"

        返回:
            bool: 是否保存成功

        示例:
            >>> shape = STEPToBREP.load_step_file("input.step")
            >>> # 对shape进行一些处理...
            >>> STEPToBREP.save_step_file(shape, "output.step")
        """
        step_writer = STEPControl_Writer()

        # 设置STEP模式（AP203是常用的工程应用协议）
        Interface_Static_SetCVal("write.step.schema", schema)

        # 传输形状到STEP表示
        step_writer.Transfer(shape, STEPControl_AsIs)

        # 写入文件
        status = step_writer.Write(str(filename))

        return status == IFSelect_RetDone

    @staticmethod
    def save_step_with_face_ids(filename, shape, id_map):
        """
        保存形状到STEP文件，并为每个面设置ID作为名称

        这个方法将面的ID作为名称嵌入到STEP文件中，
        使得后续读取时可以恢复面的标签信息。

        工作原理：
        1. 创建STEPControl_Writer
        2. 传输形状到STEP表示
        3. 获取FinderProcess用于查找面对应的STEP实体
        4. 为每个面设置名称属性（使用ID作为名称）
        5. 写入文件

        参数:
            filename (str): 输出STEP文件路径
            shape: TopoDS_Shape对象
            id_map (dict): 面到ID的映射 {TopoDS_Face: int}

        示例:
            >>> shape = ...  # 某个形状
            >>> id_map = {face1: 0, face2: 1, face3: 2}  # 面的标签
            >>> STEPToBREP.save_step_with_face_ids("labeled.step", shape, id_map)
        """
        # 创建STEP写入器
        writer = STEPControl_Writer()

        # 传输形状
        writer.Transfer(shape, STEPControl_AsIs)

        # 获取查找进程，用于定位STEP实体
        finderp = writer.WS().TransferWriter().FinderProcess()

        # 获取所有面
        topo = TopologyExplorer(shape)
        faces = list(topo.faces())

        # 为每个面设置名称
        loc = TopLoc_Location()
        for face in faces:
            if face not in id_map:
                continue

            # 查找面对应的STEP实体
            item = stepconstruct_FindEntity(finderp, face, loc)
            if item is None:
                print(f"警告: 无法找到面 {face} 对应的STEP实体")
                continue

            # 设置名称为ID
            item.SetName(TCollection_HAsciiString(str(id_map[face])))

        # 写入文件
        writer.Write(filename)


def main():
    """
    示例用法和测试代码
    """
    print("=" * 60)
    print("STEP到BREP转换模块 - 使用示例")
    print("=" * 60)

    print("\n【功能说明】")
    print("本模块提供了3种主要的STEP文件处理方法：\n")

    print("1. load_step_file(filename)")
    print("   - 最基础的加载方法")
    print("   - 读取STEP文件并返回BREP模型")
    print("   - 返回: TopoDS_Compound对象")
    print("   - 用途: 简单的模型加载和可视化\n")

    print("2. load_step_with_face_attributes(filename)")
    print("   - 加载模型并提取所有拓扑元素的属性")
    print("   - 返回: (形状, 属性字典)")
    print("   - 用途: 需要跟踪特定面或特征的应用\n")

    print("3. load_step_with_face_ids(filename)")
    print("   - 加载模型并将面的名称解析为整数ID")
    print("   - 返回: (形状, 面ID映射)")
    print("   - 用途: 机器学习数据集中的面分类标签\n")

    print("\n【BREP生成流程】")
    print("STEP文件 → STEPControl_Reader → 解析STEP实体")
    print("         → TransferRoots → 转换为OCC内部表示")
    print("         → TopoDS_Shape → BREP拓扑结构")
    print("         → 包含: 实体(Solid), 面(Face), 边(Edge), 顶点(Vertex)")

    print("\n【代码示例】")
    print('''
# 示例1: 基础加载
from step_to_brep import STEPToBREP

# 加载STEP文件
shape = STEPToBREP.load_step_file("model.step")
print(f"加载成功，形状类型: {type(shape)}")

# 示例2: 带属性加载
shape, attributes = STEPToBREP.load_step_with_face_attributes("model.step")
print(f"找到 {len(attributes)} 个带属性的拓扑元素")

# 示例3: 面ID加载（用于机器学习）
shape, face_ids = STEPToBREP.load_step_with_face_ids("labeled_model.step")
print(f"找到 {len(face_ids)} 个标记的面")

# 示例4: 保存STEP文件
STEPToBREP.save_step_file(shape, "output.step")
    ''')

    print("\n【关键概念】")
    print("- STEP: ISO 10303标准的3D CAD数据交换格式")
    print("- BREP: 边界表示法，通过面、边、顶点描述3D实体")
    print("- TopoDS: OCC的拓扑数据结构")
    print("- Compound: 复合体，可包含多个独立的形状")
    print("- TransferReader: 从STEP格式转换到OCC格式的桥梁")


if __name__ == "__main__":
    main()
