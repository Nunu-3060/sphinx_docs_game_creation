"""3 つの立方体を面で描き、重なりの処理の違いを比べる。

1 キー: 処理なし  2 キー: 裏面の除去  3 キー: 裏面の除去 + 奥から順に描く
L キー: 陰影の切り替え
"""

import math

import pyxel

WIDTH = 200
HEIGHT = 150
FOCAL = (HEIGHT / 2) / math.tan(math.radians(30))

Point = tuple[float, float, float]
Polygon = tuple[list[Point], int]

VERTICES: list[Point] = [
    (-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
    (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1),
]
# 外から見て反時計回りに頂点を並べた 6 つの面
FACES = [(4, 5, 6, 7), (1, 0, 3, 2), (5, 1, 2, 6), (0, 4, 7, 3), (7, 6, 2, 3), (0, 1, 5, 4)]

# 立方体ごとの (中心, 大きさ, 暗い色・普通の色・明るい色)
CUBES: list[tuple[Point, float, tuple[int, int, int]]] = [
    ((0, 0, 0), 16, (2, 8, 14)),
    ((34, 0, 0), 10, (1, 5, 12)),
    ((-34, 0, 0), 10, (4, 9, 10)),
]
LIGHT: Point = (0.4, 0.8, 0.45)  # 光が来る向き


def sub(a: Point, b: Point) -> Point:
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def dot(a: Point, b: Point) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def normal_of(points: list[Point]) -> Point:
    """面に垂直で外側を向く、長さ 1 のベクトル (法線) を求める。"""
    a, b = sub(points[1], points[0]), sub(points[2], points[0])
    x, y, z = a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]
    length = math.sqrt(x * x + y * y + z * z)
    return x / length, y / length, z / length


def project(p: Point) -> tuple[float, float]:
    return WIDTH / 2 - FOCAL * p[0] / p[2], HEIGHT / 2 + FOCAL * p[1] / p[2]


def to_view(p: Point, angle: float) -> Point:
    """全体を Y 軸まわりに回し、少し見下ろす向きにして、カメラの前へ置く。"""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    x, y, z = p[0] * c + p[2] * s, p[1], -p[0] * s + p[2] * c
    c, s = math.cos(math.radians(25)), math.sin(math.radians(25))
    return x, y * c - z * s, y * s + z * c - 100


class App:
    def __init__(self) -> None:
        pyxel.init(WIDTH, HEIGHT, title="Faces", fps=60)
        self.mode = 3
        self.lighting = True
        self.angle = 20.0
        pyxel.run(self.update, self.draw)

    def update(self) -> None:
        self.angle += 0.5
        for mode, key in enumerate((pyxel.KEY_1, pyxel.KEY_2, pyxel.KEY_3), 1):
            if pyxel.btnp(key):
                self.mode = mode
        if pyxel.btnp(pyxel.KEY_L):
            self.lighting = not self.lighting

    def make_polygons(self) -> list[Polygon]:
        """カメラから見た位置に直した面と、その色の一覧を作る。"""
        polygons = []
        for center, size, colors in CUBES:
            vertices = [
                to_view((center[0] + x * size, center[1] + y * size, center[2] + z * size), self.angle)
                for x, y, z in VERTICES
            ]
            for face in FACES:
                points = [vertices[i] for i in face]
                normal = normal_of(points)
                if self.mode >= 2 and dot(normal, points[0]) >= 0:
                    continue  # 裏を向いた面は描かない
                brightness = dot(normal, LIGHT) if self.lighting else 0.3
                color = colors[0 if brightness < 0.1 else 1 if brightness < 0.6 else 2]
                polygons.append((points, color))
        if self.mode == 3:
            # z は奥ほど小さいので、昇順に並べると奥の面が先になる
            polygons.sort(key=lambda polygon: sum(p[2] for p in polygon[0]))
        return polygons

    def draw(self) -> None:
        pyxel.cls(0)
        for points, color in self.make_polygons():
            a, b, c, d = (project(p) for p in points)
            pyxel.tri(*a, *b, *c, color)
            pyxel.tri(*a, *c, *d, color)
        label = {1: "NO SORT", 2: "BACK-FACE CULLING", 3: "CULLING + PAINTER'S ALGORITHM"}[self.mode]
        pyxel.text(5, 5, f"{self.mode}: {label}", 7)


if __name__ == "__main__":
    App()
