"""개인 개발 프로젝트 · 입력 한 번으로 벽까지 진행하는 항해 퍼즐."""
import argparse
import json
from pathlib import Path
from rescue import Rescue, EDITION, EMPTY_NOTICE

PORTS = json.loads(Path(__file__).with_name("routes.json").read_bytes())["ports"]
MOVES = {"W": (-1, 0), "S": (1, 0), "A": (0, -1), "D": (0, 1)}


class Ferry:
    def __init__(self, number):
        self.number = number
        self.grid = PORTS[number - 1]["map"]
        self.fuel = PORTS[number - 1]["fuel"]
        cells = {(r, c): tile for r, row in enumerate(self.grid) for c, tile in enumerate(row)}
        self.pos, = (p for p in cells if cells[p] == "S")
        self.dock, = (p for p in cells if cells[p] == "H")
        self.buoys = frozenset(p for p in cells if cells[p] == "*")
        self.phase = "sail"
        self.rescue = Rescue()

    def slide(self, start, left, direction):
        dy, dx = MOVES[direction]
        pos = start
        while True:
            y, x = pos[0] + dy, pos[1] + dx
            if not (0 <= y < len(self.grid) and 0 <= x < len(self.grid[y])) or self.grid[y][x] == "#":
                return pos, left
            pos = (y, x)
            left = left - {pos}
            if not left and pos == self.dock:
                return pos, left

    def act(self, key):
        if key == "R":
            self.__init__(self.number)
            return "현재 항로를 다시 시작합니다."
        if key == "N" and self.phase == "safe" and self.number < len(PORTS):
            self.__init__(self.number + 1)
            return "다음 항구입니다."
        if key in ("Z", "?"):
            return self.rescue.apply(self, key)
        if self.phase != "sail":
            return EMPTY_NOTICE if self.phase == "empty" else "현재 항로가 끝났습니다."
        if key not in MOVES:
            return "W A S D 중 하나로 방향을 정하세요."
        pos, left = self.slide(self.pos, self.buoys, key)
        if pos == self.pos:
            return "막혔습니다. 연료는 그대로입니다."
        self.rescue.remember(self)
        self.pos, self.buoys = pos, left
        self.fuel -= 1
        if not left and pos == self.dock:
            self.phase = "safe"
            return "입항 성공! " + ("모든 항구를 밝혔습니다." if self.number == len(PORTS) else "N으로 다음 항구에 갑니다.")
        if self.fuel == 0:
            self.phase = "empty"
            return EMPTY_NOTICE
        return "부표를 모두 지났습니다. H로 가세요." if not left else "다음 방향을 고르세요."

    def display(self, message, args):
        if args.json:
            frame = dict(port=self.number, state=self.phase, pos=self.pos, buoys=sorted(self.buoys),
                         fuel=self.fuel, message=message)
            if args.audit:
                frame["edition"] = EDITION
                frame["history"] = [dict(pos=p, buoys=sorted(b), fuel=f) for p, b, f in self.rescue.history]
            print(json.dumps(frame, ensure_ascii=False), flush=True)
            return
        print(f"\n  항로 {self.number}/{len(PORTS)}    연료 {self.fuel}   남은 부표 {len(self.buoys)}")
        rim = "  +" + "--" * len(self.grid[0]) + "-+"
        print(rim)
        for y, row in enumerate(self.grid):
            symbols = []
            for x, tile in enumerate(row):
                p = (y, x)
                symbols.append("@" if p == self.pos else "*" if p in self.buoys else tile if tile in "#H" else "·")
            print("  | " + " ".join(symbols) + " |")
        print(rim + "\n  " + message)


def main():
    parser = argparse.ArgumentParser(description="개인 개발 프로젝트")
    parser.add_argument("--json", action="store_true", help="입력별 상태를 한 줄씩 출력")
    parser.add_argument("--audit", action="store_true", help="검사할 때만 실제 이동 이력을 함께 출력")
    args = parser.parse_args()
    if args.audit and not args.json:
        parser.error("--audit에는 --json이 필요합니다.")
    game = Ferry(1)
    if not args.json:
        print("  개인 개발 프로젝트   /   한 수 되돌리기")
        print("  @ 배   * 부표   # 벽   H 항구")
        print("  W 위   A 왼쪽   S 아래   D 오른쪽   R 재시작   N 다음   Q 종료")
        print("  Z 한 수 되돌리기   ? 다음 방향 추천")
    game.display("벽까지 미끄러지며 부표를 모두 지나고 H에 닿으세요.", args)
    while True:
        try:
            line = input("" if args.json else "\n  명령 > ")
        except EOFError:
            return
        for key in line.strip().upper():
            if key == "Q":
                return
            if not key.isspace():
                game.display(game.act(key), args)


if __name__ == "__main__":
    main()
