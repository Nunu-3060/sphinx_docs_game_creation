"""立方体の辺を、2D の線だけで描く。

左右の矢印キー: Y 軸まわりの回転  上下の矢印キー: X 軸まわりの回転
W・S キー: 立方体を遠ざける・近づける
"""

import math

import pyxel

WIDTH = 200
HEIGHT = 150
FOV = 60  # 縦の視野角 (度)
NEAR = 1.0  # これより手前の点は映さない

Point = tuple[float, float, float]

# 立方体の 8 頂点と、それを結ぶ 12 本の辺
VERTICES: list[Point] = [
    (-20, -20, -20), (20, -20, -20), (20, 20, -20), (-20, 20, -20),
    (-20, -20, 20), (20, -20, 20), (20, 20, 20), (-20, 20, 20),
]
EDGES = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]


def rotate_x(p: Point, degrees: float) -> Point:
    """X 軸まわりに回す。"""
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    x, y, z = p
    return x, y * c - z * s, y * s + z * c


def rotate_y(p: Point, degrees: float) -> Point:
    """Y 軸まわりに回す。"""
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    x, y, z = p
    return x * c + z * s, y, -x * s + z * c


def project(p: Point) -> tuple[float, float] | None:
    """カメラから見た位置を画面の座標に変換する。カメラは原点にあり、-Z を向く。"""
    x, y, z = p
    depth = -z
    if depth < NEAR:
        return None
    focal = (HEIGHT / 2) / math.tan(math.radians(FOV / 2))
    return WIDTH / 2 + focal * x / depth, HEIGHT / 2 - focal * y / depth


class App:
    def __init__(self) -> None:
        pyxel.init(WIDTH, HEIGHT, title="Wireframe", fps=60)
        self.angle_x = 20.0
        self.angle_y = 30.0
        self.distance = 90.0
        pyxel.run(self.update, self.draw)

    def update(self) -> None:
        self.angle_y += (pyxel.btn(pyxel.KEY_RIGHT) - pyxel.btn(pyxel.KEY_LEFT)) * 2
        self.angle_x += (pyxel.btn(pyxel.KEY_DOWN) - pyxel.btn(pyxel.KEY_UP)) * 2
        self.distance += pyxel.btn(pyxel.KEY_W) - pyxel.btn(pyxel.KEY_S)

    def draw(self) -> None:
        pyxel.cls(1)
        points = []
        for vertex in VERTICES:
            x, y, z = rotate_x(rotate_y(vertex, self.angle_y), self.angle_x)
            points.append(project((x, y, z - self.distance)))
        for i, j in EDGES:
            a, b = points[i], points[j]
            if a is not None and b is not None:
                pyxel.line(*a, *b, 11)
        pyxel.text(5, 5, f"DISTANCE {self.distance:.0f}", 7)


if __name__ == "__main__":
    App()
