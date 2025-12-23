"""
BREP Text Exporter
==================
这个模块用于将 BREP（Boundary Representation）模型的所有信息导出为详细的文字描述。

BREP 层次结构：
    Solid/Compound (实体/复合体)
        └── Shell (壳)
            └── Face (面)
                ├── Surface (曲面几何)
                └── Wire (线框 - 边界)
                    └── Edge (边)
                        ├── Curve (曲线几何)
                        └── Vertex (顶点)
"""

import numpy as np
from pathlib import Path
from typing import Union, List, Dict, Any
import json

from occwl.compound import Compound
from occwl.solid import Solid
from occwl.shell import Shell
from occwl.face import Face
from occwl.wire import Wire
from occwl.edge import Edge
from occwl.vertex import Vertex
from occwl.graph import face_adjacency

from OCC.Core.BRepAdaptor import BRepAdaptor_Surface, BRepAdaptor_Curve
from OCC.Core.GeomAbs import (
    GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone, GeomAbs_Sphere,
    GeomAbs_Torus, GeomAbs_BezierSurface, GeomAbs_BSplineSurface,
    GeomAbs_SurfaceOfRevolution, GeomAbs_SurfaceOfExtrusion,
    GeomAbs_Line, GeomAbs_Circle, GeomAbs_Ellipse,
    GeomAbs_Hyperbola, GeomAbs_Parabola, GeomAbs_BezierCurve,
    GeomAbs_BSplineCurve
)
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepGProp import (
    brepgprop_LinearProperties,
    brepgprop_SurfaceProperties,
    brepgprop_VolumeProperties
)
from OCC.Core.BRep import BRep_Tool


