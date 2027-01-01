"""風車の 3D モデルを GLB 形式で書き出す。

塔 (tower) と、その子の羽根 (blades) からなり、羽根を 1 回転させる動き (spin) を含む。
"""

import json
import math
import struct
from pathlib import Path

OUTPUT = Path(__file__).with_name("windmill.glb")
FLOAT = 5126  # glTF で 32 ビット浮動小数点数を表す番号
UINT16 = 5123  # glTF で 16 ビット符号なし整数を表す番号

Json = dict[str, object]
Box = tuple[tuple[float, float, float], tuple[float, float, float]]  # (中心, 大きさ)


def box_mesh(boxes: list[Box]) -> tuple[list[float], list[float], list[int]]:
    """箱の集まりから、頂点の位置、法線、三角形の頂点番号を作る。"""
    positions: list[float] = []
    normals: list[float] = []
    indices: list[int] = []
    for center, size in boxes:
        for axis in range(3):
            u, v = (axis + 1) % 3, (axis + 2) % 3
            for sign in (-1, 1):
                first = len(positions) // 3
                for du, dv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    point = list(center)
                    point[axis] += sign * size[axis] / 2
                    point[u] += du * size[u] / 2
                    point[v] += dv * size[v] / 2
                    positions += point
                    normals += [float(sign) if i == axis else 0.0 for i in range(3)]
                # 外から見て反時計回りになるように並べる
                order = (0, 1, 2, 0, 2, 3) if sign > 0 else (0, 2, 1, 0, 3, 2)
                indices += [first + i for i in order]
    return positions, normals, indices


class GlbWriter:
    """数値の並びをバイナリに詰めながら、glTF の目次を作る。"""

    def __init__(self) -> None:
        self.binary = b""
        self.views: list[Json] = []
        self.accessors: list[Json] = []

    def add(self, values: list[float] | list[int], component: int, kind: str) -> int:
        """データを追加し、その番号を返す。"""
        data = struct.pack(f"<{len(values)}{'f' if component == FLOAT else 'H'}", *values)
        width = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[kind]
        self.views.append({"buffer": 0, "byteOffset": len(self.binary), "byteLength": len(data)})
        self.accessors.append({
            "bufferView": len(self.views) - 1,
            "componentType": component,
            "count": len(values) // width,
            "type": kind,
            "min": [min(values[i::width]) for i in range(width)],
            "max": [max(values[i::width]) for i in range(width)],
        })
        self.binary += data + b"\0" * (-len(data) % 4)
        return len(self.accessors) - 1

    def add_mesh(self, boxes: list[Box], material: int) -> Json:
        positions, normals, indices = box_mesh(boxes)
        attributes = {"POSITION": self.add(positions, FLOAT, "VEC3"), "NORMAL": self.add(normals, FLOAT, "VEC3")}
        return {
            "primitives": [
                {"attributes": attributes, "indices": self.add(indices, UINT16, "SCALAR"), "material": material}
            ]
        }

    def save(self, path: Path, document: Json) -> None:
        document |= {
            "asset": {"version": "2.0"},
            "accessors": self.accessors,
            "bufferViews": self.views,
            "buffers": [{"byteLength": len(self.binary)}],
        }
        text = json.dumps(document).encode()
        text += b" " * (-len(text) % 4)
        # 全体の見出し、JSON の塊、バイナリの塊の順に並べる
        total = 12 + 8 + len(text) + 8 + len(self.binary)
        path.write_bytes(
            struct.pack("<4sII", b"glTF", 2, total)
            + struct.pack("<I4s", len(text), b"JSON") + text
            + struct.pack("<I4s", len(self.binary), b"BIN\0") + self.binary
        )


def main() -> None:
    writer = GlbWriter()
    tower = writer.add_mesh([((0, 20, 0), (16, 40, 16)), ((0, 43, 0), (20, 6, 20))], 0)
    blades = writer.add_mesh([((0, 0, 0), (50, 5, 1.5)), ((0, 0, 0), (5, 50, 1.5))], 1)

    # 1 秒ごとに 90 度、合計 1 回転する動き。回転はクォータニオンで表す
    times = [0.0, 1.0, 2.0, 3.0, 4.0]
    turns: list[float] = []
    for i in range(5):
        half = math.radians(90 * i / 2)
        turns += [0.0, 0.0, math.sin(half), math.cos(half)]
    time_index = writer.add(times, FLOAT, "SCALAR")
    turn_index = writer.add(turns, FLOAT, "VEC4")

    writer.save(OUTPUT, {
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [
            {"name": "tower", "mesh": 0, "children": [1]},
            {"name": "blades", "mesh": 1, "translation": [0, 40, 12]},
        ],
        "meshes": [tower, blades],
        "materials": [
            {"pbrMetallicRoughness": {"baseColorFactor": [1.0, 0.6, 0.45, 1.0]}},
            {"pbrMetallicRoughness": {"baseColorFactor": [0.85, 0.85, 0.85, 1.0]}},
        ],
        "animations": [{
            "name": "spin",
            "samplers": [{"input": time_index, "output": turn_index}],
            "channels": [{"sampler": 0, "target": {"node": 1, "path": "rotation"}}],
        }],
    })
    print(f"{OUTPUT.name}: {OUTPUT.stat().st_size} bytes")


if __name__ == "__main__":
    main()
