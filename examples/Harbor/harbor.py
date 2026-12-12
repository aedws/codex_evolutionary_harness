"""Harbor · a turn-based current puzzle, with text and JSON line interfaces."""
import argparse
import json
import sys
from pathlib import Path

DATA = json.loads(Path(__file__).with_name("routes.json").read_bytes())
MOVES = {"W": (-1, 0), "S": (1, 0), "A": (0, -1), "D": (0, 1)}
RESCUE = DATA["edition"] == 2
if RESCUE:
    from rescue import Rescue


class Ferry:
    def __init__(self, number):
        self.number = number
        self.chart = DATA["ports"][number - 1]
        self.grid = self.chart["map"]
        cells = [(y, x, ch) for y, row in enumerate(self.grid) for x, ch in enumerate(row)]
        self.dock, = [(y, x) for y, x, ch in cells if ch == "H"]
        self.pos, = [(y, x) for y, x, ch in cells if ch == "S"]
        self.buoys = frozenset((y, x) for y, x, ch in cells if ch == "*")
        self.fuel = self.chart["fuel"]
        self.phase = "sail"
        if RESCUE:
            self.rescue = Rescue()

    def slide(self, pos, remaining, command):
        dy, dx = MOVES[command]
        while True:
            y, x = pos[0] + dy, pos[1] + dx
            if not (0 <= y < len(self.grid) and 0 <= x < len(self.grid[y])) or self.grid[y][x] == "#":
                return pos, remaining
            pos = (y, x)
            remaining = remaining - {pos}
            if not remaining and pos == self.dock:
                return pos, remaining

    def act(self, command):
        if command == "R":
            self.__init__(self.number)
            return "현재 항로를 다시 시작합니다."
        if command == "N" and self.phase == "safe" and self.number < len(DATA["ports"]):
            self.__init__(self.number + 1)
            return "다음 항구입니다."
        if RESCUE and command in ("Z", "?"):
            return self.rescue.apply(self, command)
        if self.phase != "sail":
            return "현재 항로가 끝났습니다."
        if command not in MOVES:
            return "W A S D 중 하나로 방향을 정하세요."
        pos, buoys = self.slide(self.pos, self.buoys, command)
        if pos == self.pos:
            return "막혔습니다. 연료는 그대로입니다."
        if RESCUE:
            self.rescue.remember(self)
        self.pos, self.buoys = pos, buoys
        self.fuel -= 1
        if not buoys and self.pos == self.dock:
            self.phase = "safe"
            return "입항 성공! " + ("모든 항구를 밝혔습니다." if self.number == len(DATA["ports"]) else "N으로 다음 항구에 갑니다.")
        if self.fuel == 0:
            self.phase = "empty"
            return "연료가 떨어졌습니다. R로 다시 출항하세요."
        return "부표를 모두 지났습니다. H로 가세요." if not buoys else "다음 방향을 고르세요."

    def observe(self, message, machine):
        if machine:
            print(json.dumps(dict(port=self.number, state=self.phase, pos=self.pos, buoys=sorted(self.buoys),
                                  fuel=self.fuel, message=message), ensure_ascii=False), flush=True)
            return
        print(f"\n  {self.number}/{len(DATA['ports'])}  {self.chart['name']}     연료 {self.fuel}   남은 부표 {len(self.buoys)}")
        frame = "  +" + "--" * len(self.grid[0]) + "-+"
        print(frame)
        for y, row in enumerate(self.grid):
            pixels = []
            for x, char in enumerate(row):
                p = (y, x)
                pixels.append("@" if p == self.pos else "*" if p in self.buoys else char if char in "#H" else "·")
            print("  | " + " ".join(pixels) + " |")
        print(frame + "\n  " + message)


def main():
    parser = argparse.ArgumentParser(description="Harbor · 별빛 도선")
    parser.add_argument("--json", action="store_true", help="입력별 상태를 JSON으로 표시")
    args = parser.parse_args()
    game = Ferry(1)
    if not args.json:
        print("  ~ ~ ~    별 빛   도 선    ~ ~ ~")
        print("  @ 배   * 부표   # 방파제   H 항구")
        print("  W 위   A 왼쪽   S 아래   D 오른쪽   R 재시작   N 다음   Q 종료")
        if RESCUE:
            print("  Z 한 수 되돌리기   ? 남은 연료로 가능한 첫 방향")
    game.observe("벽까지 미끄러지며 부표를 모두 지나고 H에 닿으세요.", args.json)
    while True:
        try:
            line = input("" if args.json else "\n  명령 > ")
        except EOFError:
            break
        for key in line.strip().upper():
            if key == "Q":
                return
            if not key.isspace():
                game.observe(game.act(key), args.json)


if __name__ == "__main__":
    main()
