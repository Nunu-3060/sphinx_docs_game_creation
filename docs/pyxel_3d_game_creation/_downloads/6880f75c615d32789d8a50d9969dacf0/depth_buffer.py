"""深度バッファを使い、交差する 2 枚の三角形を正しく描く。

スペースキー: 深度バッファの有無を切り替える
"""

import pyxel

SIZE = 96

Vertex = tuple[float, float, float]  # 画面上の x、y と、カメラからの距離

TRIANGLES: list[tuple[tuple[Vertex, Vertex, Vertex], int]] = [
    (((8, 20, 10), (88, 40, 50), (12, 84, 10)), 8),
    (((88, 14, 10), (84, 88, 10), (8, 52, 50)), 12),
]


def edge(a: Vertex, b: Vertex, x: float, y: float) -> float:
    """点 (x, y) が辺 ab のどちら側に、どれだけ離れているかを表す値。"""
    return (b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])


class App:
    def __init__(self) -> None:
        pyxel.init(SIZE, SIZE, title="Depth Buffer")
        self.use_depth = True
        pyxel.run(self.update, self.draw)

    def update(self) -> None:
        if pyxel.btnp(pyxel.KEY_SPACE):
            self.use_depth = not self.use_depth

    def draw(self) -> None:
        pyxel.cls(1)
        # 画素ごとに、これまでに描いた最も近い距離を覚えておく
        depths = [[float("inf")] * SIZE for _ in range(SIZE)]
        for (a, b, c), color in TRIANGLES:
            area = edge(a, b, c[0], c[1])
            for y in range(SIZE):
                for x in range(SIZE):
                    # 3 頂点の重み。すべて 0 以上なら三角形の内側
                    wa = edge(b, c, x, y) / area
                    wb = edge(c, a, x, y) / area
                    wc = 1 - wa - wb
                    if wa < 0 or wb < 0 or wc < 0:
                        continue
                    depth = wa * a[2] + wb * b[2] + wc * c[2]
                    if not self.use_depth or depth < depths[y][x]:
                        depths[y][x] = depth
                        pyxel.pset(x, y, color)
        pyxel.text(3, 3, f"DEPTH: {'ON' if self.use_depth else 'OFF'}", 7)


if __name__ == "__main__":
    App()
