from dataclasses import dataclass, fields
from functools import reduce
from random import randint


class OpcodeNotImplementedError(ValueError):
    def __init__(self, instr):
        super().__init__(f"Opcode {instr} not implemented")


class OpcodeTypeError(TypeError):
    def __init__(self, opcode):
        super().__init__(f"Opcode {opcode} cannot be converted to an Instruction")


@dataclass(frozen=True)
class Instr:
    id = None
    name = "BASE"

    opcode: int

    def eval(self, emu):
        raise OpcodeNotImplementedError(self)

    def __call__(self, emu):
        self.eval(emu)
        return emu

    def __str__(self):
        l = [f"{self.name+':':4}"]

        if self.id is not None:
            l.append(f"[{self.id}|{hex(self.opcode)}]")

        for f in fields(self)[1:]:
            l.append(f"{f.name.upper()}: {getattr(self, f.name)}")

        return " ".join(l)


class Chain(Instr):
    name = "CHN"
    seperator = "  "
    opcode = None

    def __init__(self, *instrs: Instr):
        self.instrs = instrs

    def eval(self, emu):
        if self.instrs:
            return reduce(lambda acc, instr: instr(acc), self.instrs, emu)

    def __str__(self, depth: int = 0):
        lines = [f"{self.seperator * depth}{self.name}:"]

        for instr in self.instrs:
            if isinstance(instr, Chain):
                lines.append(instr.__str__(depth + 1))
            else:
                lines.append(f"{self.seperator * (depth + 1)}{instr}")

        return "\n".join(lines)


@dataclass(frozen=True)
class Dud(Instr):
    name = "DUD"

    def eval(self, emu):
        pass


@dataclass(frozen=True)
class Debug(Instr):
    name = "DEBUG"
    x: int
    y: int
    n: int
    nn: int
    nnn: int


@dataclass(frozen=True)
class Branch(Instr):
    name = "BRANCH"


@dataclass(frozen=True)
class Bitwise(Instr):
    name = "BITWISE"


@dataclass(frozen=True)
class Math(Instr):
    name = "MATH"


@dataclass(frozen=True)
class Load(Instr):
    name = "LOAD"


@dataclass(frozen=True)
class Graphics(Instr):
    name = "GRAPHICS"


@dataclass(frozen=True)
class Ix00E0(Graphics):
    id = "00E0"
    name = "CLS"

    def eval(self, emu):
        emu.scr.clear()
        emu.dirty = 1


@dataclass(frozen=True)
class Ix00EE(Branch):
    id = "00EE"
    name = "RET"

    def eval(self, emu):
        emu.pc = emu.stack.pop()


@dataclass(frozen=True)
class Ix1NNN(Branch):
    id = "1NNN"
    name = "JP"
    nnn: int

    def eval(self, emu):
        emu.pc = self.nnn


@dataclass(frozen=True)
class Ix2NNN(Branch):
    id = "2NNN"
    name = "CALL"
    nnn: int

    def eval(self, emu):
        emu.stack.append(emu.pc)
        emu.pc = self.nnn


@dataclass(frozen=True)
class Ix3XNN(Branch):
    id = "3XNN"
    name = "SE"
    x: int
    nn: int

    def eval(self, emu):
        if emu.v[self.x] == self.nn:
            emu.next()


@dataclass(frozen=True)
class Ix4XNN(Branch):
    id = "4XNN"
    name = "SNE"
    x: int
    nn: int

    def eval(self, emu):
        if emu.v[self.x] != self.nn:
            emu.next()


@dataclass(frozen=True)
class Ix5XY0(Branch):
    id = "5XY0"
    name = "SE"
    x: int
    y: int

    def eval(self, emu):
        if emu.v[self.x] == emu.v[self.y]:
            emu.next()


@dataclass(frozen=True)
class Ix6XNN(Load):
    id = "6XNN"
    name = "LD"
    x: int
    nn: int

    def eval(self, emu):
        emu.v[self.x] = self.nn


@dataclass(frozen=True)
class Ix7XNN(Math):
    id = "7XNN"
    name = "ADD"
    x: int
    nn: int

    def eval(self, emu):
        emu.v[self.x] = (emu.v[self.x] + self.nn) & 0xFF


