"""落ちてくる星を受け止める 2D の小さなゲーム。

左右の矢印キー: 移動  R キー: 最初から
"""

import pyxel

WIDTH = 160
HEIGHT = 120
PLAYER_Y = 104
PLAYER_WIDTH = 20
PLAYER_SPEED = 2
STAR_RADIUS = 3


class App:
    def __init__(self) -> None:
        pyxel.init(WIDTH, HEIGHT, title="Catch the Star", fps=60)
        self.reset()
        pyxel.run(self.update, self.draw)

    def reset(self) -> None:
        self.player_x = WIDTH / 2
        self.score = 0
        self.misses = 0
        self.drop_star()

    def drop_star(self) -> None:
        """画面の上端から新しい星を落とす。"""
        self.star_x = pyxel.rndi(10, WIDTH - 10)
        self.star_y = 0.0
        self.star_speed = 0.5

    def update(self) -> None:
        if pyxel.btnp(pyxel.KEY_R):
            self.reset()
        if self.misses >= 3:
            return
        self.update_player()
        self.update_star()

    def update_player(self) -> None:
        dx = pyxel.btn(pyxel.KEY_RIGHT) - pyxel.btn(pyxel.KEY_LEFT)
        half = PLAYER_WIDTH / 2
        self.player_x = pyxel.clamp(self.player_x + dx * PLAYER_SPEED, half, WIDTH - half)

    def update_star(self) -> None:
        self.star_speed += 0.02  # 重力: 速度が少しずつ増える
        self.star_y += self.star_speed

        reached = self.star_y + STAR_RADIUS >= PLAYER_Y
        if reached and abs(self.star_x - self.player_x) <= PLAYER_WIDTH / 2 + STAR_RADIUS:
            self.score += 1
            self.drop_star()
        elif self.star_y > HEIGHT:
            self.misses += 1
            self.drop_star()

    def draw(self) -> None:
        pyxel.cls(1)
        pyxel.circ(self.star_x, self.star_y, STAR_RADIUS, 10)
        pyxel.rect(self.player_x - PLAYER_WIDTH / 2, PLAYER_Y, PLAYER_WIDTH, 6, 11)
        pyxel.text(5, 5, f"SCORE {self.score}  MISS {self.misses}/3", 7)
        if self.misses >= 3:
            pyxel.text(50, 55, "R: PLAY AGAIN", 8)


if __name__ == "__main__":
    App()
