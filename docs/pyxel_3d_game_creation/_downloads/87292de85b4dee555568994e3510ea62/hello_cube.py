"""回る立方体を表示する最初のプログラム。"""

import pyxel
from pyxel.cube import Camera, Mat4, Node, Shading, Vec3


class SpinningBox(Node):
    """1 フレームごとに少しずつ回る箱。"""

    def on_update(self) -> None:
        angle = pyxel.frame_count
        self.transform = Mat4.from_euler(Vec3(angle, angle * 2, 0))

    def on_draw(self) -> None:
        self.box(Mat4.IDENTITY, Vec3(30, 30, 30), 11)


class App:
    def __init__(self) -> None:
        pyxel.init(160, 120, title="Hello Cube", fps=60)
        camera = Camera()
        camera.clear_color = 1
        camera.transform = Mat4.look_at(Vec3(0, 40, 70), Vec3.ZERO)

        self.root = Node()
        self.root.camera = camera
        self.root.shading = Shading(list(pyxel.colors))
        self.root.add_child(SpinningBox())
        pyxel.run(self.update, self.draw)

    def update(self) -> None:
        self.root.update()

    def draw(self) -> None:
        self.root.draw(0, 0, pyxel.width, pyxel.height)
        pyxel.text(5, 5, "HELLO, CUBE!", 7)


if __name__ == "__main__":
    App()