@dataclass(frozen=True)
class Ix8XY0(Load):
    id = "8XY0"
    name = "LD"
    x: int
    y: int

    def eval(self, emu):
        emu.v[self.x] = emu.v[self.y]


@dataclass(frozen=True)
class Ix8XY1(Bitwise):
    id = "8XY1"
    name = "OR"
    x: int
    y: int

    def eval(self, emu):
        emu.v[self.x] |= emu.v[self.y]
        if emu.quirk_vf_reset:
            emu.v[0xF] = 0


@dataclass(frozen=True)
class Ix8XY2(Bitwise):
    id = "8XY2"
    name = "AND"
    x: int
    y: int

    def eval(self, emu):
        emu.v[self.x] &= emu.v[self.y]
        if emu.quirk_vf_reset:
            emu.v[0xF] = 0


@dataclass(frozen=True)
class Ix8XY3(Bitwise):
    id = "8XY3"
    name = "XOR"
    x: int
    y: int

    def eval(self, emu):
        emu.v[self.x] ^= emu.v[self.y]
        if emu.quirk_vf_reset:
            emu.v[0xF] = 0


@dataclass(frozen=True)
class Ix8XY4(Math):
    id = "8XY4"
    name = "ADD"
    x: int
    y: int

    def eval(self, emu):
        emu.v[self.x] = (emu.v[self.x] + emu.v[self.y]) & 0xFF
        emu.v[0xF] = emu.v[self.x] < emu.v[self.y]


@dataclass(frozen=True)
class Ix8XY5(Math):
    id = "8XY5"
    name = "SUB"
    x: int
    y: int

    def eval(self, emu):
        flag = emu.v[self.x] >= emu.v[self.y]
        emu.v[self.x] = (emu.v[self.x] - emu.v[self.y]) & 0xFF
        emu.v[0xF] = flag


@dataclass(frozen=True)
class Ix8XY6(Bitwise):
    id = "8XY6"
    name = "SHR"
    x: int
    y: int

    def eval(self, emu):
        if not emu.quirk_shifting:
            emu.v[self.x] = emu.v[self.y]
        flag = emu.v[self.x] & 0x1
        emu.v[self.x] >>= 0x1
        emu.v[0xF] = flag


@dataclass(frozen=True)
class Ix8XY7(Math):
    id = "8XY7"
    name = "SUBN"
    x: int
    y: int

    def eval(self, emu):
        flag = emu.v[self.y] >= emu.v[self.x]
        emu.v[self.x] = (emu.v[self.y] - emu.v[self.x]) & 0xFF
        emu.v[0xF] = flag


@dataclass(frozen=True)
class Ix8XYE(Bitwise):
    id = "8XYE"
    name = "SHL"
    x: int
    y: int

    def eval(self, emu):
        if not emu.quirk_shifting:
            emu.v[self.x] = emu.v[self.y]
        flag = emu.v[self.x] >> 0x7
        emu.v[self.x] = (emu.v[self.x] << 0x1) & 0xFF
        emu.v[0xF] = flag


@dataclass(frozen=True)
class Ix9XY0(Branch):
    id = "9XY0"
    name = "SNE"
    x: int
    y: int

    def eval(self, emu):
        if emu.v[self.x] != emu.v[self.y]:
            emu.next()


@dataclass(frozen=True)
class IxANNN(Load):
    id = "ANNN"
    name = "LD"
    nnn: int

    def eval(self, emu):
        emu.i = self.nnn


@dataclass(frozen=True)
class IxBNNN(Branch):
    id = "BNNN"
    name = "JP"
    x: int
    nnn: int

    def eval(self, emu):
        if emu.quirk_jumping:
            emu.pc = self.nnn + emu.v[self.x]
        else:
            emu.pc = self.nnn + emu.v[0x0]


@dataclass(frozen=True)
class IxCXNN(Load):
    id = "CXNN"
    name = "RND"
    x: int
    nn: int

    def eval(self, emu):
        emu.v[self.x] = self.nn & randint(0, 255)


@dataclass(frozen=True)
class IxDXYN(Graphics):
    id = "DXYN"
    name = "DRW"
    x: int
    y: int
    n: int

    def eval(self, emu):
        emu.scr.draw(emu, self.x, self.y, self.n)
        emu.dirty = 1


