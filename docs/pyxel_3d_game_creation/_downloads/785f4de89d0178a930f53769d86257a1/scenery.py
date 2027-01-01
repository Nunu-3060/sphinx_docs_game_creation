"""箱と球を組み合わせて小さな風景を作る。

左右の矢印キー: カメラの回転  上下の矢印キー: 視野角の変更
S キー: 陰影の切り替え  O キー: 平行投影の切り替え
"""

import pyxel
from pyxel.cube import Camera, Mat4, Node, Shading, Vec3


class House(Node):
    """箱を組み合わせた家。"""

    def on_draw(self) -> None:
        self.box(Mat4.from_translation(Vec3(0, 10, 0)), Vec3(30, 20, 24), 15)
        self.box(Mat4.from_translation(Vec3(0, 23, 0)), Vec3(36, 6, 30), 8)
        self.box(Mat4.from_translation(Vec3(0, 7, 12)), Vec3(7, 14, 1), 4)


class Tree(Node):
    """幹を箱、葉を球で表した木。"""

    def __init__(self, pos: Vec3) -> None:
        super().__init__()
        self.transform = Mat4.from_translation(pos)

    def on_draw(self) -> None:
        self.box(Mat4.from_translation(Vec3(0, 6, 0)), Vec3(4, 12, 4), 4)
        self.sphere(Vec3(0, 18, 0), 9, 11)


class Scenery(Node):
    """風景全体。木の根として、カメラと陰影を持つ。"""

    def __init__(self) -> None:
        super().__init__()
        self.view = Camera()
        self.view.clear_color = 6
        self.camera = self.view
        self.light = Shading(list(pyxel.colors))
        self.light.direction = Vec3(-0.5, -1, -0.7)
        self.shading = self.light
        self.angle = 30.0

        self.add_child(House())
        for x, z in ((-40, -20), (35, -30), (40, 25), (-30, 35)):
            self.add_child(Tree(Vec3(x, 0, z)))

    def on_update(self) -> None:
        self.angle += pyxel.btn(pyxel.KEY_RIGHT) - pyxel.btn(pyxel.KEY_LEFT)
        self.view.fov += pyxel.btn(pyxel.KEY_UP) - pyxel.btn(pyxel.KEY_DOWN)
        self.view.fov = pyxel.clamp(self.view.fov, 20, 120)
        if pyxel.btnp(pyxel.KEY_S):
            self.shading = None if self.shading else self.light
        if pyxel.btnp(pyxel.KEY_O):
            self.view.ortho_size = None if self.view.ortho_size else 130

        eye = Vec3(pyxel.sin(self.angle) * 120, 70, pyxel.cos(self.angle) * 120)
        self.view.transform = Mat4.look_at(eye, Vec3(0, 10, 0))

    def on_draw(self) -> None:
        self.box(Mat4.from_translation(Vec3(0, -2, 0)), Vec3(120, 4, 120), 3)


class App:
    def __init__(self) -> None:
        pyxel.init(200, 150, title="Scenery", fps=60)
        self.scenery = Scenery()
        pyxel.run(self.update, self.draw)

    def update(self) -> None:
        self.scenery.update()

    def draw(self) -> None:
        self.scenery.draw(0, 0, pyxel.width, pyxel.height)
        pyxel.text(5, 5, f"FOV {self.scenery.view.fov:.0f}", 1)


if __name__ == "__main__":
    App()
