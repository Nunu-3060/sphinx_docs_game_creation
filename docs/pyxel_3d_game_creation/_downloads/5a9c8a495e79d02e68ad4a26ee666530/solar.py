"""親子関係で太陽・惑星・衛星の公転を表す。

スペースキー: 掛ける順序の切り替え (惑星の公転が自転に変わる)
"""

import pyxel
from pyxel.cube import Camera, Mat4, Node, Shading, Vec3


class Planet(Node):
    """親のまわりを公転する星。"""

    def __init__(self, radius: float, color: int, orbit: float, speed: float) -> None:
        super().__init__()
        self.radius = radius
        self.color = color
        self.orbit = orbit
        self.speed = speed
        self.rotate_last = True

    def on_update(self) -> None:
        rotation = Mat4.from_euler(Vec3(0, pyxel.frame_count * self.speed, 0))
        translation = Mat4.from_translation(Vec3(self.orbit, 0, 0))
        if self.rotate_last:
            self.transform = rotation * translation  # 移動してから回す: 公転
        else:
            self.transform = translation * rotation  # 回してから移動する: その場で自転

    def on_draw(self) -> None:
        self.sphere(Vec3.ZERO, self.radius, self.color)


class App:
    def __init__(self) -> None:
        pyxel.init(200, 150, title="Solar", fps=60)
        camera = Camera()
        camera.clear_color = 0
        camera.transform = Mat4.look_at(Vec3(0, 90, 130), Vec3.ZERO)

        self.sun = Planet(16, 9, 0, 0)
        self.earth = Planet(7, 12, 60, 1)
        self.moon = Planet(3, 7, 15, 4)
        self.sun.add_child(self.earth)  # 地球は太陽の子
        self.earth.add_child(self.moon)  # 月は地球の子

        self.sun.camera = camera
        self.sun.shading = Shading(list(pyxel.colors))
        pyxel.run(self.update, self.draw)

    def update(self) -> None:
        if pyxel.btnp(pyxel.KEY_SPACE):
            self.earth.rotate_last = not self.earth.rotate_last
        self.sun.update()

    def draw(self) -> None:
        self.sun.draw(0, 0, pyxel.width, pyxel.height)
        label = "ROTATION * TRANSLATION" if self.earth.rotate_last else "TRANSLATION * ROTATION"
        pyxel.text(5, 5, label, 7)
        pos = self.moon.world_transform.pos
        pyxel.text(5, 13, f"MOON ({pos.x:.0f}, {pos.y:.0f}, {pos.z:.0f})", 13)


if __name__ == "__main__":
    App()
