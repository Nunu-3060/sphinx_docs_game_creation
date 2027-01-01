"""GLB ファイルのモデルを読み込み、動きを再生する。

スペースキー: 再生と停止  左右の矢印キー: カメラの回転
"""

from pathlib import Path

import pyxel
from pyxel.cube import Camera, Mat4, Mesh, Node, Shading, Vec3

MODEL = Path(__file__).with_name("windmill.glb")
FPS = 60


class App:
    def __init__(self) -> None:
        pyxel.init(200, 150, title="Model Viewer", fps=FPS)
        self.view = Camera()
        self.view.clear_color = 6
        self.root = Node()
        self.root.camera = self.view
        self.root.shading = Shading(list(pyxel.colors))
        self.angle = 30.0
        self.playing = True

        # 形のデータ (Mesh) は 1 つを共有し、ノードは 3 つ作る
        mesh = Mesh.from_glb(str(MODEL), fps=FPS)
        self.motion = mesh.motions[0]
        self.windmills = []
        for i in range(3):
            windmill = Node.from_mesh(mesh)
            windmill.transform = Mat4.from_translation(Vec3((i - 1) * 60, 0, -abs(i - 1) * 30))
            windmill.play_motion(self.motion, speed=1 + i * 0.5)
            self.root.add_child(windmill)
            self.windmills.append(windmill)
        pyxel.run(self.update, self.draw)

    def update(self) -> None:
        if pyxel.btnp(pyxel.KEY_SPACE):
            self.playing = not self.playing
            for windmill in self.windmills:
                if self.playing:
                    windmill.play_motion(self.motion)
                else:
                    windmill.stop_motion()
        self.angle += pyxel.btn(pyxel.KEY_RIGHT) - pyxel.btn(pyxel.KEY_LEFT)
        eye = Vec3(pyxel.sin(self.angle) * 140, 60, pyxel.cos(self.angle) * 140)
        self.view.transform = Mat4.look_at(eye, Vec3(0, 30, 0))
        self.root.update()

    def draw(self) -> None:
        self.root.draw(0, 0, pyxel.width, pyxel.height)
        pyxel.text(5, 5, f"MOTION: {self.motion.name}", 1)


if __name__ == "__main__":
    App()