@dataclass(frozen=True)
class IxEX9E(Branch):
    id = "EX9E"
    name = "SKP"
    x: int

    def eval(self, emu):
        vx = emu.v[self.x]
        if (emu.kbd[vx // 8] >> (vx % 8)) & 0x1:
            emu.next()


@dataclass(frozen=True)
class IxEXA1(Branch):
    id = "EXA1"
    name = "SKNP"
    x: int

    def eval(self, emu):
        vx = emu.v[self.x]
        if not (emu.kbd[vx // 8] >> (vx % 8)) & 0x1:
            emu.next()


@dataclass(frozen=True)
class IxFX07(Load):
    id = "FX07"
    name = "LD"
    x: int

    def eval(self, emu):
        emu.v[self.x] = emu.dt


@dataclass(frozen=True)
class IxFX0A(Branch):
    id = "FX0A"
    name = "LD"
    x: int

    def eval(self, emu):
        if any(emu.kbd):
            mask = emu.kbd.mask()
            emu.v[self.x] = next((i for i in range(16) if (mask >> i) & 0x1), 0)
            emu.release = 1
            emu.unnext()
        else:
            if emu.release:
                emu.release = 0
            else:
                emu.unnext()


@dataclass(frozen=True)
class IxFX15(Load):
    id = "FX15"
    name = "LD"
    x: int

    def eval(self, emu):
        emu.dt = emu.v[self.x]


@dataclass(frozen=True)
class IxFX18(Load):
    id = "FX18"
    name = "LD"
    x: int

    def eval(self, emu):
        emu.st = emu.v[self.x]


@dataclass(frozen=True)
class IxFX1E(Math):
    id = "FX1E"
    name = "ADD"
    x: int

    def eval(self, emu):
        emu.i += emu.v[self.x]


@dataclass(frozen=True)
class IxFX29(Load):
    id = "FX29"
    name = "LD"
    x: int

    def eval(self, emu):
        emu.i = emu.v[self.x] * 5


@dataclass(frozen=True)
class IxFX33(Load):
    id = "FX33"
    name = "LD"
    x: int

    def eval(self, emu):
        emu.mem[emu.i + 0] = emu.v[self.x] // 100
        emu.mem[emu.i + 1] = emu.v[self.x] // 10 % 10
        emu.mem[emu.i + 2] = emu.v[self.x] % 10


@dataclass(frozen=True)
class IxFX55(Load):
    id = "FX55"
    name = "LD"
    x: int

    def eval(self, emu):
        for i in range(self.x + 1):
            emu.mem[emu.i + i] = emu.v[i]
        
        from chip8.emulator import EmuPreDecoded, EmuBasicBlock
        if isinstance(emu, (EmuPreDecoded, EmuBasicBlock)):
            emu._build_cache(beg=emu.i & 0xFFFE, end=emu.i + self.x + 1)
        if isinstance(emu, EmuBasicBlock):
            for k in list(emu.bb.keys()):
                if  k <= emu.i and emu.i + self.x + 1 <= k + 2*len(emu.bb[k].instrs):
                    del self.bb[k]

        if emu.quirk_memory:
            emu.i += self.x + 1


@dataclass(frozen=True)
class IxFX65(Load):
    id = "FX65"
    name = "LD"
    x: int

    def eval(self, emu):
        for i in range(self.x + 1):
            emu.v[i] = emu.mem[emu.i + i]
        if emu.quirk_memory:
            emu.i += self.x + 1


def match(opcode: int | str) -> Instr:
    import re

    if isinstance(opcode, int):
        opcode_str = f"{opcode:04X}"
    elif isinstance(opcode, str):
        opcode_str = opcode.strip().upper().lstrip("0X")
    else:
        raise OpcodeTypeError(opcode)

    for cls in [ssc for sc in Instr.__subclasses__() for ssc in sc.__subclasses__()]:
        pattern = getattr(cls, "id", None)
        if not pattern:
            continue

        regex = "^" + re.sub(r"[NXY]", ".", pattern) + "$"
        if re.match(regex, opcode_str):
            return cls

    return Debug