class BRepTextExporter:
    """
    BREP 文本导出器

    将 BREP 模型的所有信息导出为详细的文字描述，包括：
    - 拓扑结构（顶点、边、线框、面、壳、实体）
    - 几何信息（曲线类型、曲面类型、参数）
    - 属性信息（长度、面积、体积、曲率等）
    - 拓扑关系（邻接关系、方向等）
    """

    def __init__(self, step_file: Union[str, Path], output_format: str = "text"):
        """
        初始化导出器

        Args:
            step_file: STEP 文件路径
            output_format: 输出格式，可选 "text"（纯文本）或 "json"（结构化JSON）
        """
        self.step_file = Path(step_file)
        self.output_format = output_format
        self.body = None
        self.description = []

    def load_step_file(self) -> bool:
        """加载 STEP 文件"""
        try:
            self.body = Compound.load_from_step(str(self.step_file))
            if self.body is None:
                print(f"错误：无法加载文件 {self.step_file}")
                return False
            return True
        except Exception as e:
            print(f"加载文件时出错：{e}")
            return False

    def export_to_text(self) -> str:
        """
        导出为文本格式

        Returns:
            包含所有 BREP 信息的文本描述
        """
        if not self.load_step_file():
            return ""

        self.description = []
        self._add_header()
        self._export_solid_info()
        self._export_topology_structure()
        self._export_detailed_geometry()
        self._export_adjacency_graph()
        self._add_footer()

        return "\n".join(self.description)

    def export_to_json(self) -> Dict[str, Any]:
        """
        导出为 JSON 格式

        Returns:
            包含所有 BREP 信息的字典
        """
        if not self.load_step_file():
            return {}

        data = {
            "file_info": self._get_file_info(),
            "solid_info": self._get_solid_info(),
            "topology": self._get_topology_structure(),
            "vertices": self._get_vertices_info(),
            "edges": self._get_edges_info(),
            "wires": self._get_wires_info(),
            "faces": self._get_faces_info(),
            "shells": self._get_shells_info(),
            "adjacency_graph": self._get_adjacency_graph()
        }

        return data

    # ==================== 文本导出方法 ====================

    def _add_header(self):
        """添加文件头信息"""
        self.description.append("=" * 80)
        self.description.append("BREP 模型完整文字描述")
        self.description.append("=" * 80)
        self.description.append(f"源文件: {self.step_file.name}")
        self.description.append(f"文件路径: {self.step_file.absolute()}")
        self.description.append("")

    def _add_footer(self):
        """添加文件尾信息"""
        self.description.append("")
        self.description.append("=" * 80)
        self.description.append("BREP 描述结束")
        self.description.append("=" * 80)

    def _export_solid_info(self):
        """导出实体基本信息"""
        self.description.append("-" * 80)
        self.description.append("一、实体基本信息")
        self.description.append("-" * 80)

        # 体积
        if hasattr(self.body, 'volume'):
            volume = self.body.volume()
            self.description.append(f"体积: {volume:.6f}")

        # 表面积
        if hasattr(self.body, 'area'):
            area = self.body.area()
            self.description.append(f"表面积: {area:.6f}")

        # 包围盒
        if hasattr(self.body, 'bounding_box'):
            bbox = self.body.bounding_box()
            self.description.append(f"包围盒:")
            self.description.append(f"  - 最小点: ({bbox.x_min:.6f}, {bbox.y_min:.6f}, {bbox.z_min:.6f})")
            self.description.append(f"  - 最大点: ({bbox.x_max:.6f}, {bbox.y_max:.6f}, {bbox.z_max:.6f})")
            self.description.append(f"  - 尺寸: {bbox.x_span:.6f} × {bbox.y_span:.6f} × {bbox.z_span:.6f}")

        # 质心
        props = GProp_GProps()
        brepgprop_VolumeProperties(self.body.topods_shape(), props)
        centroid = props.CentreOfMass()
        self.description.append(f"质心: ({centroid.X():.6f}, {centroid.Y():.6f}, {centroid.Z():.6f})")

        self.description.append("")

    def _export_topology_structure(self):
        """导出拓扑结构统计"""
        self.description.append("-" * 80)
        self.description.append("二、拓扑结构统计")
        self.description.append("-" * 80)

        # 统计各类拓扑元素数量
        vertices = list(self.body.vertices())
        edges = list(self.body.edges())
        wires = list(self.body.wires())
        faces = list(self.body.faces())
        shells = list(self.body.shells()) if hasattr(self.body, 'shells') else []

        self.description.append(f"顶点 (Vertices) 数量: {len(vertices)}")
        self.description.append(f"边 (Edges) 数量: {len(edges)}")
        self.description.append(f"线框 (Wires) 数量: {len(wires)}")
        self.description.append(f"面 (Faces) 数量: {len(faces)}")
        self.description.append(f"壳 (Shells) 数量: {len(shells)}")

        # 欧拉特征
        euler_char = len(vertices) - len(edges) + len(faces)
        self.description.append(f"欧拉特征 (V - E + F): {euler_char}")

        self.description.append("")

    def _export_detailed_geometry(self):
        """导出详细几何信息"""
        self.description.append("-" * 80)
        self.description.append("三、详细几何信息")
        self.description.append("-" * 80)
        self.description.append("")

        self._export_vertices_detail()
        self._export_edges_detail()
        self._export_faces_detail()

    def _export_vertices_detail(self):
        """导出顶点详细信息"""
        self.description.append("【3.1 顶点详细信息】")
        self.description.append("")

        vertices = list(self.body.vertices())
        for idx, vertex in enumerate(vertices):
            point = vertex.point()
            self.description.append(f"顶点 {idx}:")
            self.description.append(f"  坐标: ({point[0]:.6f}, {point[1]:.6f}, {point[2]:.6f})")
            self.description.append(f"  容差: {BRep_Tool.Tolerance(vertex.topods_shape()):.9f}")
            self.description.append("")

    def _export_edges_detail(self):
        """导出边详细信息"""
        self.description.append("【3.2 边详细信息】")
        self.description.append("")

        edges = list(self.body.edges())
        for idx, edge in enumerate(edges):
            self.description.append(f"边 {idx}:")

            # 基本属性
            if not edge.has_curve():
                self.description.append("  类型: 退化边（无几何曲线）")
                self.description.append("")
                continue

            # 曲线类型
            curve_type = edge.curve_type()
            self.description.append(f"  曲线类型: {curve_type}")

            # 长度
            length = edge.length()
            self.description.append(f"  长度: {length:.6f}")

            # 参数域
            u_bounds = edge.u_bounds()
            self.description.append(f"  参数域: [{u_bounds.t_min:.6f}, {u_bounds.t_max:.6f}]")

            # 起点和终点
            start_vertex = edge.start_vertex()
            end_vertex = edge.end_vertex()
            start_point = start_vertex.point()
            end_point = end_vertex.point()
            self.description.append(f"  起点: ({start_point[0]:.6f}, {start_point[1]:.6f}, {start_point[2]:.6f})")
            self.description.append(f"  终点: ({end_point[0]:.6f}, {end_point[1]:.6f}, {end_point[2]:.6f})")

            # 拓扑属性
            self.description.append(f"  是否闭合: {'是' if edge.closed_edge() else '否'}")
            self.description.append(f"  是否周期: {'是' if edge.periodic() else '否'}")
            self.description.append(f"  是否有理: {'是' if edge.rational() else '否'}")
            self.description.append(f"  是否反向: {'是' if edge.reversed() else '否'}")
            self.description.append(f"  容差: {edge.tolerance():.9f}")

            # 具体几何参数
            self._export_edge_geometry_params(edge, curve_type)

            self.description.append("")

    def _export_edge_geometry_params(self, edge: Edge, curve_type: str):
        """导出边的具体几何参数"""
        try:
            specific_curve = edge.specific_curve()
            if specific_curve is None:
                return

            if curve_type == "line":
                direction = specific_curve.Direction()
                location = specific_curve.Location()
                self.description.append(f"  直线方向: ({direction.X():.6f}, {direction.Y():.6f}, {direction.Z():.6f})")
                self.description.append(f"  直线位置: ({location.X():.6f}, {location.Y():.6f}, {location.Z():.6f})")

            elif curve_type == "circle":
                center = specific_curve.Location()
                radius = specific_curve.Radius()
                axis = specific_curve.Axis().Direction()
                self.description.append(f"  圆心: ({center.X():.6f}, {center.Y():.6f}, {center.Z():.6f})")
                self.description.append(f"  半径: {radius:.6f}")
                self.description.append(f"  法向: ({axis.X():.6f}, {axis.Y():.6f}, {axis.Z():.6f})")

            elif curve_type == "ellipse":
                center = specific_curve.Location()
                major_radius = specific_curve.MajorRadius()
                minor_radius = specific_curve.MinorRadius()
                self.description.append(f"  中心: ({center.X():.6f}, {center.Y():.6f}, {center.Z():.6f})")
                self.description.append(f"  长半轴: {major_radius:.6f}")
                self.description.append(f"  短半轴: {minor_radius:.6f}")

            elif curve_type == "bspline":
                degree = specific_curve.Degree()
                nb_poles = specific_curve.NbPoles()
                nb_knots = specific_curve.NbKnots()
                self.description.append(f"  B样条阶数: {degree}")
                self.description.append(f"  控制点数量: {nb_poles}")
                self.description.append(f"  节点数量: {nb_knots}")
                self.description.append(f"  是否有理: {'是' if specific_curve.IsRational() else '否'}")
                self.description.append(f"  是否周期: {'是' if specific_curve.IsPeriodic() else '否'}")

                # 列出所有控制点
                self.description.append("  控制点坐标:")
                for i in range(1, nb_poles + 1):
                    pole = specific_curve.Pole(i)
                    weight = specific_curve.Weight(i) if specific_curve.IsRational() else 1.0
                    self.description.append(f"    [{i}] ({pole.X():.6f}, {pole.Y():.6f}, {pole.Z():.6f}), 权重: {weight:.6f}")

                # 列出节点向量
                self.description.append("  节点向量:")
                knots_str = "    ["
                for i in range(1, nb_knots + 1):
                    knot = specific_curve.Knot(i)
                    mult = specific_curve.Multiplicity(i)
                    knots_str += f"{knot:.6f}(×{mult}), "
                knots_str = knots_str.rstrip(", ") + "]"
                self.description.append(knots_str)

        except Exception as e:
            self.description.append(f"  (无法获取详细几何参数: {e})")

    def _export_faces_detail(self):
        """导出面详细信息"""
        self.description.append("【3.3 面详细信息】")
        self.description.append("")

        faces = list(self.body.faces())
        for idx, face in enumerate(faces):
            self.description.append(f"面 {idx}:")

            # 曲面类型
            surface_type = face.surface_type()
            self.description.append(f"  曲面类型: {surface_type}")

            # 面积
            area = face.area()
            self.description.append(f"  面积: {area:.6f}")

            # 质心
            props = GProp_GProps()
            brepgprop_SurfaceProperties(face.topods_shape(), props)
            centroid = props.CentreOfMass()
            self.description.append(f"  质心: ({centroid.X():.6f}, {centroid.Y():.6f}, {centroid.Z():.6f})")

            # UV 边界
            uv_bounds = face.uv_bounds()
            self.description.append(f"  UV参数域:")
            self.description.append(f"    U: [{uv_bounds.x_min:.6f}, {uv_bounds.x_max:.6f}]")
            self.description.append(f"    V: [{uv_bounds.y_min:.6f}, {uv_bounds.y_max:.6f}]")

            # 拓扑属性
            self.description.append(f"  是否反向: {'是' if face.reversed() else '否'}")
            self.description.append(f"  U方向闭合: {'是' if face.closed_u() else '否'}")
            self.description.append(f"  V方向闭合: {'是' if face.closed_v() else '否'}")
            self.description.append(f"  U方向周期: {'是' if face.periodic_u() else '否'}")
            self.description.append(f"  V方向周期: {'是' if face.periodic_v() else '否'}")

            # 边界信息
            wires = list(face.wires())
            self.description.append(f"  边界数量: {len(wires)}")
            for wire_idx, wire in enumerate(wires):
                edges_in_wire = list(wire.ordered_edges())
                if wire_idx == 0:
                    self.description.append(f"    外边界: {len(edges_in_wire)} 条边")
                else:
                    self.description.append(f"    内边界 {wire_idx}: {len(edges_in_wire)} 条边")

            # 具体几何参数
            self._export_face_geometry_params(face, surface_type)

            # 在中心点的曲率信息
            try:
                u_mid = (uv_bounds.x_min + uv_bounds.x_max) / 2
                v_mid = (uv_bounds.y_min + uv_bounds.y_max) / 2

                if face.inside((u_mid, v_mid)):
                    normal = face.normal((u_mid, v_mid))
                    gaussian_curv = face.gaussian_curvature((u_mid, v_mid))
                    mean_curv = face.mean_curvature((u_mid, v_mid))
                    min_curv = face.min_curvature((u_mid, v_mid))
                    max_curv = face.max_curvature((u_mid, v_mid))

                    self.description.append(f"  中心点曲率信息:")
                    self.description.append(f"    法向: ({normal[0]:.6f}, {normal[1]:.6f}, {normal[2]:.6f})")
                    self.description.append(f"    高斯曲率: {gaussian_curv:.6f}")
                    self.description.append(f"    平均曲率: {mean_curv:.6f}")
                    self.description.append(f"    最小曲率: {min_curv:.6f}")
                    self.description.append(f"    最大曲率: {max_curv:.6f}")
            except:
                pass

            self.description.append("")

    def _export_face_geometry_params(self, face: Face, surface_type: str):
        """导出面的具体几何参数"""
        try:
            specific_surface = face.specific_surface()
            if specific_surface is None:
                return

            if surface_type == "plane":
                location = specific_surface.Location()
                axis = specific_surface.Axis().Direction()
                self.description.append(f"  平面位置: ({location.X():.6f}, {location.Y():.6f}, {location.Z():.6f})")
                self.description.append(f"  平面法向: ({axis.X():.6f}, {axis.Y():.6f}, {axis.Z():.6f})")

            elif surface_type == "cylinder":
                location = specific_surface.Location()
                axis = specific_surface.Axis().Direction()
                radius = specific_surface.Radius()
                self.description.append(f"  圆柱轴位置: ({location.X():.6f}, {location.Y():.6f}, {location.Z():.6f})")
                self.description.append(f"  圆柱轴方向: ({axis.X():.6f}, {axis.Y():.6f}, {axis.Z():.6f})")
                self.description.append(f"  圆柱半径: {radius:.6f}")

            elif surface_type == "cone":
                location = specific_surface.Location()
                axis = specific_surface.Axis().Direction()
                radius = specific_surface.RefRadius()
                semi_angle = specific_surface.SemiAngle()
                self.description.append(f"  圆锥顶点: ({location.X():.6f}, {location.Y():.6f}, {location.Z():.6f})")
                self.description.append(f"  圆锥轴方向: ({axis.X():.6f}, {axis.Y():.6f}, {axis.Z():.6f})")
                self.description.append(f"  参考半径: {radius:.6f}")
                self.description.append(f"  半锥角: {np.rad2deg(semi_angle):.6f}°")

            elif surface_type == "sphere":
                center = specific_surface.Location()
                radius = specific_surface.Radius()
                self.description.append(f"  球心: ({center.X():.6f}, {center.Y():.6f}, {center.Z():.6f})")
                self.description.append(f"  半径: {radius:.6f}")

            elif surface_type == "torus":
                center = specific_surface.Location()
                major_radius = specific_surface.MajorRadius()
                minor_radius = specific_surface.MinorRadius()
                axis = specific_surface.Axis().Direction()
                self.description.append(f"  环面中心: ({center.X():.6f}, {center.Y():.6f}, {center.Z():.6f})")
                self.description.append(f"  主半径: {major_radius:.6f}")
                self.description.append(f"  次半径: {minor_radius:.6f}")
                self.description.append(f"  轴向: ({axis.X():.6f}, {axis.Y():.6f}, {axis.Z():.6f})")

            elif surface_type == "bspline":
                degree_u = specific_surface.UDegree()
                degree_v = specific_surface.VDegree()
                nb_upoles = specific_surface.NbUPoles()
                nb_vpoles = specific_surface.NbVPoles()
                nb_uknots = specific_surface.NbUKnots()
                nb_vknots = specific_surface.NbVKnots()

                self.description.append(f"  B样条曲面 U阶数: {degree_u}")
                self.description.append(f"  B样条曲面 V阶数: {degree_v}")
                self.description.append(f"  U方向控制点数: {nb_upoles}")
                self.description.append(f"  V方向控制点数: {nb_vpoles}")
                self.description.append(f"  U方向节点数: {nb_uknots}")
                self.description.append(f"  V方向节点数: {nb_vknots}")
                self.description.append(f"  是否U有理: {'是' if specific_surface.IsURational() else '否'}")
                self.description.append(f"  是否V有理: {'是' if specific_surface.IsVRational() else '否'}")
                self.description.append(f"  是否U周期: {'是' if specific_surface.IsUPeriodic() else '否'}")
                self.description.append(f"  是否V周期: {'是' if specific_surface.IsVPeriodic() else '否'}")

                # 控制点网格
                self.description.append(f"  控制点网格 ({nb_upoles} × {nb_vpoles}):")
                for i in range(1, min(nb_upoles + 1, 6)):  # 限制输出前5行
                    for j in range(1, min(nb_vpoles + 1, 6)):  # 限制输出前5列
                        pole = specific_surface.Pole(i, j)
                        weight = specific_surface.Weight(i, j) if specific_surface.IsURational() or specific_surface.IsVRational() else 1.0
                        self.description.append(f"    [{i},{j}] ({pole.X():.4f}, {pole.Y():.4f}, {pole.Z():.4f}), w={weight:.4f}")
                    if nb_vpoles > 5:
                        self.description.append(f"    ... (共 {nb_vpoles} 列)")
                        break
                if nb_upoles > 5:
                    self.description.append(f"    ... (共 {nb_upoles} 行)")

        except Exception as e:
            self.description.append(f"  (无法获取详细几何参数: {e})")

    def _export_adjacency_graph(self):
        """导出邻接关系图"""
        self.description.append("-" * 80)
        self.description.append("四、面邻接关系")
        self.description.append("-" * 80)
        self.description.append("")

        try:
            graph = face_adjacency(self.body)

            self.description.append(f"总节点数（面数）: {graph.number_of_nodes()}")
            self.description.append(f"总边数（邻接关系数）: {graph.number_of_edges()}")
            self.description.append("")

            self.description.append("邻接关系详情:")
            for face_idx in sorted(graph.nodes()):
                neighbors = list(graph.successors(face_idx))
                self.description.append(f"  面 {face_idx} 的邻接面: {neighbors}")

                # 显示邻接边信息
                for neighbor_idx in neighbors:
                    edge_data = graph.get_edge_data(face_idx, neighbor_idx)
                    if edge_data and 'edge' in edge_data:
                        edge = edge_data['edge']
                        curve_type = edge.curve_type() if edge.has_curve() else "退化"
                        length = edge.length() if edge.has_curve() else 0.0
                        self.description.append(f"    -> 面 {neighbor_idx}: 共享边类型={curve_type}, 长度={length:.6f}")

        except Exception as e:
            self.description.append(f"无法构建邻接图: {e}")

        self.description.append("")

    # ==================== JSON 导出方法 ====================

    def _get_file_info(self) -> Dict[str, str]:
        """获取文件信息"""
        return {
            "filename": self.step_file.name,
            "filepath": str(self.step_file.absolute())
        }

    def _get_solid_info(self) -> Dict[str, Any]:
        """获取实体信息"""
        info = {}

        if hasattr(self.body, 'volume'):
            info['volume'] = float(self.body.volume())

        if hasattr(self.body, 'area'):
            info['area'] = float(self.body.area())

        if hasattr(self.body, 'bounding_box'):
            bbox = self.body.bounding_box()
            info['bounding_box'] = {
                'min': [bbox.x_min, bbox.y_min, bbox.z_min],
                'max': [bbox.x_max, bbox.y_max, bbox.z_max],
                'size': [bbox.x_span, bbox.y_span, bbox.z_span]
            }

        props = GProp_GProps()
        brepgprop_VolumeProperties(self.body.topods_shape(), props)
        centroid = props.CentreOfMass()
        info['centroid'] = [centroid.X(), centroid.Y(), centroid.Z()]

        return info

    def _get_topology_structure(self) -> Dict[str, int]:
        """获取拓扑结构统计"""
        vertices = list(self.body.vertices())
        edges = list(self.body.edges())
        wires = list(self.body.wires())
        faces = list(self.body.faces())
        shells = list(self.body.shells()) if hasattr(self.body, 'shells') else []

        return {
            'num_vertices': len(vertices),
            'num_edges': len(edges),
            'num_wires': len(wires),
            'num_faces': len(faces),
            'num_shells': len(shells),
            'euler_characteristic': len(vertices) - len(edges) + len(faces)
        }

    def _get_vertices_info(self) -> List[Dict[str, Any]]:
        """获取所有顶点信息"""
        vertices_info = []
        for idx, vertex in enumerate(self.body.vertices()):
            point = vertex.point()
            vertices_info.append({
                'index': idx,
                'coordinates': [float(point[0]), float(point[1]), float(point[2])],
                'tolerance': float(BRep_Tool.Tolerance(vertex.topods_shape()))
            })
        return vertices_info

    def _get_edges_info(self) -> List[Dict[str, Any]]:
        """获取所有边信息"""
        edges_info = []
        for idx, edge in enumerate(self.body.edges()):
            edge_data = {
                'index': idx,
                'has_curve': edge.has_curve()
            }

            if edge.has_curve():
                edge_data['curve_type'] = edge.curve_type()
                edge_data['length'] = float(edge.length())

                u_bounds = edge.u_bounds()
                edge_data['parameter_range'] = [u_bounds.t_min, u_bounds.t_max]

                start_point = edge.start_vertex().point()
                end_point = edge.end_vertex().point()
                edge_data['start_point'] = [float(start_point[0]), float(start_point[1]), float(start_point[2])]
                edge_data['end_point'] = [float(end_point[0]), float(end_point[1]), float(end_point[2])]

                edge_data['is_closed'] = edge.closed_edge()
                edge_data['is_periodic'] = edge.periodic()
                edge_data['is_rational'] = edge.rational()
                edge_data['is_reversed'] = edge.reversed()
                edge_data['tolerance'] = float(edge.tolerance())

            edges_info.append(edge_data)
        return edges_info

    def _get_wires_info(self) -> List[Dict[str, Any]]:
        """获取所有线框信息"""
        wires_info = []
        for idx, wire in enumerate(self.body.wires()):
            edges_in_wire = list(wire.ordered_edges())
            wires_info.append({
                'index': idx,
                'num_edges': len(edges_in_wire)
            })
        return wires_info

    def _get_faces_info(self) -> List[Dict[str, Any]]:
        """获取所有面信息"""
        faces_info = []
        for idx, face in enumerate(self.body.faces()):
            face_data = {
                'index': idx,
                'surface_type': face.surface_type(),
                'area': float(face.area())
            }

            props = GProp_GProps()
            brepgprop_SurfaceProperties(face.topods_shape(), props)
            centroid = props.CentreOfMass()
            face_data['centroid'] = [centroid.X(), centroid.Y(), centroid.Z()]

            uv_bounds = face.uv_bounds()
            face_data['uv_bounds'] = {
                'u_range': [uv_bounds.x_min, uv_bounds.x_max],
                'v_range': [uv_bounds.y_min, uv_bounds.y_max]
            }

            face_data['is_reversed'] = face.reversed()
            face_data['u_closed'] = face.closed_u()
            face_data['v_closed'] = face.closed_v()
            face_data['u_periodic'] = face.periodic_u()
            face_data['v_periodic'] = face.periodic_v()

            wires = list(face.wires())
            face_data['num_boundaries'] = len(wires)

            faces_info.append(face_data)
        return faces_info

    def _get_shells_info(self) -> List[Dict[str, Any]]:
        """获取所有壳信息"""
        shells_info = []
        if hasattr(self.body, 'shells'):
            for idx, shell in enumerate(self.body.shells()):
                faces_in_shell = list(shell.faces())
                shells_info.append({
                    'index': idx,
                    'num_faces': len(faces_in_shell)
                })
        return shells_info

    def _get_adjacency_graph(self) -> Dict[str, Any]:
        """获取邻接关系图"""
        try:
            graph = face_adjacency(self.body)

            adjacency_data = {
                'num_nodes': graph.number_of_nodes(),
                'num_edges': graph.number_of_edges(),
                'adjacency_list': {}
            }

            for face_idx in graph.nodes():
                neighbors = list(graph.successors(face_idx))
                adjacency_data['adjacency_list'][str(face_idx)] = neighbors

            return adjacency_data
        except Exception as e:
            return {'error': str(e)}

    def save(self, output_file: Union[str, Path]):
        """
        保存导出结果到文件

        Args:
            output_file: 输出文件路径
        """
        output_path = Path(output_file)

        if self.output_format == "text":
            content = self.export_to_text()
            output_path.write_text(content, encoding='utf-8')
            print(f"文本描述已保存到: {output_path}")

        elif self.output_format == "json":
            data = self.export_to_json()
            output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
            print(f"JSON数据已保存到: {output_path}")


def main():
    """主函数示例"""
    import argparse

    parser = argparse.ArgumentParser(description='将BREP模型导出为文字描述')
    parser.add_argument('step_file', type=str, help='输入的STEP文件路径')
    parser.add_argument('-o', '--output', type=str, help='输出文件路径（默认为输入文件名+.txt或.json）')
    parser.add_argument('-f', '--format', type=str, choices=['text', 'json'], default='text',
                        help='输出格式：text（纯文本）或 json（结构化JSON）')

    args = parser.parse_args()

    # 确定输出文件名
    if args.output:
        output_file = args.output
    else:
        step_path = Path(args.step_file)
        if args.format == 'text':
            output_file = step_path.with_suffix('.brep_description.txt')
        else:
            output_file = step_path.with_suffix('.brep_description.json')

    # 导出
    exporter = BRepTextExporter(args.step_file, output_format=args.format)
    exporter.save(output_file)


if __name__ == "__main__":
    main()
