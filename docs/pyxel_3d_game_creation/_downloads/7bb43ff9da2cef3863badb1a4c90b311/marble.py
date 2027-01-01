"""物理演算で玉を転がし、箱の山を崩す。

矢印キー: 玉に力を加える  スペースキー: 箱を落とす  R キー: 最初から
"""

import pyxel
from pyxel.cube import Camera, Collider, Contact, Mat4, Node, Shading, Vec3

PUSH = 0.08


class Body(Node):
    """物理演算で動く物体。mass が 0 なら動かない。"""

    def __init__(self, pos: Vec3, collider: Collider, color: int) -> None:
        super().__init__()
        self.transform = Mat4.from_translation(pos)
        self.body = collider
        self.collider = collider
        self.color = color

    def on_collide(self, other: Node, contact: Contact) -> None:
        if self.body.mass == 0:
            return
        # 計算済みの補正量を、位置・速度・角速度に反映する
        self.transform = Mat4.from_translation(contact.normal * contact.depth) * self.transform
        self.body.velocity += contact.delta_velocity
        self.body.angular_velocity += contact.delta_angular_velocity

    def on_draw(self) -> None:
        if self.body.radius > 0:
            self.sphere(Vec3.ZERO, self.body.radius, self.color)
            # 回転が見えるように、球の表面へ目印を付ける
            self.box(Mat4.IDENTITY, Vec3(3, self.body.radius * 2.05, 3), 7)
        else:
            self.box(Mat4.IDENTITY, self.body.size, self.color)


class World(Node):
    def __init__(self) -> None:
        super().__init__()
        camera = Camera()
        camera.clear_color = 1
        camera.transform = Mat4.look_at(Vec3(0, 110, 150), Vec3(0, 0, -10))
        self.camera = camera
        self.shading = Shading(list(pyxel.colors))

        self.add_child(Body(Vec3(0, -5, 0), Collider(size=Vec3(200, 10, 160), mass=0, friction=0.8), 3))
        self.marble = Body(Vec3(0, 12, 50), Collider(radius=10, mass=3, rolls=True, restitution=0.4), 8)
        self.add_child(self.marble)
        for row in range(3):
            for i in range(3 - row):
                x = (i - (2 - row) / 2) * 15
                self.drop_box(Vec3(x, 7 + row * 14, -30))

    def drop_box(self, pos: Vec3) -> None:
        collider = Collider(size=Vec3(14, 14, 14), mass=1, rolls=True, restitution=0.1, friction=0.6)
        self.add_child(Body(pos, collider, 9 + len(self.children) % 3))

    def on_update(self) -> None:
        push = Vec3(
            pyxel.btn(pyxel.KEY_RIGHT) - pyxel.btn(pyxel.KEY_LEFT),
            0,
            pyxel.btn(pyxel.KEY_DOWN) - pyxel.btn(pyxel.KEY_UP),
        )
        self.marble.body.velocity += push * PUSH
        if pyxel.btnp(pyxel.KEY_SPACE):
            self.drop_box(Vec3(pyxel.rndf(-40, 40), 80, pyxel.rndf(-50, 20)))
        for child in self.children:
            if child.transform.pos.y < -200:
                child.destroy()


class App:
    def __init__(self) -> None:
        pyxel.init(200, 150, title="Marble", fps=60)
        self.world = World()
        pyxel.run(self.update, self.draw)

    def update(self) -> None:
        if pyxel.btnp(pyxel.KEY_R) or self.world.marble.destroyed:
            self.world = World()
        self.world.update()

    def draw(self) -> None:
        self.world.draw(0, 0, pyxel.width, pyxel.height)
        pyxel.text(5, 5, "ARROWS: PUSH  SPACE: BOX  R: RESET", 7)


if __name__ == "__main__":
    App()
