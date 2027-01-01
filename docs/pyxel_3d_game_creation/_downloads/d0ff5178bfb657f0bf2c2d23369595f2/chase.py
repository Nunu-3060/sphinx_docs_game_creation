"""矢印キーで動かす目標 (黄) を、追跡者 (赤) が追いかける。

追跡者の視野に目標が入ると、追跡者の色が変わる。
"""

import pyxel
from pyxel.cube import Camera, Mat4, Node, Shading, Vec3

TARGET_SPEED = 1.5
CHASER_SPEED = 1.0
CHASER_ACCEL = 0.03
SIGHT_COS = 0.7  # 視野の半分の角度 (約 45 度) の余弦


class Target(Node):
    """矢印キーで動く目標。"""

    def on_update(self) -> None:
        direction = Vec3(
            pyxel.btn(pyxel.KEY_RIGHT) - pyxel.btn(pyxel.KEY_LEFT),
            0,
            pyxel.btn(pyxel.KEY_DOWN) - pyxel.btn(pyxel.KEY_UP),
        ).normalize()
        pos = self.transform.pos + direction * TARGET_SPEED
        pos = Vec3(pyxel.clamp(pos.x, -75, 75), 0, pyxel.clamp(pos.z, -75, 75))
        self.transform = Mat4.from_translation(pos)

    def on_draw(self) -> None:
        self.sphere(Vec3(0, 6, 0), 6, 10)


class Chaser(Node):
    """慣性を持って目標へ向かう追跡者。"""

    def __init__(self, target: Target) -> None:
        super().__init__()
        self.target = target
        self.transform = Mat4.from_translation(Vec3(-60, 0, -60))
        self.velocity = Vec3.ZERO
        self.front = Vec3.BACK
        self.sees_target = False

    def on_update(self) -> None:
        to_target = self.target.transform.pos - self.transform.pos
        self.sees_target = self.front.dot(to_target.normalize()) > SIGHT_COS

        desired = to_target.normalize() * CHASER_SPEED
        self.velocity += (desired - self.velocity).clamp_length(CHASER_ACCEL)
        self.transform = Mat4.from_translation(self.transform.pos + self.velocity)
        if self.velocity.length() > 0.01:
            self.front = self.velocity.normalize()

    def on_draw(self) -> None:
        self.sphere(Vec3(0, 6, 0), 6, 8 if self.sees_target else 13)
        base = Vec3(0, 6, 0)
        self.line(base, base + self.front * 20, 7)


class App:
    def __init__(self) -> None:
        pyxel.init(200, 150, title="Chase", fps=60)
        camera = Camera()
        camera.clear_color = 1
        camera.transform = Mat4.look_at(Vec3(0, 130, 130), Vec3.ZERO)

        self.root = Node()
        self.root.camera = camera
        self.root.shading = Shading(list(pyxel.colors))
        self.target = Target()
        self.target.transform = Mat4.from_translation(Vec3(40, 0, 20))
        self.chaser = Chaser(self.target)
        self.root.add_child(self.target)
        self.root.add_child(self.chaser)
        pyxel.run(self.update, self.draw)

    def update(self) -> None:
        self.root.update()

    def draw(self) -> None:
        self.root.draw(0, 0, pyxel.width, pyxel.height)
        distance = self.target.transform.pos.distance_to(self.chaser.transform.pos)
        pyxel.text(5, 5, f"DISTANCE {distance:.0f}", 7)


if __name__ == "__main__":
    App()
